"""Offline CLI checks using temporary source material and a local test pattern."""
import copy
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1]/'scripts'/'fidelity.py'


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.src = cls.base/'原始讲义.txt'
        cls.src.write_text('原分母不能为零。甲先于乙。该规则通常适用。',encoding='utf8')
        cls.video = cls.base/'样片.mp4'
        sp.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=128x96:rate=10:d=2',
                '-c:v','mpeg4',str(cls.video)],check=True)
        cls.srt = cls.base/'字幕.srt'
        cls.srt.write_text('1\n00:00:00,000 --> 00:00:01,000\n分母非零\n\n'
                           '2\n00:00:01,000 --> 00:00:02,000\n甲先于乙，通常成立。\n',encoding='utf8')
        sha = sp.check_output([sys.executable,'-B',str(SCRIPT),'source',str(cls.src)],text=True).strip()
        cls.baseplan = dict(edition='自编讲义',source_sha256=sha,scope='lesson',
            facts=[dict(id=k,kind='source',locator='第一章第'+str(n)+'句',conditions='讲义示例范围',
                        expect=e,forbid=f) for n,(k,e,f) in enumerate([
                        ('math','分母非零','省去非零条件'),('time','甲先于乙','颠倒时间顺序'),
                        ('language','通常成立','改成一定成立')],1)],
            shots=[dict(id='demo',facts=['math'],mode='motion',start_ms=0,end_ms=1000,
                        marks_ms=[100,500,900],caption_contains=['非零']),
                   dict(id='review',facts=['math','time','language'],mode='still',start_ms=1000,
                        end_ms=2000,marks_ms=[1500],caption_excludes=['乙先于甲','一定成立'])])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.plan = copy.deepcopy(self.baseplan)
        self.path = self.base/self._testMethodName
        self.path.mkdir()
        self.manifest = self.path/'plan.json'
        self.packet = self.path/'review'
        self.results = self.packet/'review.json'

    def cli(self, action, ok=True):
        self.manifest.write_text(json.dumps(self.plan))
        r = sp.run([sys.executable,'-B',str(SCRIPT),action,str(self.src),str(self.manifest),
                    str(self.video),str(self.srt),str(self.packet)],capture_output=True,text=True)
        self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
        if not ok:
            self.assertIn('教材核查未完成',r.stderr)
        return r.stdout

    def ready(self):
        self.cli('prepare')
        review=json.loads(self.results.read_text())
        # Synthetic observations test record handling, not recognition of image content.
        for item in review['checks']:
            item.update(verdict='match',visual='合成测试观察',speech='NA:静音样片',
                        caption='测试字样',comparison='模拟对照结果',sequence='前中后三段模拟观察')
        return review

    def test_records(self):
        review=self.ready()
        self.cli('audit',False)
        self.results.write_text(json.dumps(review))
        self.assertTrue(json.loads(self.cli('audit'))['record_complete'])
        for field,bad in [('sequence',''),('verdict','mismatch'),('speech','NA:'),('comparison','')]:
            changed=copy.deepcopy(review)
            changed['checks'][0][field]=bad
            self.results.write_text(json.dumps(changed))
            self.cli('audit',False)
        for items in (review['checks'][:1],review['checks']*2):
            self.results.write_text(json.dumps(dict(review,checks=items)))
            self.cli('audit',False)

    def test_source_and_spans(self):
        for patch in [dict(id='review'),dict(end_ms=2500),dict(marks_ms=[20,20,30]),
                      dict(marks_ms=[50]),dict(facts=['missing']),dict(start_ms=1),
                      dict(caption_contains=['分母为零'])]:
            self.plan=copy.deepcopy(self.baseplan)
            self.plan['shots'][0].update(patch)
            self.cli('prepare',False)
        self.plan=copy.deepcopy(self.baseplan)
        self.plan['source_sha256']='other'
        self.cli('prepare',False)

    def test_subtitle_counterexamples(self):
        original=self.srt.read_text()
        try:
            for before,after in [('分母非零','可以为零'),('甲先于乙','乙先于甲'),('通常成立','一定成立')]:
                self.srt.write_text(original.replace(before,after))
                self.cli('prepare',False)
        finally:
            self.srt.write_text(original)

    def test_displayed_frame(self):
        self.plan['shots'][0]['marks_ms']=[1,2,3]
        self.cli('prepare',False)
        self.plan['shots'][0]['marks_ms']=[0,500,999]
        self.cli('prepare')
        shots=json.loads((self.packet/'packet.json').read_text())['shots']
        self.assertEqual(shots[0]['frames'][-1],dict(index=9,pts_ms=900))
        raw=sp.check_output(['ffmpeg','-v','error','-i',str(self.video),
            '-vf',"select='eq(n,9)'",'-frames:v','1','-c:v','png','-f','image2pipe','-'])
        self.assertEqual(raw,(self.packet/'0001-03-999ms.png').read_bytes())

    def test_stale(self):
        self.results.write_text(json.dumps(self.ready()))
        self.plan['facts'][0]['conditions']='另一个范围'
        self.cli('audit',False)
        self.plan=copy.deepcopy(self.baseplan)
        for path in (self.video,self.srt,next(self.packet.glob('*.png'))):
            original=path.read_bytes()
            try:
                path.write_bytes(original+b' ')
                self.cli('audit',False)
            finally:
                path.write_bytes(original)
        self.cli('audit')


if __name__=='__main__':
    unittest.main()
