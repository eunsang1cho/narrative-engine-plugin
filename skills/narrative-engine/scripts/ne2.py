"""Compile scene packets from pinned, independent plan objects."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from story import ensure, same

TABLES = 'characters context evidence knowledge relations rules story timeline world'.split()


def load(folder):
    manifest = json.loads((folder/'manifest.json').read_bytes())
    objects = {}
    for name in TABLES:
        rel = 'objects/'+name+'.json'
        raw = (folder/rel).read_bytes()
        ensure(hashlib.sha256(raw).hexdigest() == manifest['files'][rel], 'changed '+rel)
        objects[name] = json.loads(raw)
    return manifest, objects


def assemble(obj, target):
    story, timeline, rel = obj['story'], obj['timeline'], obj['relations']
    order, scenes = timeline['order'], story['scenes']
    cast, claims = obj['characters'], obj['knowledge']
    ensure(target in scenes, 'unknown target')
    for keys in (order, story['order'], timeline['settings'], rel['castByScene']):
        ensure(sorted(keys) == sorted(scenes), 'inconsistent scene IDs')
    parents = {k:[] for k in scenes}
    for edge in rel['edges'].values():
        if edge['kind'].upper() == 'REQUIRES' and edge['status'] in ('explicit','approved'):
            a, b = edge['from'],edge['to']
            ensure(a in scenes and b in scenes and order.index(a)<order.index(b),'invalid dependency')
            parents[b].append(a)
    ensure(all(c['scene'] in scenes for c in claims.values()), 'unknown acquisition scene')
    ensure(all(u['scene'] in scenes for u in rel['uses']), 'unknown use scene')
    state, known = {}, {}
    for key in order:
        row, binding = scenes[key],rel['castByScene'][key]
        actors = binding['actors']
        ensure(set(actors) <= cast.keys(), 'unknown actor')
        ensure(row['status'] in ('approved','explicit'), 'unconfirmed scene '+key)
        for field, value in row['requires'].items():
            ensure(field in state and same(state[field],value), 'unmet condition '+key+' '+field)
        acquired = {}
        for cid, c in claims.items():
            if c['scene'] != key or c['status'] not in ('approved','explicit'):
                continue
            ensure(c['actor'] in actors and c['record'] in obj['evidence'], 'missing knowledge source')
            ensure(c['stateKey'] in row['writes'] and same(row['writes'][c['stateKey']],c['belief_state']),
                   'acquisition mismatch')
            if 'module' in c:
                ensure(c['module'] in obj['context']['fan'].get('implants',[]), 'missing implant')
            if 'tests' in c:
                ensure(c['tests'] in known,'premature proof')
            acquired[cid] = c
        uses = [u for u in rel['uses'] if u['scene']==key]
        for use in uses:
            for field in ('claim','proof'):
                if field in use:
                    cid = use[field]
                    ensure(cid in known and known[cid]['actor']==use['actor'] in actors,'unavailable knowledge')
            if 'proof' in use:
                proof = known[use['proof']]
                ensure(proof.get('tests') == use['claim'] and proof['belief_state']=='verified','invalid proof')
        if key == target:
            hero = obj['context']['research']['hero']
            return copy.deepcopy(dict(scene=key,title=row['title'],setting=timeline['settings'][key],
                        actors={a:cast[a] for a in actors},encounters=binding.get('encounters',{}),
                        prerequisites=parents[key],requires=row['requires'],writes=row['writes'],
                        knownBefore={i:c for i,c in known.items() if c['actor'] in actors},
                        learnedHere=acquired,uses=uses,
                        rules=obj['rules'] if hero in actors else {},
                        implants=obj['context']['fan'].get('implants',[]) if hero in actors else [],
                        equipment=[e for e in obj['world']['equipment'] if e["scene"]==key]))
        known.update(acquired)
        state.update(row['writes'])


def compile_run(folder, selection):
    manifest, objects = load(folder)
    ensure(len(set(selection)) == len(selection), 'duplicate scene')
    return dict(project=manifest['project'],run=manifest['run'],revision=0,
                scenes=[assemble(objects,k) for k in selection])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('scenes',nargs='+')
    args = parser.parse_args()
    print(json.dumps(compile_run(args.folder,args.scenes),ensure_ascii=False,indent=2))
