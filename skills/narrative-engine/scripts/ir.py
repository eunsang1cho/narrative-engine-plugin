"""Validate, replay and project a Narrative Engine project using Python 3."""
import argparse, copy, hashlib, json, re
from pathlib import Path
import story
import validation


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def check(s):
    tables = ('world','sources','cast','scenes','edges','knowledge','directives','prose','metrics','locks')
    require(all(isinstance(s.get(k),dict) for k in tables), 'missing table')
    for key in tables:
        require(all(re.fullmatch('[A-Za-z0-9_.-]+', i) for i in s[key]), 'bad key')
    require(s['scenes'] and sorted(s['order']) == sorted(s['scenes']), 'invalid reading order')
    nodes = set(s['cast']) | set(s['scenes'])
    require(not set(s['cast']).intersection(s['scenes']), 'ambiguous node')
    for name in ('scenes','edges','knowledge','metrics','cast'):
        for i,row in s[name].items():
            require(row['status'] in ('explicit','inferred','proposed','approved','unknown','rejected'), i)
            refs = row['evidence']
            require(isinstance(refs,list) and all(p in s['sources'] for p in refs), i+' evidence')
            require(refs or row['status'] in ('proposed','approved','unknown','rejected'), i+' unsupported')
    for i,row in s['scenes'].items():
        require(row['title'].strip() and set(row['actors']) <= s['cast'].keys(), i+' cast')
    for i,row in s['edges'].items():
        require(row['from'] in nodes and row['to'] in nodes and row['kind'].strip(), i+' edge')
    for i,row in s['knowledge'].items():
        require(row['actor'] in s['cast'] and row['scene'] in s['scenes'], i+' knowledge')
    for i,row in s['metrics'].items():
        require(row['method'] and row['inputs'] and 'value' in row, i+' metric')
    require(s['prose'].keys() <= s['scenes'].keys(), 'orphan prose')
    digest(s)


def patch(state, ops):
    # RFC 6902 subset for object members. Replace ordered arrays as units.
    s = copy.deepcopy(state)
    require(isinstance(ops,list) and ops, 'empty patch')
    for op in ops:
        path, action = op['path'], op['op']
        require(re.fullmatch(r'(/[A-Za-z0-9_.-]+)+',path), 'invalid path')
        keys = path[1:].split('/')
        require(keys[0] in s and keys[0] not in ('sources','locks','imported','sourceStyle'), 'protected path')
        for lock in state['locks'].values():
            require(not ((path+'/').startswith(lock+'/') or (lock+'/').startswith(path+'/')), 'locked')
        parent = s
        for key in keys[:-1]:
            parent = parent[key]
        key = keys[-1]
        require(isinstance(parent,dict), 'replace whole arrays')
        if action == 'add':
            require(key not in parent, 'duplicate')
        else:
            require(key in parent and action in ('replace','remove','test'), 'bad operation')
        if action == 'test':
            require(digest(parent[key]) == digest(op['value']), 'test failed')
        elif action == 'remove':
            del parent[key]
        else:
            parent[key] = copy.deepcopy(op['value'])
    check(s)
    return s


def replay(doc, number=None):
    require(doc['schema']=='NE-1' and doc['project'], 'unknown project format')
    s = doc['base']
    check(s)
    require(digest(s)==doc['baseHash'], 'changed baseline')
    snapshots = [s]
    for n,item in enumerate(doc['history']):
        require(item['project']==doc['project'] and item['revision']==n and item['before']==digest(s), 'stale history')
        require(item['approval'].strip(), 'missing approval')
        s = patch(s,item['patch'])
        require(item['after']==digest(s), 'changed revision')
        snapshots.append(s)
    if number is None:
        return s
    require(0 <= number < len(snapshots), 'revision out of range')
    return snapshots[number]


def pending(doc, revision):
    if not revision:
        return set(doc['base'].get('imported',{}).get('pending',[]))
    return set(doc['history'][revision-1].get('pending', []))


def graph(state):
    nodes = {}
    for table, label in [('cast', 'name'), ('scenes', 'title')]:
        for key, row in state[table].items():
            nodes[key] = dict(label=row.get(label, key), status=row['status'],
                              evidence=row['evidence'], table=table)
    edges = {key: row for key, row in state['edges'].items()
             if row['status'] != 'rejected'}
    appearances = {key: row['actors'] for key, row in state['scenes'].items()}
    return dict(nodes=nodes, edges=edges, order=state['order'],
                appearances=appearances, knowledge=state['knowledge'])


