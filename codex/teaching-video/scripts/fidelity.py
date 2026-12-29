"""Build and verify a source-to-export review packet. Does not judge subject matter."""
import argparse
import bisect
from fractions import Fraction
import shutil
import tempfile
import json
import re
import subprocess as sp
import sys
from pathlib import Path

from media import cues
from series import fingerprint, probe

CHANNELS = ('visual', 'speech', 'caption')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and value.strip().lower() not in {
        '', '-', '?', 'n/a', 'todo', 'pending', '待核', '待填', '待定', '通过', 'ok', 'pass'}


def keyed(rows, label):
    require(isinstance(rows, list) and rows, label + ' 必须为非空数组')
    result = {}
    for row in rows:
        require(isinstance(row, dict) and nonempty(row.get('id')), label + ' 缺少 ID')
        k = row['id']
        require(re.fullmatch(r'[\w-]{1,80}', k) and k not in result, label + ' ID 非法或重复 ' + k)
        result[k] = row
    return result


def load(path):
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            require(k not in obj, 'JSON 字段重复 ' + k)
            obj[k] = v
        return obj
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)


def save(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def resolve_frames(video, items):
    # Select the frame actually displayed at t, including variable frame rate exports.
    raw = sp.check_output(['ffprobe','-v','error','-select_streams','V:0',
                           '-show_frames','-show_streams','-show_format','-show_entries',
                           'frame=best_effort_timestamp:stream=time_base,duration_ts,start_pts:format=start_time',
                           '-of','json',str(video.resolve())])
    meta = json.loads(raw)
    stream = meta['streams'][0]
    tick = Fraction(stream['time_base']) * 1000
    origin = Fraction(meta['format'].get('start_time','0')) * 1000
    pts = [f['best_effort_timestamp']*tick-origin for f in meta['frames']]
    require(pts and all(a < b for a,b in zip(pts,pts[1:])), '视频帧时间戳不完整或无序')
    stop = ((stream.get('start_pts',0)+stream['duration_ts'])*tick-origin
            if 'duration_ts' in stream else None)
    for shot in items:
        frames = []
        for ms in shot['marks_ms']:
            idx = bisect.bisect_right(pts,ms)-1
            require(idx>=0 and (stop is None or ms<stop) and pts[idx]>=shot['start_ms'],
                    shot['id']+' 采样帧不在本镜头，请重新定位 '+str(ms))
            require(not frames or frames[-1]['index']<idx,shot['id']+' 多个时刻命中同一帧')
            frames.append(dict(index=idx, pts_ms=float(pts[idx])))
        shot['frames']=frames


def extract(video, shots, folder):
    indices = sorted({f['index'] for shot in shots for f in shot['frames']})
    expr = '+'.join('eq(n,'+str(i)+')' for i in indices)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(video.resolve()),
                '-map','0:V:0','-vf',"select='"+expr+"'",'-fps_mode','passthrough','-start_number','0',
                '-n','%08d.png'], cwd=tmp, check=True)
        files = sorted(Path(tmp).glob('*.png'))
        require(len(files)==len(indices),'解码帧数与计划不符')
        by_index = dict(zip(indices,files))
        images = {}
        for n, shot in enumerate(shots, 1):
            for j, (ms,frame) in enumerate(zip(shot['marks_ms'],shot['frames']), 1):
                name = f'{n:04d}-{j:02d}-{ms}ms.png'
                shutil.copyfile(by_index[frame['index']],folder/name)
                images[name] = fingerprint(folder/name)
        return images


def inventory(args):
    plan = load(args.plan)
    require(isinstance(plan, dict) and nonempty(plan.get('edition')), '填写教材名称和版次')
    hashes = {name: fingerprint(getattr(args, name)) for name in ('source', 'plan', 'video', 'srt')}
    require(plan.get('source_sha256') == hashes['source'], '原始材料指纹不符，请先重新核对版本')
    require(plan.get('scope') in ('lesson', 'sample'), '范围应为 lesson 或 sample')
    media = probe(args.video)
    rows = cues(args.srt)
    end = round(media['seconds'] * 1000)
    require(rows and rows[-1]['end_ms'] <= end, '字幕缺失或越界')
    facts = keyed(plan.get('facts'), '知识点')
    shots = keyed(plan.get('shots'), '镜头')
    used, items = set(), []
    for k, fact in facts.items():
        require(fact.get('kind') in ('source','derived','example','extension'), k+' 来源类型错误')
        for name in ('locator', 'conditions', 'expect', 'forbid'):
            require(nonempty(fact.get(name)), k+' 缺少 '+name)
        if fact['kind'] != 'source':
            require(nonempty(fact.get('basis')), k+' 缺少推导、假设或拓展来源')
    for k, shot in shots.items():
        ids = shot.get('facts')
        require(isinstance(ids, list) and ids and all(isinstance(x,str) and x in facts for x in ids)
                and len(ids)==len(set(ids)), k+' 引用的知识点无效')
        used.update(ids)
        a, b = shot.get('start_ms'), shot.get('end_ms')
        require(type(a) is int and type(b) is int and 0 <= a < b <= end, k+' 时间不在成片范围')
        marks = shot.get('marks_ms')
        mode = shot.get('mode')
        require(mode in ('still','motion'), k+' 未说明镜头类型')
        require(isinstance(marks,list) and len(marks)>=(3 if mode=='motion' else 1)
                and all(type(t) is int and a <= t < b for t in marks)
                and marks==sorted(set(marks)), k+' 缺少有序、独立且在镜头内的检查时刻')
        lines = [r for r in rows if a < r['end_ms'] and b > r['start_ms']]
        text = ''.join(line['text'] for line in lines)
        for name in ('caption_contains','caption_excludes'):
            terms = shot.get(name, [])
            require(isinstance(terms,list) and all(nonempty(t) for t in terms), k+' 字幕规则格式错误')
            for term in terms:
                require((term in text)==(name=='caption_contains'), k+' 字幕原文规则未满足 '+name+' '+term)
        items.append(dict(id=k, facts=ids, start_ms=a, end_ms=b, mode=mode,
                          marks_ms=marks, captions=lines))
    require(used == set(facts), '知识点没有对应镜头 '+str(sorted(set(facts)-used)))
    intervals = sorted((item['start_ms'],item['end_ms']) for item in items)
    missed = []
    for row in rows:
        cursor = row['start_ms']
        for a, b in intervals:
            if a > cursor:
                break
            cursor = max(cursor,b)
        if cursor < row['end_ms']:
            missed.append(row['id'])
    require(plan['scope']!='lesson' or not missed, '字幕未映射到审查镜头 '+str(missed))
    resolve_frames(args.video,items)
    return dict(scope=plan['scope'], hashes=hashes, duration_ms=end, shots=items, unmapped_cues=missed)


