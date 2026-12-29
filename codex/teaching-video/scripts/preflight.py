"""Validate independent research, production reviews and decoded visual evidence."""
import argparse
import json
import re
from pathlib import Path
import subprocess as sp
import sys

from fidelity import fingerprint, keyed, load, nonempty, probe, require, save

STUDIES = ('text', 'logic', 'learn', 'view')
SPECIALISTS = ('content', 'geometry', 'motion', 'sync')
KINDS = {'connection','isolation','boundary','contact','direction','state',
         'motion','occlusion','meaning'}


def fields(row, *names):
    for name in names:
        require(nonempty(row.get(name)) and not row[name].strip().startswith(('<','未查','待办')),
                '缺少有效记录 '+name)


def identity(report, role, agents):
    fields(report, 'agent')
    key = report['agent'].strip().casefold()
    require(report['role'] == role and key not in agents, '角色或独立身份错误 '+role)
    agents.add(key)


def research(source, folder):
    digest = fingerprint(source)
    agents, seals, seen = set(), {}, set()
    for role in STUDIES:
        path = folder/(role+'.json')
        report = load(path)
        identity(report, role, agents)
        fields(report, 'locator', 'finding', 'risk')
        require(report['source_sha256'] == digest, '研究材料已改变 '+role)
        pair = (report['finding'].strip(), report['risk'].strip())
        require(pair not in seen, '重复的研究结果')
        seen.add(pair)
        seals[role] = fingerprint(path)
    summary = folder/'synthesis.json'
    fields(load(summary), 'basis', 'decision')
    return dict(source=digest, reports=seals, synthesis=fingerprint(summary),
                agents=sorted(agents))


def pixels(buf, rule):
    """Classify a crop and measure area or four-neighbour edge connectivity."""
    _, _, w, h = rule['rect']
    low, high = rule['low'], rule['high']
    mask = bytearray(all(low[c] <= buf[i+c] <= high[c] for c in range(3))
                     for i in range(0, len(buf), 3))
    mode = rule['metric']
    if mode == 'count':
        return sum(mask)
    horizontal = mode == 'horizontal'
    todo = [i for i in (range(0,w*h,w) if horizontal else range(w)) if mask[i]]
    while todo:
        i = todo.pop()
        if not mask[i]:
            continue
        mask[i] = 0
        x, y = i % w, i // w
        if (x == w-1 if horizontal else y == h-1):
            return 1
        if x:
            todo.append(i-1)
        if x+1 < w:
            todo.append(i+1)
        if y:
            todo.append(i-w)
        if y+1 < h:
            todo.append(i+w)
    return 0


def integers(values, n):
    return isinstance(values, list) and len(values)==n and all(type(i) is int for i in values)


def measure(video, rule):
    """Stream only the requested region. A decode error never counts as a counterexample."""
    require(integers(rule['rect'],4) and integers(rule['low'],3) and integers(rule['high'],3)
            and integers(rule['range'],2) and integers(rule['frames'],2), '区域或阈值格式错误')
    x,y,w,h = rule['rect']
    start,end = rule['frames']
    width,height = probe(video)['size']
    require(0 <= x < x+w <= width and 0 <= y < y+h <= height and 0 <= start < end,
            '区域或帧号越界')
    require(all(0 <= a <= b <= 255 for a,b in zip(rule['low'],rule['high'])), 'RGB范围错误')
    mode = rule['metric']
    require(mode in ('horizontal','vertical','count'), '测量类型错误')
    lo,hi = rule['range']
    require(0 <= lo <= hi <= (w*h if mode=='count' else 1), '判定区间无效')
    vf = f'trim=start_frame={start}:end_frame={end},format=rgb24,crop={w}:{h}:{x}:{y}'
    cmd = ['ffmpeg','-nostdin','-v','error','-xerror','-i',str(video.resolve()),
           '-map','0:V:0','-vf',vf,'-fps_mode','passthrough','-f','rawvideo','-']
    bad, first = 0, None
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        try:
            for i in range(start,end):
                frame = proc.stdout.read(w*h*3)
                require(len(frame)==w*h*3, '解码不足或检查区间超出视频')
                result = pixels(frame,rule)
                if not lo <= result <= hi:
                    bad += 1
                    if first is None:
                        first = i
            require(not proc.stdout.read(1) and proc.wait()==0, '解码失败')
        finally:
            if proc.poll() is None:
                proc.kill()
    return dict(checked=end-start, failed=bad, first=first)


def component(path):
    """Record a component's first-render evidence before it is reused."""
    spec = load(path)
    fields(spec, 'component', 'expect', 'forbid', 'observation')
    require(spec['status']=='verified' and spec['expect']!=spec['forbid'],
            '首绘尚未验证')
    sample = path.parent/spec['sample']
    result = dict(spec=fingerprint(path), sample=fingerprint(sample), component=spec['component'])
    probe(sample)
    if 'rule' in spec:
        negative = path.parent/spec['negative']
        good = measure(sample,spec['rule'])
        bad = measure(negative,spec['rule'])
        require(not good['failed'] and bad['failed'], '首绘正例或反例未通过校准')
        result.update(negative=fingerprint(negative), positive_result=good, negative_result=bad)
    else:
        fields(spec, 'method','limitation')
    return result


def timeline(video):
    raw = sp.check_output(['ffprobe','-v','error','-select_streams','V:0',
                           '-show_entries','frame=best_effort_timestamp_time:format=start_time',
                           '-of','json',str(video.resolve())])
    data = json.loads(raw)
    start = float(data['format'].get('start_time',0))
    return [round(1000*(float(f['best_effort_timestamp_time'])-start),4) for f in data['frames']]


