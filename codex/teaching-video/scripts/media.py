"""Cue timing, packaging, and postflight for a rendered lesson."""
import argparse
import json
from pathlib import Path
import re
import subprocess as sp
import sys
from series import probe


def cues(path):
    out=[]
    def to_ms(v):
        h,m,s,ms=map(int,re.split('[:,.]',v))
        if m>59 or s>59:
            raise ValueError('非法时间')
        return ((h*60+m)*60+s)*1000+ms
    for i,block in enumerate(re.split(r'\n\s*\n',path.read_text(encoding='utf-8-sig').strip()),1):
        parts=block.splitlines()
        if len(parts)<3 or not parts[0].isdigit():
            raise ValueError(f'字幕段 {i} 格式错误')
        match=re.fullmatch(r'(\d+:\d\d:\d\d[.,]\d{3})\s*-->\s*(\d+:\d\d:\d\d[.,]\d{3})',parts[1].strip())
        if not match:
            raise ValueError(f'字幕段 {i} 缺少有效时间码')
        s,e=map(to_ms,match.groups())
        if s>=e or (out and out[-1]['end_ms']>s):
            raise ValueError(f'字幕段 {i} 倒序或重叠')
        out.append(dict(id=i,start_ms=s,end_ms=e,text='\n'.join(parts[2:])))
    return out


def duration(path):
    return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path.resolve())]))


def mux(a,rows):
    v=probe(a.picture)
    if not a.keep_audio and abs(duration(a.audio)-v['seconds'])>.3:
        raise ValueError('时长相差超过 0.3 秒，先把观察停顿和片尾计入音画，再合成')
    if a.keep_audio:
        if abs(duration(a.audio)-v['seconds'])>.1:
            raise ValueError('保留音轨时新旧时长应一致')
        sound=['-c:a','copy','-map_chapters','1','-map_metadata','1']
    else:
        sound=['-c:a','aac','-aac_coder','fast','-b:a','128k','-ar','48000']
    if rows[-1]['end_ms']>v['seconds']*1000+60:
        raise ValueError('字幕越界')
    args=['ffmpeg','-v','error','-nostdin','-n','-i',str(a.picture.resolve()),'-i',str(a.audio.resolve())]
    origin=getattr(a,'metadata_from',None)
    if origin:
        if a.keep_audio or abs(duration(origin)-v['seconds'])>.1:
            raise ValueError('仅在重配且时间轴相同时指定原片元数据')
        args+=['-i',str(origin.resolve())]
        sound+=['-map_chapters','2','-map_metadata','2']
    elif not a.keep_audio:
        sound+=['-map_chapters','0']
    if a.soft:
        args+=['-i',str(a.srt.resolve())]
    args+=['-map','0:v:0','-map','1:a:0','-c:v','copy']+sound
    if a.soft:
        args+=['-map','3:0' if origin else '2:0','-c:s','mov_text','-disposition:s:0','default']
    timeout=getattr(a,'timeout',None)
    if timeout is not None and timeout<=0:
        raise ValueError('封装时限须为正秒数')
    sp.run(args+['-movflags','+faststart',str(a.output.resolve())],check=True,timeout=timeout)


def audit(video,rows,baseline=None):
    v=probe(video)
    if not v['channels']:
        raise ValueError('缺少音轨')
    if rows[-1]['end_ms']>v['seconds']*1000+60:
        raise ValueError('字幕越界')
    sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(video.resolve()),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    log=sp.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-i',str(video.resolve()),'-vn','-af',
                'ebur128=peak=true','-f','null','-'],stderr=sp.PIPE,text=True,check=True).stderr
    level=re.findall(r'\bI:\s+([-\d.inf]+) LUFS',log)
    peak=re.findall(r'Peak:\s+([-\d.inf]+) dBFS',log)
    if peak and peak[-1]=='-inf':
        raise ValueError('音轨静音')
    v.update(cues=len(rows),lufs=level[-1] if level else None,true_peak=peak[-1] if peak else None)
    if baseline:
        old=probe(baseline)
        v['review']={k:[old[k],v[k]] for k in ('size','fps','sample_rate','channels') if old[k]!=v[k]}
    return v


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    for name in ('timeline','mux','audit'):
        q=sub.add_parser(name)
        q.add_argument('srt',type=Path)
        if name=='mux':
            q.add_argument('picture',type=Path)
            q.add_argument('audio',type=Path)
            q.add_argument('output',type=Path)
            q.add_argument('--metadata-from',type=Path,help='copy title and chapters from a timeline-matched original')
            q.add_argument('--timeout',type=int,help='mux time limit in seconds, leave incomplete file for diagnosis')
            q.add_argument('--soft',action='store_true',help='add selectable subtitles when not already burned in')
            q.add_argument('--keep-audio',action='store_true',help='copy audio and chapters from previous video')
        elif name=='audit':
            q.add_argument('video',type=Path)
            q.add_argument('--baseline',type=Path)
    a=p.parse_args()
    try:
        rows=cues(a.srt)
        if a.cmd=='mux':
            mux(a,rows)
        result=rows if a.cmd=='timeline' else audit(a.output if a.cmd=='mux' else a.video,rows,getattr(a,'baseline',None))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,OSError,sp.SubprocessError) as e:
        sys.exit(str(e))
