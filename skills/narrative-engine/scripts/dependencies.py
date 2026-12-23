"""Build once from structured objects and annotations. Query only the index."""
import argparse
import json
from collections import deque
from pathlib import Path
from story import ensure, estimate


def build(obj, annotations, binding, lengths):
    order = obj['story']['order']
    ensure(set(order) == set(lengths) and len(order) == len(lengths), 'scene mismatch')
    reverse = {}
    graph = {k:[] for k in order}

    def link(symbol, scene, kind, line=None):
        ensure(scene in graph, 'unknown scene')
        if symbol.startswith('actor:'):
            ensure(symbol[6:] in obj['characters'], 'unknown actor')
        reverse.setdefault(symbol,{}).setdefault(scene,[]).append(dict(kind=kind,line=line))

    writers = {k:None for k in obj.get('initial',{})}
    for k in obj['timeline']['order']:
        row = obj['story']['scenes'][k]
        link('scene:'+k,k,'outcome')
        link('label:'+k,k,'title')
        link('world:year',k,'calendar')
        for actor in obj['relations']['castByScene'][k]['actors']:
            link('actor:'+actor,k,'present')
        for field in row['requires']:
            ensure(field in writers,'missing writer '+field)
            if writers[field] is None:
                link('initial:'+field,k,'requires')
            else:
                graph[writers[field]].append(k)
        for field in row['writes']:
            writers[field] = k
    for edge in obj['relations']['edges'].values():
        if edge['kind'].upper()=='REQUIRES' and edge['status'] in ('approved','explicit'):
            ensure(edge['to'] in graph and edge['from'] in graph,'invalid edge')
            graph[edge['from']].append(edge['to'])
    for cid,c in obj['knowledge'].items():
        if c['status']=='rejected':
            continue
        link('knowledge:'+cid,c['scene'],'acquire')
        if 'module' in c:
            link('module:'+c['module'],c['scene'],'capability')
        if 'tests' in c:
            link('knowledge:'+c['tests'],c['scene'],'test')
    for use in obj['relations']['uses']:
        for field in ('claim','proof'):
            if field in use:
                ensure(use[field] in obj['knowledge'],'unknown knowledge')
                link('knowledge:'+use[field],use['scene'],field)
    for symbol,scene,kind,line in annotations:
        link(symbol,scene,kind,line)
    return dict(schema='NE-2.index.1',binding=binding,coverage='partial',lengths=lengths,
                reverse=reverse,graph={k:sorted(set(v)) for k,v in graph.items()})


def query(index, symbol):
    ensure(index['schema']=='NE-2.index.1','unsupported index')
    refs = index['reverse'].get(symbol)
    if not refs:
        return dict(status='unresolved',review=None,effort=None)
    paths = {k:[k] for k in refs}
    queue = deque(refs if symbol.startswith(('knowledge:','module:','scene:','initial:')) else [])
    visits = 0
    while queue:
        src = queue.popleft()
        for dest in index['graph'][src]:
            visits += 1
            if dest not in paths:
                paths[dest] = paths[src]+[dest]
                queue.append(dest)
    review = sorted(paths)
    cost = estimate(dict(review=review,prose={} if symbol.startswith('label:') else {k:index['lengths'][k] for k in review}))
    return dict(status='review-only',review=review,direct=refs,downstream=sorted(paths.keys()-refs.keys()),
                paths=paths,edgeVisits=visits,effort=cost)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('index',type=Path)
    parser.add_argument('symbol')
    args = parser.parse_args()
    data = json.loads(args.index.read_bytes())
    print(json.dumps(dict(binding=data['binding'],coverage=data['coverage'],
                          result=query(data,args.symbol)),indent=2))
