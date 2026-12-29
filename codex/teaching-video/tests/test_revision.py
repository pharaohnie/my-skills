"""Synthetic revision fixtures. No external assets, services or user configuration."""
from pathlib import Path
import sys
import subprocess as sp
from types import SimpleNamespace
import tempfile
import unittest
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import revision as rev
import media


class Revision(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)

    def test_order_links_and_reuse(self):
        doc=self.d/'notes.docx'
        with ZipFile(doc,'w') as z:
            z.writestr('word/document.xml',f"""<w:document xmlns:w="{rev.W[1:-1]}" xmlns:r="{rev.R[1:-1]}">
            <w:p><w:t>one</w:t><blip r:embed="b"/><w:commentReference w:id="5"/></w:p>
            <w:tbl><w:p><blip r:embed="a"/><blip r:embed="b"/><blip r:link="x"/></w:p></w:tbl></w:document>""")
            z.writestr('word/comments.xml',f'<w:comments xmlns:w="{rev.W[1:-1]}"><w:comment w:id="5"><w:t>note</w:t></w:comment></w:comments>')
            z.writestr('word/_rels/document.xml.rels','<rels><r Id="a" Target="media/1.png"/><r Id="b" Target="media/2.png"/><r Id="x" TargetMode="External" Target="https://example.invalid"/></rels>')
            for n in '12':
                z.writestr('word/media/'+n+'.png',n)
        out=self.d/'out'
        data=rev.extract(doc,out)
        a,b=[r['parts'] for r in data['paragraphs']]
        self.assertEqual((out/a[1]['image']).read_bytes(),b'2')
        self.assertEqual(a[1],b[1])
        self.assertIn('warning',b[-1])
        self.assertEqual(data['comments'][a[-1]['comment']],'note')
        with self.assertRaises(FileExistsError):
            rev.extract(doc,out)

    def test_revoice(self):
        old,new,meta,wav,srt,soft=[self.d/x for x in ['original.mp4','new.mp4','meta.txt','voice.wav','sub.srt','soft.mp4']]
        meta.write_text(';FFMETADATA1\ntitle=Example\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=1000\ntitle=Intro\n')
        srt.write_text('1\n00:00:00,100 --> 00:00:00,800\nExample\n')
        sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=blue:s=128x96:d=1','-f','lavfi','-i','sine=frequency=300:duration=1:sample_rate=48000','-i',meta,'-map_metadata','2','-map_chapters','2','-c:v','libx264','-c:a','aac',old],check=True)
        sp.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=600:duration=1:sample_rate=48000',wav],check=True)
        args=SimpleNamespace(output=new,picture=old,audio=wav,srt=srt,metadata_from=old,keep_audio=False,soft=False,timeout=30)
        media.mux(args,media.cues(srt))
        self.assertEqual(rev.info(new)['title'],'Example')
        self.assertEqual(len(rev.info(new)['chapters']),2)
        self.assertFalse(rev.compare(old,new,'video')['differences'])
        self.assertIn('audio_payload',rev.compare(old,new,'audio')['differences'])
        self.assertIn('file',rev.compare(old,new,'file')['differences'])
        args.output=self.d/'copy.mp4'
        args.audio=old
        args.metadata_from=None
        args.keep_audio=True
        media.mux(args,media.cues(srt))
        self.assertFalse(rev.compare(old,args.output,'audio')['differences'])
        args.audio=wav
        args.metadata_from=old
        args.keep_audio=False
        args.output=soft
        args.soft=True
        media.mux(args,media.cues(srt))
        self.assertIn('subtitle',rev.info(soft)['tracks'])
        args.keep_audio=True
        with self.assertRaises(ValueError):
            media.mux(args,media.cues(srt))
