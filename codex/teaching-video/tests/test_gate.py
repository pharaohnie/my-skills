"""Test the mechanical boundary separately from reviewers' subject judgments."""
from pathlib import Path
import json
import subprocess as sp
import tempfile
import unittest
from copy import deepcopy
from release_fixture import gate, f, fixture, write


class GateTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.ev=self.root/'ev'
        self.ev.mkdir()
        self.packet=dict(scope='lesson',duration_ms=400,
            shots=[dict(id='demo',mode='motion',start_ms=0,end_ms=400)])
        self.sha=f.fingerprint(write(self.ev/'packet.json',self.packet))
        for role in gate.ROLES:
            row=dict(id='demo',visual='先左后右',speech='无声',caption='无字幕',
                     comparison=role+' p1',sequence='0、200、400 ms 从左移至右',issues=[])
            write(self.ev/(role+'.json'),dict(agent=role,role=role,packet_sha256=self.sha,shots=[row]))

    def check(self,agents=None):
        return gate.reports(self.ev,self.packet,set() if agents is None else agents)

    def test_incomplete_report(self):
        path=self.ev/'visual.json'
        report=json.loads(path.read_text())
        for status in ('blocked','partial','pending'):
            write(path,dict(report,status=status))
            with self.assertRaises(ValueError):
                self.check()

    def test_coverage(self):
        self.check()
        for name,val in [('start_ms',1),('end_ms',399)]:
            with self.subTest(name=name):
                old=self.packet['shots'][0][name]
                self.packet['shots'][0][name]=val
                with self.assertRaises(ValueError): self.check()
                self.packet['shots'][0][name]=old
        self.packet['scope']='sample'
        with self.assertRaises(ValueError): self.check()

    def test_independence(self):
        with self.assertRaises(ValueError): self.check({'audio'})
        path=self.ev/'visual.json'
        orig=f.load(path)
        for change in [dict(agent='SOURCE'),dict(packet_sha256='old'),dict(role='audio'),
                       dict(shots=[]),dict(shots=f.load(self.ev/'audio.json')['shots'])]:
            write(path,dict(orig,**change))
            with self.assertRaises(ValueError): self.check()
        path.unlink()
        with self.assertRaises(FileNotFoundError): self.check()

    def test_missing_observation(self):
        path=self.ev/'audio.json'
        data=f.load(path)
        for key in ('visual','speech','caption','comparison','sequence'):
            edited=deepcopy(data)
            edited['shots'][0][key]='NA: 未核查'
            write(path,edited)
            with self.assertRaises(ValueError): self.check()

    def test_motion_without_times(self):
        path=self.ev/'visual.json'
        data=f.load(path)
        data['shots'][0]['sequence']='看过了'
        write(path,data)
        with self.assertRaises(ValueError): self.check()

    def test_release(self):
        video=self.root/'movie.mp4'
        sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=s=160x90:r=25:d=0.4',
                '-f','lavfi','-i','anullsrc=d=0.4','-c:v','libx264',str(video)],check=True)
        manifest=fixture(video)
        self.assertEqual(gate.release(manifest)['agents'],4)
        folder=manifest.parent/'ev'
        report=folder/'source.json'
        data=f.load(report)
        data['shots'][0]['issues']=['需核实']
        write(report,data)
        with self.assertRaises(ValueError): gate.release(manifest)
        log=folder/'decisions.json'
        log.unlink()
        gate.collect(folder)
        with self.assertRaises(ValueError): gate.release(manifest)
        d=f.load(log)
        item=d['decisions']['source/a/1']
        item.update(status='fixed',basis='已修改')
        write(log,d)
        with self.assertRaises(ValueError): gate.release(manifest)
        item.update(status='dismissed',basis='p1 记号等价')
        write(log,d)
        self.assertEqual(gate.release(manifest)['agents'],4)
        d['decisions'].clear()
        write(log,d)
        with self.assertRaises(ValueError): gate.release(manifest)
