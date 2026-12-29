"""Offline, discipline-neutral validation of stage checks and decoded crops."""
from pathlib import Path
import subprocess as sp
import tempfile
import unittest

from release_fixture import fixture, f, gate, pre, write


class ProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.video = Path(cls.tmp.name)/'preview.mp4'
        sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=64x48:r=10:d=0.4',
                '-f','lavfi','-i','anullsrc=d=0.4','-vf',
                'drawbox=x=0:y=14:w=64:h=4:color=white:t=fill,'
                "drawbox=x=31:y=14:w=1:h=4:color=black:t=fill:enable='eq(n,2)',"
                "drawbox=x=2:y=18:w=3:h=1:color=white:t=fill:enable='eq(n,3)'",
                '-c:v','libx264','-crf','0',str(cls.video)],check=True)
        cls.manifest = fixture(cls.video)
        cls.root = cls.manifest.parent

    def replace(self, file, **changes):
        path = self.root/file
        self.addCleanup(path.write_bytes,path.read_bytes())
        write(path,dict(f.load(path),**changes))

    def rejects(self):
        with self.assertRaises((ValueError,KeyError,FileNotFoundError)):
            gate.release(self.manifest)

    def test_missing_stage(self):
        self.replace('release.json',rounds=[{k:v for k,v in f.load(self.manifest)['rounds'][0].items()
                                            if k!='production'}])
        self.rejects()

    def test_no_research(self):
        path = self.root/'view.json'
        self.addCleanup(path.write_bytes,path.read_bytes())
        path.unlink()
        self.rejects()

    def test_duplicate_identity(self):
        self.replace('logic.json',agent=' STUDY-text ')
        with self.assertRaises(ValueError):
            pre.research(self.root/'source.json',self.root)

    def test_source_change(self):
        self.replace('text.json',source_sha256='0'*64)
        self.rejects()

    def test_no_relation(self):
        self.replace('production.json',relations=[])
        self.rejects()

    def test_no_observation(self):
        self.replace('geometry.json',shots={})
        self.rejects()

    def test_no_motion_report(self):
        self.replace('plan.json',shots=[dict(id='a',mode='motion')])
        with self.assertRaises(FileNotFoundError):
            pre.check(self.root/'source.json',self.root)

    def test_pending(self):
        self.replace('sync.json',issues=['unresolved'])
        self.rejects()

    def test_stale_preview(self):
        self.replace('geometry.json',input_sha256='wrong')
        self.rejects()

    def test_final_independence(self):
        self.replace('content.json',agent='test-visual')
        self.replace('ready.json',**pre.check(self.root/'source.json',self.root))
        with self.assertRaisesRegex(ValueError,'终审人员重复'):
            gate.release(self.manifest)

    def rule(self):
        return dict(metric='horizontal',rect=[0,12,64,8],low=[170]*3,high=[255]*3,
                    frames=[0,4],range=[1,1])

    def test_single_frame_break(self):
        self.assertEqual(pre.measure(self.video,self.rule()),dict(first=2,failed=1,checked=4))

    def test_single_frame_overflow(self):
        rule=dict(self.rule(),metric='count',rect=[0,18,64,2],range=[0,0])
        self.assertEqual(pre.measure(self.video,rule),dict(first=3,failed=1,checked=4))

    def test_unwanted_contact(self):
        rule=dict(self.rule(),metric='vertical',rect=[0,14,10,5],range=[0,0])
        self.assertEqual(pre.measure(self.video,rule)['first'],3)

    def test_incomplete_decode(self):
        with self.assertRaises(ValueError):
            pre.measure(self.video,dict(self.rule(),frames=[0,5]))

    def test_counterexample_required(self):
        row=f.load(self.root/'production.json')['relations'][0]
        self.replace('production.json',relations=[dict(row,rule=dict(self.rule(),frames=[0,2]),
                                                      negative='../preview.mp4')])
        with self.assertRaisesRegex(ValueError,'校准'):
            pre.check(self.root/'source.json',self.root)

    def test_wrong_shot(self):
        row=f.load(self.root/'production.json')['relations'][0]
        self.replace('production.json',relations=[dict(row,rule=dict(self.rule(),frames=[4,5]),
                                                      negative='../preview.mp4')])
        with self.assertRaisesRegex(ValueError,'指定镜头'):
            pre.check(self.root/'source.json',self.root)

    def test_reuse_requires_first_render(self):
        self.replace('plan.json',shots=[dict(id=k,mode='still') for k in ['a','b']])
        for role in ('geometry','content','sync'):
            self.replace(role+'.json',shots={'a':'first','b':'second'})
        row=f.load(self.root/'production.json')['relations'][0]
        self.replace('production.json',relations=[row,dict(row,id='second',shot='b')])
        with self.assertRaisesRegex(ValueError,'首绘'):
            pre.check(self.root/'source.json',self.root)
        spec = write(self.root/'sample.json',dict(row,sample='../preview.mp4'))
        receipt = write(self.root/'first.json',pre.component(spec))
        self.replace('production.json',components={'shape':dict(spec=spec.name,receipt=receipt.name)})
        pre.check(self.root/'source.json',self.root)
        self.replace('sample.json',observation='changed')
        with self.assertRaisesRegex(ValueError,'过期'):
            pre.check(self.root/'source.json',self.root)