def check(source, folder, final=None):
    config = load(folder/'production.json')
    study = folder/config['study']
    record = research(source, study)
    require(record == load(study/'study.json'), '研究记录变更')
    agents = set(record['agents'])
    inputs = {name:folder/config[name] for name in ('brief','preview','plan','srt')}
    hashes = {name:fingerprint(path) for name,path in inputs.items()}
    plan = load(inputs['plan'])
    require(plan['source_sha256']==record['source'], '分镜来源不一致')
    shots = keyed(plan['shots'],'分镜')
    moving = {k for k,v in shots.items() if v['mode']=='motion'}
    preview = inputs['preview']
    meta = probe(preview)
    require(meta['channels'], '预演缺音轨')
    if final is not None:
        actual = probe(final)
        require(meta['size']==actual['size'] and meta['fps']==actual['fps']
                and abs(meta['seconds']-actual['seconds']) < 0.05, '预演与交付规格不一致')
    require(inputs['brief'].stat().st_size > 0, '分镜简报为空')
    timestamps = {}
    files = dict(study=fingerprint(study/'study.json'), production=fingerprint(folder/'production.json'))
    dismissed = config.get('dismissed', {})
    pending = set()
    for role in SPECIALISTS:
        needed = moving if role=='motion' else set(shots)
        if not needed:
            continue
        path = folder/(role+'.json')
        report = load(path)
        identity(report, role, agents)
        name = 'brief' if role=='content' else 'preview'
        require(report['input_sha256']==hashes[name], '专项检查版本错误 '+role)
        if role=='motion':
            for note in report['shots'].values():
                require(nonempty(note) and len(set(re.findall(r'\d+(?:[.:]\d+)*',note)))>=3,
                        '动态专项缺前中后时间')
        if role=='sync':
            require(report['srt_sha256']==hashes['srt'], '字幕版本错误')
        require(isinstance(report['shots'],dict) and set(report['shots'])==needed,
                '专项镜头覆盖不符 '+role)
        fields(report['shots'], *needed)
        require(isinstance(report['issues'],list), '专项问题须为数组')
        for number, issue in enumerate(report['issues'],1):
            key = f'{role}/{number}'
            pending.add(key)
            row = dismissed.get(key,{})
            require(nonempty(issue) and row.get('issue')==issue, key+' 专项问题未核实')
            fields(row, 'basis')
        files[role] = fingerprint(path)
    require(set(dismissed)==pending, '存在不对应的核实记录')
    results, covered, uses = {}, set(), {}
    for rid,r in keyed(config['relations'],'关系').items():
        sid = r['shot']
        require(sid in shots and r['kind'] in KINDS, rid+' 未知镜头或关系')
        fields(r,'component','expect','forbid','observation')
        require(r['expect'].strip()!=r['forbid'].strip() and r['status']=='verified',
                rid+' 尚未核实')
        covered.add(sid)
        uses.setdefault(r['component'],set()).add(sid)
        if 'rule' not in r:
            fields(r,'limitation','method')
            continue
        rule = r['rule']
        negative = folder/r['negative']
        require(integers(rule['frames'],2), '需要起止帧号')
        begin,end = rule['frames']
        for video in (preview, final):
            if video is None:
                continue
            if video not in timestamps:
                timestamps[video] = timeline(video)
            pts = timestamps[video]
            require(0 <= begin < end <= len(pts) and
                    shots[sid]['start_ms'] <= pts[begin] <= pts[end-1] < shots[sid]['end_ms'],
                    rid+' 检查帧不在指定镜头内')
        good = measure(preview, rule)
        bad = measure(negative, rule)
        require(not good['failed'] and bad['failed'], rid+' 正例或反例未通过校准')
        results[rid] = dict(positive=good, negative=bad, sha256=fingerprint(negative))
        if final is not None:
            actual = measure(final,rule)
            require(not actual['failed'], f'{rid} 成片检测失败 {actual}')
    require(covered==set(shots), '存在遗漏的镜头关系')
    for name, locations in uses.items():
        if len(locations) < 2:
            continue
        paths = config.get('components',{}).get(name)
        require(isinstance(paths,dict), name+' 复用前缺少首绘验证')
        first = component(folder/paths['spec'])
        receipt = folder/paths['receipt']
        require(first['component']==name and first==load(receipt), name+' 首绘记录已过期')
        files['component/'+name] = fingerprint(receipt)
    return dict(inputs=hashes, files=files, measurements=results, agents=sorted(agents))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['study','component','check','test'])
    parser.add_argument('source', type=Path)
    parser.add_argument('folder', type=Path)
    a = parser.parse_args()
    if a.stage == 'study':
        receipt = research(a.source, a.folder)
        save(a.folder/'study.json', receipt)
    elif a.stage == 'component':
        receipt = component(a.source)
        save(a.folder, receipt)
    elif a.stage == 'test':
        receipt = measure(a.source, load(a.folder))
        if receipt['failed']:
            sys.exit('检测发现不符合预期的帧 '+json.dumps(receipt))
    else:
        receipt = check(a.source, a.folder)
        save(a.folder/'ready.json', receipt)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (AttributeError, ValueError, TypeError, KeyError, OSError, sp.CalledProcessError) as e:
        sys.exit('制作检查未完成 — '+str(e))
