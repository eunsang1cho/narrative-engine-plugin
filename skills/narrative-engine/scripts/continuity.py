"""Evidence checks for declared events. Never infer a meeting from a gap."""
from datetime import date


def day(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError('use YYYY-MM-DD')
    return parsed


def inspect(state, order, data):
    errors = []

    def check(ok, why):
        if not ok:
            errors.append(why)

    def cite(row):
        source = state['sources'].get(row['record'])
        check(isinstance(source, str) and source.strip(), 'missing source '+row['record'])

    def covers(row, when):
        start, end = day(row['start']), day(row['end'])
        check(start <= end, 'reversed interval')
        return start <= when <= end

    hero = data['hero']
    fan = data['fan']
    check(data['before']['year'] == 2030 and data['after']['year'] == 1905, 'jump years')
    check(fan['youngAdult'] is True, 'young adult profile')
    check(fan['training'] == 'enthusiast' and fan['formalScience'] is False, 'fan background')
    check(fan['transition'].strip() and fan['transitionStatus'] == 'confirmed', 'unresolved transition')
    check(set(fan['implants']) == {'core','physics'} and fan['purchase'] == 'savings'
          and fan['private'] is True and fan['externalPower'] is False, 'implant constraints')
    days = {k:day(state['scenes'][k]['date']) for k in order}
    check(list(days.values()) == sorted(days.values()) and
          all(days[k].year == state['scenes'][k]['year'] for k in order), 'scene date mismatch')
    for k, claim in state['knowledge'].items():
        if claim['status'] == 'rejected' or claim['actor'] != hero:
            continue
        if claim['origin'] == 'archive':
            check(claim['module'] in fan['implants'], k+' unavailable module')
        if claim.get('depth') == 'derivation' and claim['origin'] != 'archive':
            learned = claim.get('learnedAt')
            check(learned in days and order.index(learned) < order.index(claim['scene']),
                  k+' unsupported personal derivation')
    check(any(state['knowledge'][u['claim']].get('module') == 'physics'
              and state['knowledge'][u['claim']]['origin'] == 'archive'
              and state['knowledge'][u['claim']]['scene'] in order[:2]
              for u in data['uses']), 'missing early Physics contribution')
    history = data['history']
    people = history['people']
    check(all(actor in people or row.get('historical') is False
              for actor, row in state['cast'].items() if actor != hero), 'unclassified cast')
    check(data['rival'] in people and hero not in people, 'historical cast')
    check(fan['favorite'] in people, 'favorite missing from register')
    for actor, person in people.items():
        cite(person)
        born, died = day(person['born']), day(person['died'])
        check(actor in state['cast'] and born <= died, actor+' life dates')
        for k in order:
            scene = state['scenes'][k]
            if actor not in scene['actors']:
                continue
            check(born <= days[k] <= died, actor+' outside lifetime '+k)
            matches = [p for p in person['places'] if covers(p, days[k])]
            check(bool(matches), actor+' location unknown '+k)
            for p in matches:
                cite(p)
                check(p['place'] == scene['place'] and p['available'] is True,
                      actor+' location or availability conflict '+k)
            check(scene['encounters'][actor] in ('fictional-gap','documented'), 'meeting status')
            if scene['encounters'][actor] == 'documented':
                cite(scene['meetingRecords'][actor])
    for work in history['works'].values():
        cite(work)
        stages = [day(work[k]) for k in ('submitted','published') if work.get(k)]
        check(stages and stages == sorted(stages), 'publication chronology')
    check(bool(history['statements']), 'no historical statements to review')
    for row in history['statements']:
        k, actor, topic = row['scene'], row['actor'], row['work']
        when = days[k]
        check(actor in state['scenes'][k]['actors'], 'absent speaker')
        work = history['works'][topic]
        cite(row)
        access = day(row['access'])
        check(access <= when, 'knowledge acquired later')
        if row['route'] == 'public':
            check(work.get('published') and day(work['published']) <= access, 'unpublished work')
        else:
            check(row['route'] in ('private','author'), 'unknown access route')
            cite(row['privateEvidence'])
        positions = [p for p in people[actor]['positions']
                     if p['work'] == topic and covers(p, when)]
        check(len(positions) == 1, actor+' unknown or ambiguous position')
        for p in positions:
            cite(p)
            check(p['stance'] in ('supports','opposes','reserved','undecided')
                  and p['stance'] == row['stance'], actor+' stance mismatch')
    return errors
