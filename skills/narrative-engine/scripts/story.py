"""Deterministic story replay and proposal review for Narrative Engine."""
from collections import defaultdict, deque
import copy
import hashlib
import math
import json


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def unique(rows):
    result = {}
    for row in rows:
        key = row['id']
        ensure(key and key not in result, 'Missing or duplicate ID: ' + str(key))
        result[key] = row
    return result


def convert(source):
    """Keep the native fixture intact, including unknown fields, for migration."""
    paragraphs = source['paragraphs']
    if isinstance(paragraphs, list):
        paragraphs = {i: p['text'] for i, p in unique(paragraphs).items()}
    blocks = unique(source['blocks'])
    state = {k: {} for k in ('cast','scenes','edges','knowledge','metrics','locks','prose')}
    state.update(world={'initial': source['initial']}, sources=paragraphs,
                 directives=unique(source.get('directives', [])), imported=copy.deepcopy(source),
                 order=sorted(blocks, key=lambda i: blocks[i]['order']))
    for key, metric in source.get('metrics', {}).items():
        state['metrics'][key] = dict(metric)
        state['metrics'][key].setdefault('method', metric.get('operation'))
        state['metrics'][key].setdefault('status','approved')
        state['metrics'][key].setdefault('evidence',[])
        state['metrics'][key].setdefault('value',None)
        state['metrics'][key].setdefault('inputs', [
            term.get('scene') or term.get('metric') for term in metric.get('terms',[])])
    for actor in source.get('cast', []):
        key = actor if isinstance(actor, str) else actor['id']
        ensure(key not in state['cast'], 'duplicate actor')
        state['cast'][key] = dict(name=key if isinstance(actor, str) else actor['name'],
                                  status='proposed', evidence=[])
    for key, block in blocks.items():
        anchor = block.get('source')
        ensure(anchor in paragraphs if anchor is not None else block.get('origin'), key+' missing source or origin')
        scene = dict(block, title=block.get('title', key), actors=block.get('actors', []),
                     status='explicit' if anchor else 'proposed', evidence=[anchor] if anchor else [])
        state['scenes'][key] = scene
        if anchor:
            state['prose'][key] = paragraphs[anchor]
    for n, edge in enumerate(source['edges']):
        key = edge.get('id', 'E'+str(n+1))
        ensure(key not in state['edges'], 'duplicate edge')
        status = edge['status']
        if status == 'confirmed':
            status = 'approved'
        state['edges'][key] = {**edge, 'from':edge['source'], 'to':edge['target'],
                               'status':status,
                               'evidence':edge.get('evidence', [])}
    return state


def facts(values):
    ensure(isinstance(values, dict), 'Expected a state object')
    for key, value in values.items():
        ensure(key.strip() and type(value) in (bool, str, float, int), 'Bad state key or value: '+key)
    return values


def same(left, right):
    if isinstance(left, (dict,list)) or isinstance(right, (dict,list)):
        return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)
    return left == right and isinstance(left, bool) == isinstance(right, bool)


def effective(state, scene_id):
    scene = state['scenes'][scene_id]
    scopes = ['work', *scene.get('scopes', []), 'scene:'+scene_id]
    rules = state['directives']
    hard, soft = {}, {}
    issues = []
    for scope in scopes:
        local = set()
        for key, rule in rules.items():
            if rule.get('status') not in ('accepted','approved') or rule.get('scope') != scope:
                continue
            if rule.get('kind') == 'exception':
                continue
            name = rule['key']
            if rule['mode'] == 'hard':
                exempt = any(ex.get('kind') == 'exception' and ex.get('ruleId') == key
                             and ex.get('status') in ('approved','accepted') and ex.get('reason')
                             and ex.get('scope') in scopes[scopes.index(scope):] for ex in rules.values())
                if not exempt:
                    hard[key] = rule
                continue
            ensure(rule['mode']=='soft' and 0 <= rule['weight'] <= 100, 'Bad preference '+key)
            if name in local:
                issues.append('Conflicting preferences '+scope+' '+name)
            local.add(name)
            if rule['weight']:
                soft[name] = key
            else:
                soft.pop(name, None)
    for key, rule in hard.items():
        banned = rule['kind']=='prohibition'
        if banned:
            soft.pop(rule['key'], None)
        for other_id, other in hard.items():
            if key >= other_id or rule['key'] != other['key']:
                continue
            other_ban = other['kind']=='prohibition'
            equal = same(rule['value'], other['value'])
            if (banned != other_ban and equal) or (not banned and not other_ban and not equal):
                issues.append('Mandatory conflict '+key+' '+other_id)
    return {key:rules[key] for key in sorted(set(hard) | set(soft.values()))}, issues


