"""Build a source-preserving NE-1 project from plain text and a host interpretation."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

import ir
import session
import story
import validation


def blocks(raw):
    # Keep every separator with its preceding paragraph, including mixed line endings.
    rows = []
    start = 0
    for match in re.finditer(r'(?:\r\n|\r(?!\n)|\n)(?:[ \t]*(?:\r\n|\r(?!\n)|\n))+', raw):
        if raw[start:match.start()].strip():
            rows.append(raw[start:match.end()])
            start = match.end()
    if raw[start:].strip() or not rows:
        rows.append(raw[start:])
    else:
        rows[-1] += raw[start:]
    return rows


def scan(raw):
    ir.require(raw.lstrip('\ufeff').strip() and '\0' not in raw, 'Expected nonempty UTF-8 text')
    return dict(source=sha256(raw.encode()).hexdigest(),
                paragraphs=[dict(number=i, length=len(t), first=t[:64])
                            for i,t in enumerate(blocks(raw),1)])


def prepare(raw, mode, mapping, project):
    fingerprint = scan(raw)['source']
    ir.require(mapping['source'] == fingerprint, 'Source changed since intake')
    ir.require(mode in ('premise','import') and mapping['mode'] == mode, 'Mode mismatch')
    imported = mode == 'import'
    parts = blocks(raw)
    sources = {f'p{i}':t for i,t in enumerate(parts,1)} if imported else {'prompt':raw}
    state = {k:{} for k in ('edges','knowledge','metrics','directives','locks','prose','scenes','cast')}
    state.update(order=[], world=dict(initial=mapping.get('initial',{})), sources=sources,
                 intake=dict(mode=mode, source=fingerprint, coverage='partial'))
    rows = mapping['scenes']
    ir.require(rows and isinstance(rows,list), 'Missing scenes')
    if imported:
        starts = [row['start'] for row in rows]
        ir.require(all(type(n) is int for n in starts) and starts[0]==1 and
                   starts==sorted(set(starts)) and starts[-1]<=len(parts), 'Invalid paragraph coverage')
        starts.append(len(parts)+1)
    for i,row in enumerate(rows):
        sid = row['id']
        ir.require(sid not in state['scenes'], 'Duplicate scene ID')
        refs = [f'p{n}' for n in range(starts[i], starts[i+1])] if imported else ['prompt']
        text = ''.join(sources[k] for k in refs)
        if imported:
            state['prose'][sid] = text
        actors = row.get('actors',{})
        ir.require(isinstance(actors,dict), 'Map each actor ID to a name')
        for uid,name in actors.items():
            ir.require(name.strip() and (not imported or name in text), 'Unanchored actor '+uid)
            anchors = [k for k in refs if name in sources[k]]
            ir.require(not imported or anchors, 'Name crosses paragraph boundaries')
            actor = state['cast'].setdefault(uid,dict(name=name, status='explicit' if imported else 'proposed', evidence=[]))
            ir.require(actor['name']==name, 'Conflicting actor ID')
            actor['evidence'].extend(k for k in anchors if k not in actor['evidence'])
        scene = dict(title=row['title'], actors=list(actors), requires=row.get('requires',{}),
                     writes=row.get('writes',{}), evidence=refs, status='explicit' if imported else 'proposed')
        if 'chapter' in row:
            scene['chapter'] = row['chapter']
        state['order'].append(sid)
        state['scenes'][sid] = scene
    if mapping.get('timeline') is not None:
        state['world']['world_time_order'] = mapping['timeline']
    ir.check(state)
    if imported:
        ir.require(''.join(state['prose'].values()) == raw, 'Lost source content')
        state['sourceStyle'] = validation.source_style(state)
    doc = dict(schema='NE-1',project=project,base=state,baseHash=ir.digest(state),history=[])
    report = story.simulate(ir.replay(doc))
    issues = story.audit(state) + validation.validate(state,report,{})['blockers']
    if not report['timeKnown']:
        issues.append('Unknown chronology. Resolve before impact analysis.')
    else:
        issues.extend(k+' unresolved prerequisites' for k,v in report['report'].items() if not v['applied'])
    return doc, issues


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=['scan','premise','import'])
    parser.add_argument('text',type=Path)
    parser.add_argument('--mapping',type=Path)
    parser.add_argument('--project')
    parser.add_argument('--out',type=Path)
    args = parser.parse_args()
    raw = args.text.read_bytes().decode('utf-8')
    if args.mode == 'scan':
        print(json.dumps(scan(raw),ensure_ascii=False))
        return
    if not (args.mapping and args.project and args.out):
        parser.error('Provide mapping, project and a fresh output path')
    doc,issues = prepare(raw,args.mode,json.loads(args.mapping.read_bytes()),args.project)
    with args.out.open('x',encoding='utf8') as out:
        json.dump(doc,out,ensure_ascii=False,allow_nan=False,indent=2)
    reopened = json.loads(args.out.read_bytes())
    ir.require(reopened == doc,'Saved content mismatch')
    print(json.dumps(dict(snapshot=session.inspect(reopened),issues=issues,coverage='partial')))


if __name__=='__main__':
    main()
