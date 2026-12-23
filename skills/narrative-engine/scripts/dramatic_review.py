"""Validate evidence once and review a sparse map of editorial annotations."""
from pathlib import Path
import argparse
import json
from collections import defaultdict, deque
from hashlib import sha256

TABLES = ('motivation','emotion','tension','reader')


def digest(data):
    return sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def compile_index(state, prose, tables):
    if set(tables)!=set(TABLES) or set(prose)!=set(state['order']):
        raise ValueError('Incomplete input')
    order = state['order']
    world = state['world']['world_time_order']
    nodes = {}
    reverse = defaultdict(list)
    for kind in TABLES:
        for uid,row in tables[kind].items():
            scene = row['scene']
            actor = row.get('actor')
            if uid in nodes or not uid or scene not in order or scene not in world:
                raise ValueError('Bad ID or scene '+uid)
            if (kind!='reader' or actor is not None) and actor not in state['cast']:
                raise ValueError('Unknown actor '+uid)
            text = prose[scene]
            quote = row['quote']
            if not quote.strip() or text.count(quote)!=1:
                raise ValueError('Missing or ambiguous evidence '+uid)
            nodes[uid] = dict(kind=kind,scene=scene,actor=actor,offset=text.index(quote),
                              chapter=state['scenes'][scene]['chapter'],deps=row.get('deps',[]))
            reverse['scene:'+scene].append(uid)
    warnings = []
    for uid,node in nodes.items():
        row = tables[node['kind']][uid]
        for dep in node['deps']:
            if dep not in nodes:
                raise ValueError('Broken link '+dep)
            src = nodes[dep]
            clock = order if node['kind']=='reader' else world
            if (clock.index(src['scene']),src['offset']) >= (clock.index(node['scene']),node['offset']):
                raise ValueError('Out-of-order dependency '+dep)
            reverse['node:'+dep].append(uid)
        if node['kind']=='emotion' and not node['deps']:
            warnings.append([uid,'No cause linked to emotional change'])
        if node['kind']=='tension' and row.get('decision'):
            if row['offer'] not in node['deps']:
                raise ValueError('Missing offer dependency')
            if row.get('priorAct') and not any(nodes[d]['kind']=='tension' and
                    nodes[d]['actor']==node['actor'] and tables['tension'][d].get('action')==row['priorAct']
                    for d in node['deps']):
                warnings.append([uid,'Missing prior act for '+row['priorAct']])
            for value in row['stakes']:
                if not any(nodes[d]['kind']=='motivation' and nodes[d]['actor']==node['actor']
                           and tables['motivation'][d]['value']==value
                           and nodes[d]['chapter']<nodes[row['offer']]['chapter'] for d in node['deps']):
                    warnings.append([uid,'No linked pre-offer motive for '+value])
        if node['kind']=='reader' and row['type']=='question':
            if not any(r['type']=='answer' and uid in r.get('deps',[]) for r in tables['reader'].values()):
                warnings.append([uid,'Unanswered in annotated coverage'])
        if node['kind']=='tension' and row.get('deadline') and not row.get('intentionalOpen'):
            if not any(uid in r.get('deps',[]) and r.get('resolution') for r in tables['tension'].values()):
                warnings.append([uid,'No outcome linked to deadline'])
    return dict(schema='dramatic-review.1',source=digest([state,prose]),annotations=digest(tables),
                nodes=nodes,reverse=dict(reverse),warnings=warnings,coverage='partial')


def impact(index,key):
    if key not in index['reverse'] and not (key.startswith('node:') and key[5:] in index['nodes']):
        return dict(status='unresolved',chapters=None)
    queue = deque([key[5:]] if key.startswith('node:') else index['reverse'][key])
    seen = set()
    while queue:
        uid = queue.popleft()
        if uid in seen:
            continue
        seen.add(uid)
        queue.extend(index['reverse'].get('node:'+uid,[]))
    return dict(status='review',nodes=sorted(seen),
                chapters=sorted({index['nodes'][k]['chapter'] for k in seen}))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('index',type=Path)
    parser.add_argument('key')
    args=parser.parse_args()
    print(json.dumps(impact(json.loads(args.index.read_bytes()),args.key),indent=2))
