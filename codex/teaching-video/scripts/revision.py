"""Extract ordered review material or check a locked-timeline revision."""
import argparse
import json
from pathlib import Path
import posixpath
import subprocess as sp
import sys
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
from series import fingerprint

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'


def extract(doc, folder):
    """Only materialize embedded images, never follow links or archive paths."""
    with ZipFile(doc) as z:
        body = ET.fromstring(z.read('word/document.xml'))
        rels = {r.get('Id'): r for r in ET.fromstring(z.read('word/_rels/document.xml.rels'))}
        comments = {}
        if 'word/comments.xml' in z.namelist():
            for item in ET.fromstring(z.read('word/comments.xml')):
                comments[item.get(W+'id')] = ''.join(t.text or '' for t in item.iter(W+'t'))
        folder.mkdir(parents=True, exist_ok=False)
        rows, images = [], {}
        for i, para in enumerate(body.iter(W+'p'), 1):
            parts = []
            for node in para.iter():
                tag = node.tag.split('}')[-1]
                if node.tag == W+'t':
                    parts.append(node.text or '')
                elif tag in ('commentRangeStart', 'commentReference'):
                    parts.append({'comment': node.get(W+'id')})
                elif tag in ('blip', 'imagedata'):
                    rid = node.get(R+'embed') or node.get(R+'id') or node.get(R+'link')
                    rel = rels.get(rid)
                    ref = {'relationship': rid}
                    parts.append(ref)
                    if rel is None or rel.get('TargetMode') == 'External':
                        ref['warning'] = '外链或关系缺失，需人工核实'
                        continue
                    name = posixpath.normpath(posixpath.join('word', unquote(rel.get('Target','')))).lstrip('/')
                    ext = Path(name).suffix.lower()
                    if not name.startswith('word/media/') or ext not in ('.jpg','.jpeg','.png','.gif','.webp','.bmp','.tif','.tiff') or name not in z.namelist():
                        ref['warning'] = '缺图或格式未支持，需人工核实'
                        continue
                    if name not in images:
                        dest = folder / ('image-%04d%s' % (len(images)+1, ext))
                        dest.write_bytes(z.read(name))
                        images[name] = dest.name
                    ref['image'] = images[name]
            if parts:
                rows.append(dict(paragraph=i, parts=parts))
        data = dict(source_sha256=fingerprint(doc), paragraphs=rows, comments=comments)
        (folder/'index.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        return data


def info(path):
    cmd = ['ffprobe','-v','error','-show_chapters','-show_streams','-show_format','-of','json',str(path.resolve())]
    data = json.loads(sp.check_output(cmd))
    streams = data['streams']
    def first(kind):
        return next((s for s in streams if s['codec_type']==kind and not s.get('disposition',{}).get('attached_pic')), None)
    v, a = first('video'), first('audio')
    if not v or not a:
        raise ValueError('需要同时包含画面和音频的成片')
    chapters = [(round(float(c[k])*1000), c.get('tags',{}).get('title',''))
                for c in data['chapters'] for k in ('start_time','end_time')]
    return dict(sha256=fingerprint(path), title=data['format'].get('tags',{}).get('title',''),
                duration_ms=round(float(data['format']['duration'])*1000),
                video=[v.get(k) for k in ('width','height','avg_frame_rate','nb_frames')],
                audio=[a.get(k) for k in ('sample_rate','channels')], chapters=chapters,
                tracks=[s['codec_type'] for s in streams if s['codec_type']!='data'])


def compare(old, new, keep):
    x,y = info(old),info(new)
    changes = [k for k in x if k not in ('sha256','duration_ms') and x[k]!=y[k]]
    if abs(x['duration_ms']-y['duration_ms']) > 1:
        changes.append('duration_ms')
    if keep == 'file' and x['sha256']!=y['sha256']:
        changes.append('file')
    if keep in ('audio','video'):
        def digest(path):
            return sp.check_output(['ffmpeg','-v','error','-nostdin','-i',str(path.resolve()),
                '-map','0:'+('a' if keep=='audio' else 'V'),'-c','copy','-f','streamhash','-hash','sha256','-'])
        if digest(old)!=digest(new):
            changes.append(keep+'_payload')
    return dict(before=x, after=y, keep=keep, differences=changes)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='cmd',required=True)
    p=sub.add_parser('docx')
    p.add_argument('doc',type=Path)
    p.add_argument('folder',type=Path)
    p=sub.add_parser('compare')
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    p.add_argument('--keep',choices=['file','audio','video','none'],default='none')
    args=parser.parse_args()
    try:
        if args.cmd=='docx':
            extract(args.doc,args.folder)
            print(args.folder/'index.json')
        else:
            result=compare(args.old,args.new,args.keep)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            sys.exit(int(bool(result['differences'])))
    except (BadZipFile,ET.ParseError,OSError,KeyError,ValueError,sp.SubprocessError) as err:
        sys.exit(str(err))
