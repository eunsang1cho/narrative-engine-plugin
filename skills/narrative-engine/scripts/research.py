"""SF01 and SF02 structural preflight. Source interpretation remains a reviewer task."""
import story
import continuity


def inspect(state, profile="SF01"):
    problems = []

    def check(condition, message):
        if not condition:
            problems.append(message)

    def text(value):
        return isinstance(value, str) and bool(value.strip())

    def source(key):
        return text(state['sources'].get(key))

    data = state['world'].get('research')
    if not data:
        return ['missing world.research']
    try:
        hero, rival = data['hero'], data['rival']
        check(hero != rival and {hero, rival} <= state['cast'].keys(), 'invalid roles')
        for field in ('loss', 'archiveLimits', 'relationship', 'rivalGoal'):
            check(text(data[field]), 'missing '+field)
        past, now = data['before'], data['after']
        for life in (past, now):
            check(life['actor'] == hero and text(life['job']), 'identity or job')
            check(type(life['age']) is int and 0 <= life['age'] <= 125
                  and type(life['year']) is int, 'invalid age or year')
        years = past['year'] - now['year']
        if profile == 'SF01':
            check(years > 0 and abs(years - past['age'] + now['age']) <= 1, 'birth year mismatch')
        sim = story.simulate(state)
        order = sim['timeline']
        check(sim['timeKnown'] and len(order) == 5, 'need five chronological scenes')
        check(all(row['applied'] for row in sim['report'].values()), 'scene replay failed')
        problems.extend(story.check_knowledge(state, sim))
        dates = [state['scenes'][k]['year'] for k in order]
        check(all(type(y) is int for y in dates) and dates == sorted(dates)
              and dates[0] == now['year'], 'scene years')
        if profile == 'SF02':
            check(data['forks'] == [], 'historical lock')
            problems.extend(continuity.inspect(state, order, data))
        else:
            check(len(data['forks']) == 1, 'expected one divergence')
        for fork in data['forks']:
            check(fork['scene'] == state['order'][-1] == order[-1]
                  and fork['actor'] == hero and source(fork['record'])
                  and all(text(fork[k]) for k in ('action', 'cost', 'outcome')),
                  'unsupported divergence')
        steps = data['experiment']
        chain = [steps[k] for k in ('hypothesis','failure','correction','verification')]
        check(chain == state['order'][1:] and chain == order[1:], 'experiment sequence')
        check(rival in state['scenes'][chain[1]]['actors'] and text(steps['objection']),
              'missing rival objection')
        check(all(text(steps[k]) for k in ('control','cause','result')), 'missing experimental detail')
        for a, b in zip(chain, chain[1:]):
            check(any(e['from'] == a and e['to'] == b and e['kind'].upper() == 'REQUIRES'
                      and e['status'] in ('approved','explicit') for e in state['edges'].values()),
                  'missing dependency '+a+' -> '+b)
        check(bool(data['equipment']), 'missing equipment')
        for item in data['equipment']:
            check(text(item['name']) and source(item['record']) and type(item['available']) is int
                  and item['scene'] in chain and item['available'] <= state['scenes'][item['scene']]['year'],
                  'equipment date or record')
        archive = False
        for key, claim in state['knowledge'].items():
            if claim['status'] == 'rejected':
                continue
            origin = claim['origin']
            check(origin in ('archive','memory','observation','record','experiment','dialogue')
                  and source(claim['record']), key+' provenance')
            if origin == 'archive':
                archive = True
                check(claim['actor'] == hero and claim['belief_state'] == 'tentative',
                      key+' archive access or certainty')
            check(claim['actor'] in state['scenes'][claim['scene']]['actors'], key+' acquisition')
        check(archive, 'missing Archive claim')
        verified = False
        for use in data['uses']:
            claim = state['knowledge'][use['claim']]
            actor, scene = use['actor'], use['scene']
            check(actor == claim['actor'] and actor in state['scenes'][scene]['actors']
                  and order.index(claim['scene']) < order.index(scene)
                  and claim['status'] in ('explicit','approved'), use['claim']+' unavailable')
            if claim['origin'] == 'archive':
                proof = state['knowledge'][use['proof']]
                ok = (proof['actor'] == hero and proof['origin'] in ('experiment','record')
                      and proof['status'] in ('approved','explicit') and proof['belief_state'] == 'verified'
                      and proof['tests'] == use['claim']
                      and order.index(claim['scene']) < order.index(proof['scene']) < order.index(scene))
                check(ok, use['claim']+' unverified use')
                verified |= ok
        check(verified, 'missing independently checked Archive use')
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
        problems.append('invalid research data: '+str(exc))
    return problems