def prepare(args, data):
    folder = args.folder
    folder.mkdir(parents=True, exist_ok=False)
    images = extract(args.video,data['shots'],folder)
    checks = []
    for shot in data['shots']:
        for fact in shot['facts']:
            check = dict(shot=shot['id'], fact=fact, visual='', speech='', caption='',
                         verdict='pending', comparison='')
            if shot['mode']=='motion':
                check['sequence']=''
            checks.append(check)
    save(folder/'packet.json', dict(data, images=images))
    save(folder/'review.json', dict(packet_sha256=fingerprint(folder/'packet.json'), checks=checks))
    print('已提取',len(images),'张证据帧，待逐项审查',len(checks),'项')


def verify_packet(args, data):
    packet = args.folder/'packet.json'
    saved = load(packet)
    images = saved.pop('images')
    require(data==saved,'教材、镜头清单、视频或字幕已改变，请重新取证')
    expected = set()
    modes = {shot['id']:shot['mode'] for shot in data['shots']}
    for n, shot in enumerate(data['shots'], 1):
        for j, ms in enumerate(shot['marks_ms'], 1):
            name = f'{n:04d}-{j:02d}-{ms}ms.png'
            require(images.get(name)==fingerprint(args.folder/name), '证据帧丢失或改变 '+name)
        expected.update((shot['id'], fact) for fact in shot['facts'])
    return expected, modes, images


def audit(args, data):
    expected, modes, images = verify_packet(args, data)
    review = load(args.folder/'review.json')
    require(review['packet_sha256']==fingerprint(args.folder/'packet.json'), '证据包已改变')
    require(isinstance(review.get('checks'),list),'缺少核查结果')
    for row in review['checks']:
        key = (row['shot'],row['fact'])
        require(key in expected,'核查项重复或未知 '+str(key))
        expected.remove(key)
        require(row.get('verdict')=='match',str(key)+' 尚未解决或未核对')
        if modes[row['shot']]=='motion':
            require(nonempty(row.get('sequence')) and not row['sequence'].startswith('NA:'),
                    str(key)+' 缺少连续回放的时序观察')
        for name in (*CHANNELS,'comparison'):
            val = row.get(name)
            require(nonempty(val) and (not val.startswith('NA:') or nonempty(val[3:])),
                    str(key)+' 缺少实际观察或理由 '+name)
        require(not row['comparison'].startswith('NA:') and
                any(not row[c].startswith('NA:') for c in CHANNELS),str(key)+' 无有效对照')
    require(not expected,'镜头或复用场景漏查 '+str(sorted(expected)))
    print(json.dumps(dict(scope=data['scope'], reviewed=len(review['checks']), frames=len(images),
                          unmapped_cues=data['unmapped_cues'], record_complete=True,
                          limit='仅验证证据、文件绑定和核查记录。学科判断依赖实际审阅。'),ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action', required=True)
    sub.add_parser('source').add_argument('source',type=Path)
    for name in ('prepare','audit'):
        cmd = sub.add_parser(name)
        for arg in ('source','plan','video','srt','folder'):
            cmd.add_argument(arg,type=Path)
    sub.add_parser('collect').add_argument('folder', type=Path)
    sub.add_parser('release').add_argument('manifest', type=Path)
    args = p.parse_args()
    if args.action in ('collect', 'release'):
        from gate import collect, release
        result = collect(args.folder) if args.action=='collect' else release(args.manifest)
        print(json.dumps(result, ensure_ascii=False))
        return
    if args.action=='source':
        print(fingerprint(args.source))
    else:
        (prepare if args.action=='prepare' else audit)(args,inventory(args))


if __name__=='__main__':
    try:
        main()
    except (AttributeError, ValueError, TypeError, KeyError, OSError, sp.CalledProcessError) as e:
        sys.exit('教材核查未完成 — '+str(e))