def chronology(state):
    scenes = state['scenes']
    order = state['order']
    timeline = state['world'].get('world_time_order')
    if timeline is not None:
        ensure(sorted(timeline)==sorted(scenes), 'Incomplete or duplicate world_time_order')
        return timeline, True
    if all(type(s.get('time')) in (int,float) for s in scenes.values()):
        return sorted(order, key=lambda i:scenes[i]['time']), True
    return order, False


def simulate(state):
    timeline, known = chronology(state)
    values = dict(facts(state['world'].get('initial', {})))
    writer = {k:'initial' for k in values}
    report = {}
    incoming = defaultdict(list)
    for edge in state['edges'].values():
        if edge['status'] not in ('rejected','proposed','unknown'):
            incoming[edge['to']].append(edge)
    for key in timeline:
        scene = state['scenes'][key]
        rules, errors = effective(state, key)
        failures = []
        inputs = {}
        for name, expected in facts(scene.get('requires', {})).items():
            inputs[name] = [values.get(name), writer.get(name)]
            if name not in values or not same(values[name], expected):
                failures.append(dict(key=name, expected=expected, actual=values.get(name),
                    lastWriter=writer.get(name), status='conflict' if name in values else 'unknown'))
        for edge in incoming[key]:
            if edge['status']=='inferred' or edge['kind'].upper() != 'REQUIRES' or edge['from'] not in state['scenes']:
                continue
            parent = report.get(edge['from'])
            if not parent or not parent['applied']:
                failures.append(dict(key=edge['from'], status='unknown'))
        output = facts(scene.get('writes', {}))
        applied = not failures and not errors and known
        if applied:
            values.update(output)
            writer.update(dict.fromkeys(output, key))
        report[key] = dict(applied=applied, failures=failures, inputs=inputs,
                           writes=output if applied else {}, rules=rules, errors=errors,
                           evidence=scene['evidence'])
    return dict(timeline=timeline, timeKnown=known, state=values, report=report)


def changed(a, b):
    return {k for k in a.keys() | b.keys() if k not in a or k not in b or not same(a[k], b[k])}


def audit(state):
    scenes = state['scenes']
    issues = []
    for key, scene in scenes.items():
        for field in ('prerequisites','consequences'):
            for ref in scene.get(field, []):
                if isinstance(ref,str) and ref not in scenes:
                    issues.append(key+' dangling '+field+' '+ref)
        overlap = set(scene.get('claims',{})) & set(scene.get('writes',{}))
        for name in overlap:
            if not same(scene['claims'][name], scene['writes'][name]):
                issues.append(key+' conflicting claim '+name)
        if 'writes' not in scene or 'requires' not in scene:
            issues.append(key+' needs state annotations')
    valid = set().union(*(state[t] for t in ('scenes','cast','sources','metrics','edges','knowledge','world')))
    for key, row in state['metrics'].items():
        for ref in row['inputs']:
            if not isinstance(ref,str) or ref not in valid:
                issues.append(key+' unknown metric input '+str(ref))
    for key, rule in state['directives'].items():
        value = rule.get('value')
        if isinstance(value,dict) and 'scenes' in value and 'cast' in value:
            issues.append(key+' embedded adaptation needs migration to active tables')
    return issues


