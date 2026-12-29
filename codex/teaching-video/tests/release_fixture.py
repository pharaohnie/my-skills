"""Synthetic records for CLI tests only. Never used by production code."""
from argparse import Namespace
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import fidelity as f
import gate
import preflight as pre


def write(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    return path


def fixture(video):
    root = video.parent
    d = root/(video.stem+'-test')
    d.mkdir()
    source = write(d/'source.json', {'page':1, 'title':'色块'})
    srt = d/'demo.srt'
    srt.write_text('1\n00:00:00,000 --> 00:00:00,200\n色块\n',encoding='utf8')
    fact = dict(id='f',kind='source',locator='p1',conditions='全段',expect='显示色块',forbid='空屏')
    shot = dict(id='a',mode='still',facts=['f'],start_ms=0,end_ms=400,marks_ms=[100])
    plan = write(d/'plan.json',dict(scope='lesson',edition='测试',source_sha256=f.fingerprint(source),
                                   facts=[fact],shots=[shot]))
    folder = d/'ev'
    args=Namespace(video=video,srt=srt,plan=plan,source=source,folder=folder)
    f.prepare(args,f.inventory(args))
    path=folder/'review.json'
    data=f.load(path)
    row=data['checks'][0]
    row.update(visual='色块',speech='静音测试轨',caption='色块',comparison='p1 色块',verdict='match')
    write(path,data)
    for role in gate.ROLES:
        write(folder/(role+'.json'),dict(role=role,agent='test-'+role,packet_sha256=data['packet_sha256'],
              shots=[dict(row,id='a',comparison=role+' test p1',issues=[])]))
    gate.collect(folder)
    for role in pre.STUDIES:
        write(d/(role+'.json'),dict(agent='study-'+role,role=role,source_sha256=f.fingerprint(source),
              locator='p1',finding=role+' finding',risk='missing'))
    write(d/'synthesis.json',dict(basis='p1',decision='one shot'))
    write(d/'study.json',pre.research(source,d))
    brief=write(d/'brief.json',dict(prompt='still'))
    for role in ('content','geometry','sync'):
        write(d/(role+'.json'),dict(agent='stage-'+role,role=role,shots={'a':role+' checked'},
              issues=[],input_sha256=f.fingerprint(brief if role=='content' else video),
              srt_sha256=f.fingerprint(srt)))
    write(d/'production.json',dict(study='.',plan=plan.name,srt=srt.name,brief=brief.name,
          preview='../'+video.name, relations=[dict(id='r',component='shape',shot='a',kind='meaning',
          expect='shape',forbid='blank',observation='visible',status='verified',
          method='read',limitation='meaning')]))
    write(d/'ready.json',pre.check(source,d))
    return write(d/'release.json',dict(source=source.name,rounds=[
        dict(production='.',video='../'+video.name,plan=plan.name,srt=srt.name,folder='ev')]))
