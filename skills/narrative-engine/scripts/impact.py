"""NE-2 revision-zero plan and explicitly supplied manuscript impact preview."""
import argparse
import copy
import json
from pathlib import Path

from ne2 import load, assemble, ensure


def preview(objects, prose, request):
    ensure(set(request) <= {'set','year','text','mentions'}, 'unknown operation')
    updated = copy.deepcopy(objects)
    order = objects['story']['order']
    ensure(set(prose) == set(order), 'prose scope')
    reasons = {k:[] for k in order}
    blockers, edits = [], {}
    for pointer, value in request.get('set',{}).items():
        keys = pointer.split('/')
        ensure(keys[0]=='' and len(keys)>=3, 'expected object pointer')
        parent = updated
        for key in keys[1:-1]:
            parent = parent[key]
        ensure(keys[-1] in parent, 'unknown field')
        parent[keys[-1]] = copy.deepcopy(value)
    if 'year' in request:
        year = request['year']
        ensure(type(year) is int and 1 <= year <= 9999, 'invalid year')
        for setting in updated['timeline']['settings'].values():
            setting['year'] = year
            if 'date' in setting:
                setting['date'] = f'{year:04d}'+setting['date'][4:]
        if updated['context']['research']['after']['year'] != year:
            blockers.append('Arrival year conflicts with the recorded jump')
    if 'text' in request:
        old,new = request['text']
        ensure(old and old != new and any(old in t for t in prose.values()), 'invalid replacement')
    for key in order:
        before = assemble(objects,key)
        try:
            after = assemble(updated,key)
            reasons[key].extend(field for field in before if before[field] != after[field])
        except (ValueError,KeyError,TypeError) as error:
            reasons[key].append('invalid replay')
            blockers.append(key+' '+str(error))
        if 'text' in request and old in prose[key]:
            reasons[key].append('literal')
            edits[key] = prose[key].replace(old,new)
        for token in request.get('mentions',[]):
            if token and token in prose[key]:
                reasons[key].append('mention '+token)
        if objects['timeline']['settings'][key] != updated['timeline']['settings'][key]:
            from datetime import date
            setting = updated['timeline']['settings'][key]
            if 'date' in setting:
                when = setting['date']
                if date.fromisoformat(when).year != setting['year']:
                    blockers.append(key+' inconsistent date')
                history = updated['world']['history']
                for actor in before['actors']:
                    person = history.get('people',{}).get(actor)
                    if not person:
                        continue
                    if not person['born'] <= when <= person['died']:
                        blockers.append(key+' outside lifetime '+actor)
                    if not any(p['start']<=when<=p['end'] and p['available'] and
                               p['place']==setting['place'] for p in person['places']):
                        blockers.append(key+' location unsupported '+actor)
                for line in history.get('statements',[]):
                    if line['scene'] != key:
                        continue
                    if line['access']>when:
                        blockers.append(key+' future access')
                    if not any(p['work']==line['work'] and p['start']<=when<=p['end']
                               and p['stance']==line['stance']
                               for p in history['people'][line['actor']]['positions']):
                        blockers.append(key+' stance unsupported')
            for item in updated['world']['equipment']:
                if item['scene']==key and item['available']>setting['year']:
                    blockers.append(key+' equipment unavailable')
    for path,value in request.get('set',{}).items():
        if path.startswith('/characters/') and path.endswith('/name'):
            actor = path.split('/')[2]
            if value != objects['characters'][actor]['name'] and not (request.get('mentions') or request.get('text')):
                blockers.append('Supply manuscript aliases for '+actor)
        elif not path.startswith(('/story/scenes/','/timeline/settings/','/context/fan/implants','/rules/')):
            blockers.append('Manual review of unmodeled field '+path)
    return dict(review=[k for k in order if reasons[k]],unchanged=[k for k in order if not reasons[k]],
                reasons={k:v for k,v in reasons.items() if v},blockers=blockers,
                edits={} if blockers else edits)


if __name__ == '__main__':
    import ir
    parser = argparse.ArgumentParser()
    parser.add_argument('run',type=Path)
    parser.add_argument('request',type=Path)
    args = parser.parse_args()
    manifest, obj = load(args.run)
    project = json.loads((args.run/'r2-revised/project.json').read_bytes())
    ensure(project['project']==manifest['project'],'wrong project')
    print(json.dumps(preview(obj,ir.replay(project)['prose'],json.loads(args.request.read_bytes())),
                     ensure_ascii=False,indent=2))
