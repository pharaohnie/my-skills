"""Independent full-film reports. Validate traceability, never infer subject accuracy."""
from argparse import Namespace
from pathlib import Path
import re
import preflight

from fidelity import (audit, fingerprint, inventory, keyed, load, nonempty,
                      probe, require, save, verify_packet)
from contextlib import redirect_stdout
from io import StringIO

ROLES = ('source', 'visual', 'audio', 'teaching')


def observed(value):
    return nonempty(value) and not value.strip().lower().startswith(('<', 'na:', 'na：', '未查', '未听', '未看', '无法听', '不可用', '未核'))


def reports(folder, packet, agents):
    require(packet['scope'] == 'lesson', '抽查不能代替整片复核')
    shots = keyed(packet['shots'], '镜头')
    cursor = 0
    for shot in sorted(shots.values(), key=lambda x: x['start_ms']):
        require(shot['start_ms'] <= cursor, f'整片漏审，自 {cursor} ms 起')
        cursor = max(cursor, shot['end_ms'])
    require(cursor == packet['duration_ms'], '片尾未覆盖')
    binding = fingerprint(folder/'packet.json')
    seals, issues, seen = {}, {}, []
    for role in ROLES:
        path = folder/(role+'.json')
        report = load(path)
        require(report.get('status', 'complete') == 'complete',
                role+' 终审未完成，禁止以受阻或局部报告通过')
        agent = report['agent']
        require(observed(agent) and agent.strip().casefold() not in agents,
                role+' 需要新的独立代理身份')
        agents.add(agent.strip().casefold())
        require(report['role'] == role and report['packet_sha256'] == binding,
                role+' 角色错误或沿用了旧版报告')
        rows = keyed(report['shots'], role)
        require(rows not in seen, role+' 与其他代理的整份观察完全相同，请独立复查')
        seen.append(rows)
        require(rows.keys() == shots.keys(), role+' 镜头覆盖不完整或多出未知镜头')
        for sid, shot in shots.items():
            row = rows[sid]
            fields = ['visual','speech','caption','comparison']
            if shot['mode'] == 'motion':
                fields.append('sequence')
            for field in fields:
                require(observed(row.get(field)), f'{role}/{sid} 缺少实际观察 {field}')
            if shot['mode']=='motion':
                require(len(set(re.findall(r'\d+(?:[.:]\d+)*', row['sequence']))) >= 3,
                        f'{role}/{sid} 需要前中后至少三个不同的数字时刻')
            require(isinstance(row['issues'], list), 'issues 必须是数组')
            for n, text in enumerate(row['issues'], 1):
                require(observed(text), '问题描述无效')
                issues[f'{role}/{sid}/{n}'] = text
        seals[role] = fingerprint(path)
    return dict(packet_sha256=binding, reports=seals, issues=issues)


def collect(folder):
    evidence = reports(folder, load(folder/'packet.json'), set())
    decisions = {key: dict(status='pending', basis='') for key in evidence['issues']}
    save(folder/'decisions.json', dict(evidence, decisions=decisions))
    return dict(findings=len(decisions), file=str(folder/'decisions.json'))


def release(manifest):
    """Rebuild inventories, including failed rounds. Only the final audit may pass."""
    manifest = Path(manifest).resolve()
    cfg = load(manifest)
    root = manifest.parent
    rounds = cfg['rounds']
    require(isinstance(rounds, list) and rounds, '缺少审校轮次')
    agents, versions, trail = set(), set(), []
    production_agents = set()
    for index, item in enumerate(rounds):
        last = index == len(rounds)-1
        args = Namespace(source=root/cfg['source'], **{
            k:root/item[k] for k in ('video','plan','srt','folder')})
        require(nonempty(item.get('production')), '缺少本轮制作预检目录 production')
        folder = root/item['production']
        # Rejected exports may themselves fail the visual probe. Their recorded
        # issues and next-version evidence are checked below, never waived.
        ready = preflight.check(args.source, folder, args.video if last else None)
        require(ready == load(folder/'ready.json'), '制作证据已变化，请重做预检')
        production_agents.update(ready['agents'])
        data = inventory(args)
        require(all(ready['inputs'][k] == data['hashes'][k] for k in ('plan','srt')),
                '正式分镜或字幕与预检不符')
        require(probe(args.video)['channels'], '缺少音轨，无法完成旁白验收')
        hashes = data['hashes']
        version = (hashes['video'], hashes['srt'])
        require(version not in versions, '同一版本重复提交')
        versions.add(version)
        if last:
            with redirect_stdout(StringIO()):
                audit(args, data)
        else:
            verify_packet(args, data)
        evidence = reports(args.folder, data, agents)
        require(agents.isdisjoint(production_agents), '制作人员与终审人员重复')
        path = args.folder/'decisions.json'
        recorded = load(path)
        decisions = recorded.pop('decisions')
        require(recorded == evidence, '报告或问题已变更，请重新汇总')
        require(isinstance(decisions,dict) and decisions.keys()==evidence['issues'].keys(),
                '问题遗漏或来源不明')
        fixes = 0
        for key, decision in decisions.items():
            require(observed(decision.get('basis')), key+' 缺少核实依据')
            if decision['status'] == 'dismissed':
                continue
            require(not last and decision['status']=='fixed', key+' 未解决或缺少新版复验')
            target = root/rounds[index+1]['folder']/'packet.json'
            require(decision['next_packet']==fingerprint(target) and
                    observed(decision.get('verification')), key+' 未绑定下一轮复验证据')
            fixes += 1
        require(last or fixes, '前一轮无修复记录，检查版本顺序')
        trail.append(dict(preflight=fingerprint(folder/'ready.json'),packet=evidence['packet_sha256'],decisions=fingerprint(path),
                          review=fingerprint(args.folder/'review.json') if last else None))
    return dict(schema=2, production_agents=len(production_agents), video_sha256=hashes['video'], source_sha256=hashes['source'],
                manifest_sha256=fingerprint(manifest), rounds=trail, agents=len(agents))
