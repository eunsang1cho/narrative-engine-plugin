"""Index explicit Korean clock mentions at ingestion. Query JSON only."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

from dramatic_review import impact

HOURS = "열두 열한 열 아홉 여덟 일곱 여섯 다섯 네 세 두 한".split()
CLOCK = re.compile(
    r"(?P<fixed>정오|자정)|"
    r"(?P<period>오전|오후|밤|낮|새벽|저녁|아침)\s*(?P<hour>" +
    "|".join(HOURS) + r"|1[012]|[1-9])\s*시(?!간)(?:\s*[0-5]?\d분)?|"
    r"(?<!\d)(?P<h>2[0-3]|[01]?\d):(?P<m>[0-5]\d)(?!\d)"
)


def stamp(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def hour(match):
    if match['fixed']:
        return 12 if match['fixed'] == '정오' else 0
    if match['h']:
        return int(match['h'])
    raw = match['hour']
    value = int(raw) if raw.isdigit() else 12 - HOURS.index(raw)
    if match['period'] == '밤' and (value == 12 or value < 6):
        return value % 12
    return value % 12 + (12 if match['period'] in ('오후','밤','저녁','낮') else 0)


def build(index, scenes, chapters):
    postings = {}
    for n, text in enumerate(chapters, 1):
        for match in CLOCK.finditer(text):
            postings.setdefault(str(hour(match)), []).append(
                [n, match.start(), match.end()])
    consumers = {}
    for name, row in scenes.items():
        for fact in row['requires']:
            consumers.setdefault(fact, []).append(row['chapter'])
    links = {}
    for uid, node in index['nodes'].items():
        scene = scenes[node['scene']]
        if scene['chapter'] != node['chapter']:
            raise ValueError('Scene mismatch')
        links[uid] = {f: sorted(set(consumers[f])) for f in scene['writes'] if f in consumers}
    return dict(schema='time-review.1', coverage='partial', parent=stamp(index),
                body=sha256('\n\n'.join(chapters).encode()).hexdigest(),
                hours=postings, directConsumers=links)


def inspect(index, supplement, key, old_hour, body):
    if supplement['parent'] != stamp(index) or supplement['body'] != body:
        raise ValueError('Stale index')
    result = impact(index, key)
    hits = supplement['hours'].get(str(old_hour))
    if result['chapters'] is None or not hits:
        return dict(status='unresolved', chapters=None)
    reasons = {}

    def add(n, reason):
        reasons.setdefault(str(n), set()).add(reason)

    for uid in result['nodes']:
        add(index['nodes'][uid]['chapter'], uid)
        for fact, chapters in supplement['directConsumers'][uid].items():
            for n in chapters:
                add(n, 'uses:' + fact)
    for n, start, end in hits:
        add(n, f'hour:{start}-{end}')
    for n, start, end in supplement['hours'].get(str((old_hour-1) % 24), []):
        add(n, f'preceding-hour:{start}-{end}')
    return dict(status='review', coverage='partial', chapters=sorted(map(int, reasons)),
                reasons={k: sorted(v) for k,v in reasons.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for field in ('index','supplement','key','old_hour','body'):
        parser.add_argument(field)
    args = parser.parse_args()
    print(json.dumps(inspect(json.loads(Path(args.index).read_bytes()),
                             json.loads(Path(args.supplement).read_bytes()),
                             args.key, int(args.old_hour), args.body), indent=2))
