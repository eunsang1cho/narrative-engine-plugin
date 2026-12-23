"""Module retirement on working copies. Planning consumes structured data only."""
import copy
import json
import hashlib

from dependencies import query
from ne2 import assemble
from pipeline import digest
from story import ensure, estimate


def propose(index, objects, module, option):
    binding = index['binding']
    encoded = json.dumps(objects,indent=2,ensure_ascii=False,sort_keys=True)+'\n'
    ensure(binding['objects']==hashlib.sha256(encoded.encode()).hexdigest(), 'stale objects')
    fan = objects['context']['fan']
    ensure(module != 'core' and module in fan['implants'], 'unknown module')
    scope = query(index,'module:'+module)
    ensure(scope['review'], 'unresolved module')
    targets = sorted(set(scope['review']) | set(option.get('additional',[])))
    ensure(set(targets)<=index['lengths'].keys(), 'unknown target')
    changed = copy.deepcopy(objects)
    profile = changed['context']['fan']
    profile['implants'].remove(module)
    profile['purchase'] = None
    ensure(option['intent'].strip() and option['tradeoff'].strip(), 'missing rationale')
    origin = option['origin']
    ensure(origin in ('archive','memory','observation'), 'unsupported substitute')
    if origin=='archive':
        ensure(option['via'] in profile['implants'],'missing substitute')
    affected = []
    for key,c in changed['knowledge'].items():
        if c.get('module') == module:
            ensure(c['scene'] in targets,'incomplete scope')
            affected.append(key)
            c.pop('module')
            if origin=='archive':
                c['module']=option['via']
            c.update(origin=origin, record='substitute_'+key)
            changed['evidence'][c['record']]=option['mechanism']
    ensure(affected,'no supported knowledge links')
    for scene in changed['story']['order']:
        assemble(changed,scene)
    cost = estimate(dict(world=['module:'+module],knowledge=affected,review=targets,
                         prose={k:index['lengths'][k] for k in targets}))
    return dict(index=digest(index),module=module,option=option,targets=targets,
                paths=scope['paths'],effort=cost,objects=changed)


def body_hash(order, prose):
    return hashlib.sha256('\n\n'.join(prose[k] for k in order).encode()).hexdigest()


def preview(index, objects, plan, prose, edits, limits):
    ensure(plan==propose(index,objects,plan['module'],plan['option']),'stale proposal')
    order = objects['story']['order']
    ensure(set(order)==set(prose) and body_hash(order,prose)==index['binding']['manuscript'],
           'stale manuscript')
    ensure(set(edits)==set(plan['targets']), 'outside approved scope or missing draft')
    merged = {**prose,**edits}
    ensure(len(limits['scenes'])==len(order),'wrong profile')
    for key,(lo,hi,_) in zip(order,limits['scenes']):
        ensure(lo<=len(merged[key])<=hi, 'length '+key+' '+str(len(merged[key])))
        if key in edits:
            ensure(edits[key]!=prose[key] and edits[key].strip(),'missing change')
    size = sum(map(len,merged.values()))+2*(len(order)-1)
    ensure(limits['total'][0]<=size<=limits['total'][1],'total length')
    return dict(plan=digest(plan),limits=digest(limits),edits=edits,after=body_hash(order,merged),length=size,
                preserved={k:digest(v) for k,v in prose.items() if k not in edits})


def apply(index, objects, plan, prose, candidate, limits, approved, approval):
    ensure(approval.strip() and digest(candidate)==approved,'exact approval required')
    ensure(candidate==preview(index,objects,plan,prose,candidate['edits'],limits),'modified candidate')
    merged = {**prose,**candidate['edits']}
    ensure(all(digest(merged[k])==v for k,v in candidate['preserved'].items()),'preservation')
    return dict(objects=plan['objects'],prose=merged,parent=index['binding'],approval=approval,
                candidateHash=approved,manuscript=candidate['after'],index=None,
                pending=['refresh semantic anchors','review changed premise and profile'])