def review_prose(state, key, observations, rules):
    text = state['prose'][key]
    errors = []
    data = observations.get(key, {})
    if data.get('sha256') != hashlib.sha256(text.encode()).hexdigest():
        return [key+' missing or stale extraction']
    scene = state['scenes'][key]
    planned = {**scene.get('writes',{}), **scene.get('claims',{})}
    actual = data.get('facts', {})
    for name in sorted(changed(planned, actual)):
        errors.append(key+' fact mismatch '+name)
    for name in actual:
        quote = data.get('quotes',{}).get(name)
        if not quote or quote not in text:
            errors.append(key+' unsupported extraction '+name)
    if not planned:
        errors.append(key+' missing expected facts')
    if sorted(data.get('actors',[])) != sorted(scene['actors']):
        errors.append(key+' actor mismatch')
    for identifier, rule in rules.items():
        if rule['mode'] == 'hard' and data.get('rules',{}).get(identifier) is not True:
            errors.append(key+' unchecked or violated rule '+identifier)
        if rule['kind']=='prohibition' and rule['key']=='term' and rule['value'] in text:
            errors.append(key+' prohibited term '+identifier)
    for field in ('time','perspective','disclosure','continuity'):
        if data.get('checks',{}).get(field) is not True:
            errors.append(key+' review '+field)
    return errors


def estimate(plan):
    weights = dict(directive=1,world=2,event=3,knowledge=2,review=1,conflict=4)
    counts = {k:len(set(plan.get(k, []))) for k in weights}
    lengths = plan.get('prose', {})
    ensure(all(type(v) is int and v >= 0 for v in lengths.values()), 'Invalid affected length')
    count = sum(lengths.values())
    counts['prose'] = math.ceil(count / 500)
    units = sum(counts[k] * w for k,w in weights.items()) + counts['prose'] * 4
    return dict(version='effort-v1',counts=counts,chars=count,units=units,
                score=min(100,math.floor(10 * math.log2(1 + units) + 0.5)))


