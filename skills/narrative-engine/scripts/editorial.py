"""Compile optional NE-1 editorial evidence and query it without manuscript access."""
import argparse
import copy
import json
from pathlib import Path

import ir
from dramatic_review import compile_index, impact
from time_review import build, inspect, stamp


def compile_review(doc, evidence):
    state = copy.deepcopy(ir.replay(doc))
    rev = len(doc['history'])
    binding = dict(project=doc['project'], revision=rev, before=ir.digest(state))
    if evidence['binding'] != binding:
        raise ValueError('Evidence belongs to another revision')
    if ir.pending(doc, rev):
        raise ValueError('Resolve pending scenes before indexing')
    order = state['order']
    if not order or set(order) != set(state['prose']):
        raise ValueError('A complete manuscript is required')
    timeline = state['world'].get('world_time_order', evidence.get('worldOrder'))
    if not isinstance(timeline, list) or sorted(timeline) != sorted(order):
        raise ValueError('Supply verified world order')
    state['world']['world_time_order'] = timeline
    grouped = []
    units = []
    scenes = state['scenes']
    by_scene = all('chapter' not in scenes[s] for s in order)
    for i, sid in enumerate(order, 1):
        scene = scenes[sid]
        if by_scene:
            scene['chapter'] = i
        n = scene.get('chapter')
        if type(n) is not int or n < 1 or n not in (len(grouped), len(grouped)+1):
            raise ValueError('Expected contiguous one-based chapters')
        if n > len(grouped):
            grouped.append([])
            units.append([])
        text = state['prose'][sid]
        if not isinstance(text, str) or not text.strip():
            raise ValueError('Missing prose in '+sid)
        grouped[-1].append(text)
        units[-1].append(sid)
        scene.setdefault('requires', {})
        scene.setdefault('writes', {})
    index = compile_index(state, state['prose'], evidence['tables'])
    times = build(index, scenes, ['\n\n'.join(group) for group in grouped])
    return dict(schema='editorial.1', binding=binding, unit='scene' if by_scene else 'chapter',
                units=units, dramatic=index, times=times)


def query(bundle, fingerprint, key, hour):
    if bundle['schema'] != 'editorial.1' or stamp(bundle) != fingerprint:
        raise ValueError('Wrong or changed review snapshot')
    index = bundle['dramatic']
    if hour is None:
        result = impact(index, key)
    else:
        times = bundle['times']
        result = inspect(index, times, key, hour, times['body'])
    numbers = result.pop('chapters')
    result.update(binding=bundle['binding'], coverage='partial', unit=bundle['unit'],
                  review=None if numbers is None else
                  [dict(number=n, scenes=bundle['units'][n-1]) for n in numbers])
    return result


def load(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest='mode', required=True)
    make = actions.add_parser('compile')
    for name in ('project', 'evidence', 'output'):
        make.add_argument(name, type=Path)
    find = actions.add_parser('inspect')
    find.add_argument('index', type=Path)
    find.add_argument('fingerprint')
    find.add_argument('key')
    find.add_argument('--hour', type=int, choices=range(24))
    args = parser.parse_args()
    if args.mode == 'compile':
        bundle = compile_review(load(args.project), load(args.evidence))
        with args.output.open('x', encoding='utf8') as f:
            json.dump(bundle, f, ensure_ascii=False, separators=(',', ':'))
        result = dict(binding=bundle['binding'], fingerprint=stamp(bundle),
                      warnings=bundle['dramatic']['warnings'], coverage='partial')
    else:
        result = query(load(args.index), args.fingerprint, args.key, args.hour)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
