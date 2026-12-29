"""Self-contained offline regression checks, no credentials or API calls."""
from pathlib import Path
import sys
import json
import tempfile
import unittest
import subprocess as sp
import shutil
import os
from unittest.mock import patch

S=Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(S))
import doubao, media
from release_fixture import fixture


class SkillTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.style=self.root/'style.json'
        self.style.write_text(json.dumps({k:{'value':'blue'} for k in ['visual','narration','captions','teaching','evidence']}))

    def cli(self,script,*args,ok=True):
        result=sp.run([sys.executable,'-B',str(S/script),*map(str,args)],capture_output=True,text=True,
                      cwd=self.root,env={'PATH':os.environ['PATH'],'HOME':str(self.root)})
        self.assertEqual(result.returncode==0,ok,result.stderr)
        return result.stdout

    def test_resource(self):
        self.assertEqual(doubao.resource_for('S_demo'),'seed-icl-2.0')
        self.assertEqual(doubao.resource_for('public'),'seed-tts-2.0')
        self.cli('doubao.py','--voice','public','--text','一','-o','a.mp3','--dry-run')
        self.cli('doubao.py','--voice','public','--text','一','-o','a.mp3',ok=False)
        self.cli('doubao.py','--voice','public','--resource-id','seed-icl-2.0','--text','一','-o','a.mp3','--dry-run',ok=False)
        self.assertFalse((self.root/'a.mp3').exists())

    def test_clean_home(self):
        with patch.dict(os.environ,{'HOME':str(self.root),'ARK_API_KEY':'test-only'},clear=True):
            self.assertEqual(doubao.config(),{'ARK_API_KEY':'test-only'})

    def test_cues(self):
        path=self.root/'字幕.srt'
        rows=[dict(text='平面',startTime=.123,endTime=1),dict(text='图形',startTime=1,endTime=2.456)]
        path.write_text(doubao.subtitle(rows))
        self.assertEqual(media.cues(path)[1]['end_ms'],2456)
        path.write_text(path.read_text().replace('01,000 -->','00,500 -->'))
        with self.assertRaises(ValueError):
            media.cues(path)
        with self.assertRaises(ValueError):
            doubao.subtitle([])

    def series(self,action,*args,book='A',ok=True):
        if ok and '--video' in args:
            args=(*args,'--release',fixture(args[args.index('--video')+1]))
        result=self.cli('series.py',action,self.root,book,*args,ok=ok)
        if ok:return json.loads(result)

    def movie(self,name,color):
        path=self.root/name
        sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c='+color+':s=160x90:r=25:d=0.4',
                '-f','lavfi','-i','anullsrc=d=0.4','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True)
        return path

    def adopt(self):
        a=self.movie('03.mp4','blue')
        self.series('adopt','--unit','03','--video',a,'--style',self.style,'--reason','缺少验收',ok=False)
        self.series('adopt','--unit','03','--video',a,'--style',self.style,'--reason','初版')
        return a

    def test_series(self):
        self.assertEqual(self.series('scan')['status'],'unbound')
        self.assertFalse((self.root/'.teaching-video').exists())
        a=self.adopt()
        b=self.movie('01.mp4','orange')
        old=self.root/'03-test'/'release.json'
        self.series('episode','--unit','01','--video',b,'--reason','错版','--release',old,ok=False)
        self.series('revise','--style',self.style,'--video',b,'--reason','漏验',ok=False)
        self.assertEqual(self.series('show')['episodes'],[])
        self.series('episode','--unit','01','--video',b,'--reason','仅本集橙色')
        self.assertEqual(self.series('show')['anchor']['unit'],'03')
        self.assertEqual(self.series('show')['style']['visual']['value'],'blue')
        self.assertIsNone(self.series('show',book='B'))
        self.series('adopt','--unit','01','--video',b,'--style',self.style,'--reason','重复',ok=False)
        self.series('episode','--unit','03','--video',b,'--reason','错误','--release',self.root/'01-test'/'release.json',ok=False)
        self.series('episode','--unit','02','--video',a,'--reason','错误','--release',old,ok=False)
        a.rename(self.root/'move.mp4')
        self.assertEqual(self.series('scan')['status'],'matched')
        (self.root/'move.mp4').unlink()
        shutil.copy2(b,a)
        self.assertEqual(self.series('scan')['status'],'missing_or_changed')
        self.series('episode','--unit','02','--video',a,'--reason','错误','--release',old,ok=False)
        self.style.write_text(self.style.read_text().replace('blue','green'))
        self.series('revise','--style',self.style,'--reason','用户指定后续统一绿色')
        r=self.series('show')
        self.assertEqual(r['style']['visual']['value'],'green')
        self.assertEqual(r['history'][0]['style']['visual']['value'],'blue')

    def test_bad_input(self):
        (self.root/'broken.mp4').write_bytes(b'xxx')
        self.assertTrue(self.series('scan')['videos'][0]['invalid'])
        self.series('scan',book='../B',ok=False)
        path=self.movie('样片.mp4','black')
        self.assertIn('review',next(x for x in self.series('scan')['videos'] if x['file']==path.name))
        with self.assertRaises(ValueError):
            media.audit(path,[dict(end_ms=300)])

if __name__=='__main__':
    unittest.main()
