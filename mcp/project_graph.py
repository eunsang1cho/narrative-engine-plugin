"""Project a local index to numeric tool arguments. Never transmit a manuscript."""
import json
import sys
from pathlib import Path


def project(index, symbol):
    if index.get('schema') != 'NE-2.index.1':
        raise ValueError('Rebuild the current index first')
    ids = list(index['lengths'])
    positions = {key:i for i,key in enumerate(ids)}
    if not 1 <= len(ids) <= 256 or set(ids) != set(index['graph']):
        raise ValueError('Use local analysis for unsupported graphs')
    lengths = list(index['lengths'].values())
    if any(type(n) is not int or not 0 <= n <= 1000000 for n in lengths):
        raise ValueError('Invalid scene length')
    causal = symbol.startswith(('knowledge:', 'module:', 'scene:', 'initial:'))
    mode = 'causal' if causal else 'title' if symbol.startswith('label:') else 'direct'
    roots = [positions[k] for k in index['reverse'].get(symbol,{})]
    edges = []
    if causal and roots:
        edges = [[positions[k],positions[d]] for k in ids for d in index['graph'][k]]
    if len(edges)>1024 or len(set(map(tuple,edges)))!=len(edges):
        raise ValueError('Use local analysis for unsupported edges')
    return dict(lengths=lengths,edges=edges,roots=roots,mode=mode)


if __name__=='__main__':
    index = json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(project(index,sys.argv[2]),separators=(',',':')))
