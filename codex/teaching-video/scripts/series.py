"""Read-only discovery by default. Paths on the CLI are relative to the caller."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import shutil
import sys
import tempfile

def fingerprint(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()

def probe(path):
    raw=sp.run(['ffprobe','-v','error','-show_streams','-show_format','-show_chapters','-of','json',str(path.resolve())],
               capture_output=True,check=True,timeout=60)
    j=json.loads(raw.stdout)
    vs=next((x for x in j['streams'] if x['codec_type']=='video' and not x.get('disposition',{}).get('attached_pic')),None)
    if not vs or not vs.get('width') or float(j['format'].get('duration',0))<=0:
        raise ValueError('缺少有效视频或时长')
    sound=next((x for x in j['streams'] if x['codec_type']=='audio'),{})
    return dict(seconds=float(j['format']['duration']),title=j['format'].get('tags',{}).get('title',''),
                size=[vs['width'],vs['height']],fps=vs['avg_frame_rate'],chapters=len(j.get('chapters',[])),
                sample_rate=sound.get('sample_rate'),channels=sound.get('channels'))

def candidates(root):
    for d,dirs,files in os.walk(root):
        dirs[:]=sorted(n for n in dirs if not n.startswith('.') and n not in ('node_modules','__pycache__','venv'))
        for f in sorted(files):
            p=Path(d)/f
            if not (f.startswith('.') or p.is_symlink()) and p.suffix.lower() in ('.mp4','.mov','.mkv','.webm','.m4v','.avi'):
                yield p

def scan(root,record):
    rows=[]
    anchor=record.get('anchor') if record else None
    for p in candidates(root):
        rel=str(p.relative_to(root))
        row={'file':rel}
        try:
            row.update(probe(p))
            if anchor and p.stat().st_size==anchor['bytes'] and fingerprint(p)==anchor['sha256']:
                row['match']='anchor'
            if re.search(r'试配|试音|试片|样片|测试|参考|预览|素材|临时|preview|sample|test\b|draft|trailer|bench|reference',rel,re.I):
                row['review']='可能是参考、试片或中间文件'
        except (sp.SubprocessError,ValueError,KeyError,OSError):
            row['invalid']=True
        rows.append(row)
    return {'status':('matched' if any(r.get('match') for r in rows) else 'missing_or_changed') if anchor else 'unbound',
            'record':record,'videos':rows}

def save(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=p.parent,encoding='utf8',delete=False) as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,p)

def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['scan','show','adopt','episode','revise'])
    p.add_argument('root',type=Path)
    p.add_argument('series',help='stable book-edition-series slug')
    p.add_argument('--video',type=Path)
    p.add_argument('--release',type=Path,help='四代理整片复核清单')
    p.add_argument('--style',type=Path,help='JSON style object, no credentials')
    p.add_argument('--reason')
    p.add_argument('--unit')
    a=p.parse_args()
    root=a.root.resolve()
    if not root.is_dir() or not re.fullmatch(r'[\w-]+',a.series):
        p.error('项目目录不存在或系列标识不合法')
    path=root/'.teaching-video'/a.series/'series.json'
    if not path.resolve().is_relative_to(root):
        p.error('档案目标必须位于教材目录内')
    data=json.loads(path.read_text(encoding='utf8')) if path.exists() else None
    if a.action=='show':
        return data
    if not shutil.which('ffprobe'):
        p.error('请安装 ffprobe 后再判断视频状态')
    if a.action=='scan':
        return scan(root,data)
    if a.action=='adopt' and data:
        p.error('已有首片，不允许覆盖。用户明确修订时使用 revise。')
    if not data and a.action!='adopt':
        p.error('请先采用已确认的首片')
    if not a.reason or not a.reason.strip():
        p.error('写入时须说明选择依据 --reason')
    if a.action!='revise' and not a.unit:
        p.error('请指定 --unit')
    if a.action=='episode' and a.style:
        p.error('单集采用 --reason 说明例外，不改写系列风格')
    if a.action!='episode' and not a.style:
        p.error('请指定完整 --style')
    style=json.loads(a.style.read_text(encoding='utf8')) if a.style else {}
    if a.style:
        for k in ('visual','narration','captions','teaching','evidence'):
            if not isinstance(style.get(k),dict) or not style[k]:
                p.error('风格档案需包含非空对象 '+k)
        if re.search(r'"[^"]*(?:api[_-]?key|token|secret|password|authorization)"\s*:',json.dumps(style),re.I):
            p.error('风格文件中不得含凭据')
    if a.video:
        v=a.video.resolve()
        rel=str(v.relative_to(root))
        if not a.release:
            p.error('登记视频需要 --release 指向本片的整片复核清单')
        from gate import release
        receipt=release(a.release)
        if receipt['video_sha256'] != fingerprint(v):
            p.error('登记视频与审校版本不一致')
        entry=dict(release=receipt,file=rel,bytes=v.stat().st_size,sha256=receipt["video_sha256"],media=probe(v),reason=a.reason)
    elif a.action!='revise':
        p.error('需要 --video')
    if a.action=='adopt':
        data={'schema':1,'series':a.series,'anchor':dict(entry,unit=a.unit),'style':style,'history':[],'episodes':[]}
    elif a.action=='revise':
        if a.unit and a.unit!=data['anchor']['unit']:
            p.error('修订不能改变首片所属单元')
        data['history'].append(dict(anchor=data['anchor'],style=data['style'],reason=a.reason))
        if a.video:
            data['anchor']=dict(entry,unit=data['anchor']['unit'])
        data['style']=style
    else:
        anchor=data['anchor']
        if a.unit.strip()==anchor['unit'].strip():
            p.error('与首片单元重复。保留单集草稿，确认采用首片修订后再用 revise。')
        if entry['file']==anchor['file'] or entry['sha256']==anchor['sha256']:
            p.error('不能把首片路径或首片副本登记成另一集')
        source=root/anchor['file']
        if not source.is_file() or fingerprint(source)!=anchor['sha256']:
            print('警告：原首片已移动或改变。请 scan 查找同指纹文件并对照已保存风格。',file=sys.stderr)
        data['episodes'].append(dict(entry,unit=a.unit,style_version=len(data['history'])+1))
    save(path,data)
    return {'saved':str(path),'anchor':data['anchor']['file'],'version':len(data['history'])+1}
if __name__=='__main__':
    try:
        print(json.dumps(run(),ensure_ascii=False,indent=2))
    except (ValueError,OSError,sp.SubprocessError,KeyError,TypeError,AttributeError) as e:
        sys.exit('检查文件、ffprobe 或配置：'+str(e))