def differences(old, new, path=''):
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            pointer = path + '/' + key.replace('~', '~0').replace('/', '~1')
            if key not in old:
                yield dict(path=pointer, op='add', after=new[key])
            elif key not in new:
                yield dict(path=pointer, op='remove', before=old[key])
            else:
                yield from differences(old[key], new[key], pointer)
    elif digest(old) != digest(new):
        yield dict(path=path, op='replace', before=old, after=new)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('action',choices=['init','check','view','preview','apply','inspect','graph','diff'])
    ap.add_argument('file')
    ap.add_argument('--project')
    ap.add_argument('--revision',type=int)
    ap.add_argument('--proposal')
    ap.add_argument('--approval')
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    def read(path):
        return json.loads(Path(path).read_text(encoding='utf-8'))
    doc = read(a.file)
    if doc.get('version') in ('0.1','0.2'):
        require(a.action in ('init','check','view','inspect'), 'Run init before editing imported IR')
        foreign_id = doc['revision']
        doc = story.convert(doc)
        if a.action != 'init':
            doc = dict(schema='NE-1',project=foreign_id,base=doc,baseHash=digest(doc),history=[])
    if a.action == 'init':
        require(a.project and 'history' not in doc, 'need a new project ID and raw state')
        check(doc)
        profile = validation.source_style(doc)
        if profile:
            doc['sourceStyle'] = profile
        doc = dict(schema='NE-1',project=a.project,base=doc,baseHash=digest(doc),history=[])
    require(a.revision is None or a.action in ('view','graph','diff'),'historical view only')
    s = replay(doc,a.revision)
    n = len(doc['history']) if a.revision is None else a.revision
    result = dict(project=doc['project'],revision=n,before=digest(s))
    if a.action == 'graph':
        result.update(graph=graph(s), pending=sorted(pending(doc,n)),
                      warnings=story.audit(s)+story.check_knowledge(s,story.simulate(s)))
    if a.action == 'diff':
        require(a.revision is not None, 'select the starting revision')
        latest = replay(doc)
        result.update(toRevision=len(doc['history']), after=digest(latest),
                      diff=list(differences(s, latest)))
    if a.action == 'view':
        result['state'] = s
    if a.action in ('view','inspect','check'):
        report = story.simulate(s)
        diagnostics = validation.validate(s, report, {})
        issues = story.audit(s) + story.check_knowledge(s,report) + diagnostics['blockers']
        for key, row in report['report'].items():
            if row['failures'] or row['errors']:
                issues.append(key+' unresolved conditions or directives')
        if not report['timeKnown']:
            issues.append('Unknown world chronology')
        if a.action == 'check' and issues:
            result['warnings'] = issues
        if a.action != 'check':
            result.update(replay=report, diagnostics=diagnostics, warnings=issues, pending=sorted(pending(doc,n)))
    if a.action in ('preview','apply'):
        item = read(a.proposal)
        require(all(item[k]==v for k,v in result.items()), 'wrong project or stale revision')
        updated = patch(s,item['patch'])
        observations = item.get('observations', {})
        analysis = story.analyze(s, updated, observations)
        diagnostics = validation.validate(updated, analysis['replay'], observations)
        analysis['diagnostics'] = diagnostics
        analysis['blockers'].extend(diagnostics['blockers'])
        if analysis['changes'].get('prose') and s['order'] != updated['order']:
            analysis['blockers'].append('Review changed scene order before drafting')
        outstanding = pending(doc,n)
        outstanding.update(analysis['review'])
        outstanding.intersection_update(updated['scenes'])
        for key in observations:
            require(key in updated['prose'], 'Missing draft '+key)
            if updated['prose'].get(key) == s['prose'].get(key):
                analysis['blockers'].extend(story.review_prose(
                    updated,key,observations,analysis['replay']['report'][key]['rules']))
            require(any(op['path'] == '/prose/'+key or
                        (op['path'] == '/prose' and key in analysis['changes'].get('prose', []))
                        for op in item['patch']), 'Observation outside selected prose '+key)
        if not analysis['changes'] and not observations and s['order'] == updated['order']:
            analysis['blockers'].append('Empty change')
        analysis['blockers'] = sorted(set(analysis['blockers']))
        if analysis['blockers']:
            analysis['effort']['score'] = None
        selected = sorted(observations)
        projected = validation.run_rules('coverage', dict(
            pending=sorted(outstanding), selected=selected, validated=selected,
            blockers=analysis['blockers'], approved=True))
        result.update(diff=list(differences(s,updated)), patch=item['patch'],
                      after=digest(updated),observations=observations,
                      analysis=analysis,pending=sorted(outstanding),pendingAfterApproval=projected)
        if a.action == 'apply':
            require(not analysis['blockers'], 'Resolve blockers in preview before applying')
            require(item==result and a.approval and a.approval.strip(), 'require exact preview and approval')
            doc['history'].append(dict(result,approval=a.approval,pending=projected))
            replay(doc)
    if a.action in ('init','apply'):
        require(a.out,'new output filename required')
        result = doc
    output = json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
    if a.out:
        with open(a.out,'x',encoding='utf-8') as f:
            f.write(output+'\n')
    else:
        print(output)


if __name__=='__main__':
    main()