def analyze(old, new, observations):
    before, after = simulate(old), simulate(new)
    scenes = new['scenes']
    edits = {k:changed(old[k],new[k]) for k in
             ('cast','world','scenes','edges','knowledge','metrics','directives','prose')}
    direct = edits['scenes'].copy()
    reasons = defaultdict(list)
    errors = audit(new) + check_knowledge(new,after)
    if not after['timeKnown']:
        errors.append('Resolve world chronology before approval')
    if (edits['prose'] & new['prose'].keys()) and any(v for k,v in edits.items() if k != 'prose'):
        errors.append('Approve the structural plan before drafting prose')
    for key in sorted(edits['metrics']):
        for state in (old,new):
            if key in state['metrics']:
                for scene_id in set(state['metrics'][key]['inputs']) & scenes.keys():
                    reasons[scene_id].append('metric changed '+key)
    for key in sorted(new['directives']):
        directive = new['directives'][key]
        if directive.get('status') not in ('approved','accepted') or directive.get('scope') != 'work':
            continue
        for target in directive.get('targets',[]):
            domain, _, field = target.partition('.')
            if domain.lower() == 'world' and field and not same(new['world'].get(field),directive['value']):
                errors.append(key+' unresolved world target '+field)
    for key in edits['knowledge']:
        for state in (old,new):
            if key in state['knowledge']:
                direct.add(state['knowledge'][key]['scene'])
    for key in edits['edges']:
        for state in (old,new):
            if key in state['edges']:
                edge = state['edges'][key]
                if edge['kind'].upper() in ('NEXT', 'SHARED'):
                    continue
                direct.update({edge['from'],edge['to']} & scenes.keys())
    for key, row in after['report'].items():
        scene = scenes[key]
        previous = before['report'].get(key, {})
        if row != previous or edits['cast'].intersection(scene['actors']):
            reasons[key].append('inputs, result, cast or effective directives changed')
        if edits['world'] - {'initial','world_time_order'}:
            reasons[key].append('world edit requires context review')
        if row['failures'] or row['errors']:
            errors.append(key+' unresolved conditions or directives')
    if old['order'] != new['order'] or before['timeline'] != after['timeline']:
        for key in scenes:
            reasons[key].append('check time and disclosure')
    graph = defaultdict(list)
    for run in (before,after):
        for target,row in run['report'].items():
            for name,(_,writer) in row['inputs'].items():
                if writer in run['report']:
                    graph[writer].append((target,'state:'+name))
    for state in (old,new):
        for identifier, edge in state['edges'].items():
            if edge['status'] in ('rejected','unknown','proposed'):
                continue
            if edge['kind'].upper() in ('NEXT', 'SHARED'):
                continue
            start, end = edge['from'],edge['to']
            graph[start].append((end,identifier))
            if edge['kind'].upper() in ('FORESHADOWS','RESOLVES','IRONIC_PAYOFF'):
                graph[end].append((start,identifier))
    for scene_id in sorted(scenes.keys() & old['scenes'].keys()):
        if before['report'][scene_id]['writes'] != after['report'][scene_id]['writes']:
            reasons[scene_id].append('state changed')
    queue = deque(sorted(direct))
    paths = {key:[key] for key in queue}
    while queue:
        key = queue.popleft()
        for target, edge in sorted(graph[key]):
            if target in paths or target not in scenes:
                continue
            paths[target] = paths[key]+[edge,target]
            reasons[target].append('linked review')
            if before['report'].get(target,{}).get('writes') != after['report'][target]['writes']:
                queue.append(target)
    for key in reasons:
        paths.setdefault(key,[key])
    for key in edits['prose']:
        paths.setdefault(key,[key])
    review = (set(paths) | edits['prose']) & scenes.keys()
    affected_inputs = direct | edits['metrics'] | edits['world'] | edits['knowledge'] | edits['cast'] | edits['edges']
    affected_inputs.update(key for key, row in after['report'].items()
                           if row['writes'] != before['report'].get(key,{}).get('writes'))
    for key, metric in new['metrics'].items():
        if key not in edits['metrics'] and set(metric['inputs']).intersection(affected_inputs):
            reasons[key].append('recheck metric inputs')
            if metric.get('status') != 'unknown' and 'operation' not in metric:
                errors.append(key+' refresh or verify affected metric')
    for key in sorted(edits['prose'] & new['prose'].keys()):
        errors.extend(review_prose(new,key,observations,after['report'][key]['rules']))
    lengths = {}
    for key in edits['prose']:
        lengths[key] = max(len(s['prose'].get(key,'').replace('\r\n','\n').replace('\r','\n'))
                           for s in (old,new))
    triples = {(r['actor'], r['proposition'], r['scene']) for s in (old,new)
               for k,r in s['knowledge'].items() if k in edits['knowledge']}
    recalculated = direct | {k for k,r in after['report'].items()
                             if r != before['report'].get(k)}
    world_keys = edits['world'] - {'initial','world_time_order'}
    world_keys.update(changed(old['world'].get('initial',{}),new['world'].get('initial',{})))
    effort = estimate(dict(directive=edits['directives'],world=world_keys,
                           event=recalculated,knowledge=triples,prose=lengths,review=review,
                           conflict=[(k,e) for k,r in after['report'].items() for e in r['errors']]))
    if errors:
        effort['score'] = None
    return dict(replay=after, changes={k:sorted(v) for k,v in edits.items() if v},
                paths=paths, reasons=dict(reasons), review=sorted(review),
                preserve=sorted(scenes.keys()-review), blockers=sorted(set(errors)),
                effort=effort)


def check_knowledge(state, simulation):
    issues = []
    for key, claim in state['knowledge'].items():
        if claim['status'] in ('proposed','rejected','unknown'):
            continue
        event = claim['scene']
        effect = claim.get('stateKey')
        if not effect:
            issues.append(key+' needs a knowledge stateKey')
            continue
        result = simulation['report'][event]
        if effect not in result['writes'] or not same(result['writes'][effect],claim['belief_state']):
            issues.append(key+' acquisition disagrees with '+event)
    return issues
