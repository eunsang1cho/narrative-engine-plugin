"""NE-2 indexed literal changes. The author approves a specific candidate digest."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

import dependencies
import ne2
from story import ensure


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def compile_project(project, objects, prose, symbols, revision=0, history=None, cache=None):
    """Input symbols hold explicit surface forms and optional semantic scene links."""
    ensure(project and set(ne2.TABLES) == set(objects), 'invalid object tables')
    symbols = copy.deepcopy(symbols)
    for actor, row in objects['characters'].items():
        if row.get('historical') is False:
            symbols.setdefault('actor:'+actor,dict(value=row['name']))
    lengths = {k:len(v) for k,v in prose.items()}
    anchors, links = {}, []
    for scene in objects['story']['order']:
        ne2.assemble(objects, scene)
    for key, spec in symbols.items():
        kind, name = key.split(':',1)
        ensure(kind in ('actor','prop') and name, 'unsupported editable type')
        value = spec['value']
        ensure(isinstance(value,str) and value.strip() and '\n' not in value, 'invalid literal')
        if kind == 'actor':
            ensure(objects['characters'][name]['name']==value, 'actor name mismatch')
        anchors[key] = {}
        for scene, text in prose.items():
            if cache and cache['binding']['hashes'][scene]==digest(text):
                if cache['values'][key]==value:
                    positions = cache['anchors'][key].get(scene,[])
                    if positions:
                        anchors[key][scene] = positions.copy()
                        links.extend((key,scene,'literal',ref['line'])
                                     for ref in cache['reverse'][key][scene] if ref['kind']=='literal')
                    continue
                ensure(value not in text, 'replacement collides with an unrelated scene')
                continue
            start = 0
            while True:
                offset = text.find(value,start)
                if offset < 0:
                    break
                start = offset+len(value)
                anchors[key].setdefault(scene,[]).append(offset)
                links.append((key,scene,'literal',text.count('\n',0,offset)+1))
        for ref in spec.get('references',[]):
            links.append((key,ref['scene'],ref['kind'],None))
    binding = dict(project=project,revision=revision,objects=digest(objects),
                   symbols=digest(symbols),hashes={k:digest(v) for k,v in prose.items()})
    index = dependencies.build(objects,links,binding,lengths)
    index['anchors'] = anchors
    index['values'] = {k:v['value'] for k,v in symbols.items()}
    return dict(schema='NE-2.trial.1',objects=objects,prose=prose,symbols=symbols,index=index,
                history=history or [])


def propose(index, symbol, value):
    ensure(symbol in index['values'], 'unknown editable symbol')
    old = index['values'][symbol]
    ensure(isinstance(value,str) and value.strip() and value!=old and '\n' not in value,
           'invalid replacement')
    ensure(value not in index['values'].values(),'ambiguous replacement')
    hits = index['anchors'][symbol]
    ensure(hits,'no bound occurrences')
    scope = dependencies.query(index,symbol)
    return dict(base=digest(index),symbol=symbol,before=old,after=value,
                review=scope['review'],effort=scope['effort'],targets=sorted(hits),
                count=sum(map(len,hits.values())))


def preview(doc, plan):
    idx = doc['index']
    ensure(plan==propose(idx,plan['symbol'],plan['after']),'stale or modified proposal')
    binding = idx['binding']
    ensure(digest(doc['objects'])==binding['objects'] and digest(doc['symbols'])==binding['symbols'],
           'modified objects')
    ensure({k:digest(v) for k,v in doc['prose'].items()}==binding['hashes'],'modified prose')
    symbol = plan['symbol']
    before, after = plan['before'],plan['after']
    edits = {}
    for key, offsets in idx['anchors'][symbol].items():
        text = doc['prose'][key]
        for pos in reversed(offsets):
            ensure(text[pos:pos+len(before)]==before,'stale anchor')
            text = text[:pos]+after+text[pos+len(before):]
        edits[key] = text
    return dict(plan=plan,edits=edits,preserved={k:v for k,v in binding['hashes'].items() if k not in edits})


def apply(doc, candidate, approved, approval):
    ensure(approval.strip() and digest(candidate)==approved,'approval missing or mismatched')
    plan = candidate['plan']
    ensure(preview(doc,plan)==candidate,'altered draft')
    symbol = plan['symbol']
    objects = copy.deepcopy(doc['objects'])
    symbols = copy.deepcopy(doc['symbols'])
    symbols[symbol]['value'] = plan['after']
    if symbol.startswith('actor:'):
        actor = objects['characters'][symbol.split(':',1)[1]]
        ensure(actor.get('historical') is False,'historical or unclassified identity locked')
        actor['name'] = plan['after']
    binding = doc['index']['binding']
    entry = dict(plan=plan,approved=approved,approval=approval,parent=digest(doc))
    result = compile_project(binding['project'],objects,dict(doc['prose'],**candidate['edits']),
                             symbols,binding['revision']+1,doc['history']+[entry],cache=doc['index'])
    ensure(sum(map(len,result['index']['anchors'][symbol].values()))==plan['count'],
           'new unbound matches')
    for key, expected in candidate['preserved'].items():
        ensure(digest(result['prose'][key])==expected,'unselected change')
    return result


def read(path):
    return json.loads(Path(path).read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['init','index','plan','preview','apply'])
    parser.add_argument('input')
    parser.add_argument('--symbol')
    parser.add_argument('--value')
    parser.add_argument('--proposal')
    parser.add_argument('--approved')
    parser.add_argument('--approval',default='')
    parser.add_argument('--out',required=True)
    a = parser.parse_args()
    data = read(a.input)
    if a.action=='init':
        result = compile_project(data['project'],data['objects'],data['prose'],data['symbols'])
    elif a.action=='index':
        result = data['index']
    elif a.action=='plan':
        result = propose(data,a.symbol,a.value)
    elif a.action=='preview':
        result = preview(data,read(a.proposal))
        print(digest(result))
    else:
        result = apply(data,read(a.proposal),a.approved,a.approval)
    with open(a.out,'x',encoding='utf8') as out:
        json.dump(result,out,ensure_ascii=False,indent=2)


if __name__=='__main__':
    main()
