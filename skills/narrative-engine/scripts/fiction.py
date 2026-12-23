"""Plan and audit short fiction from a replayed NE-1 project."""
import argparse
import difflib
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
import ir
import research

PROFILE = Path(__file__).resolve().parents[1] / 'assets' / 'short-fiction.json'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def plan(profile):
    rows = profile['scenes']
    low, high = profile['total']
    separators = 2 * (len(rows) - 1)
    ir.require(rows and 0 < low <= high, 'invalid total')
    for a, b, goal in rows:
        ir.require(0 < a <= b and goal.strip(), 'invalid scene')
    floor = max(low, sum(r[0] for r in rows) + separators)
    ceiling = min(high, sum(r[1] for r in rows) + separators)
    ir.require(floor <= ceiling, 'infeasible length constraints')
    target = (floor + ceiling) // 2
    sizes = [r[0] for r in rows]
    left = target - separators - sum(sizes)
    while left:
        for i, row in enumerate(rows):
            if left and sizes[i] < row[1]:
                sizes[i] += 1
                left -= 1
    return dict(target=target, sizes=sizes, separators=separators)


def inspect(state, profile):
    plan(profile)
    order = state['order']
    ir.require(len(order) == len(profile['scenes']), 'wrong scene count')
    parts, counts, failures = [], {}, []
    paragraphs = defaultdict(list)
    for key, (lo, hi, _) in zip(order, profile['scenes']):
        part = state['prose'].get(key)
        ir.require(isinstance(part, str) and part.strip() and '\r' not in part,
                   'missing prose or non-LF input '+key)
        parts.append(part)
        counts[key] = len(part)
        if not lo <= len(part) <= hi:
            failures.append(key)
        for n, line in enumerate(part.splitlines(), 1):
            if len(line.strip()) >= 20:
                paragraphs[line.strip()].append([key, n])
    body = '\n\n'.join(parts)
    lo, hi = profile['total']
    if not lo <= len(body) <= hi:
        failures.append('total')
    return body, dict(counts=counts, total=len(body), lengthFailures=failures,
                      repeatedLines=[v for v in paragraphs.values() if len(v) > 1])


def evaluate(state, profile, report, review):
    keys = [*profile['requirements'], *profile['audit']]
    keys += [f'S{i+1:02}' for i in range(len(state['order']))]
    keys.remove('A08')
    rows = review.get('items', {})
    ir.require(set(rows) <= set(keys), 'unexpected review ID')
    pending, issues = [], []
    for key in keys:
        row = rows.get(key)
        if not row:
            pending.append(key)
            continue
        ir.require(row['result'] in ('pass', 'issue', 'unknown') and row['reason'].strip(), key)
        evidence = row['evidence']
        for item in evidence:
            quote = item['quote']
            ir.require(quote.strip() and quote in state['prose'][item['scene']], key+' invalid quote')
        if row['result'] == 'unknown':
            pending.append(key)
            continue
        ir.require(evidence, key+' needs evidence')
        if key.startswith('S'):
            ir.require(any(e['scene'] == state['order'][int(key[1:])-1] for e in evidence), key)
        if profile['id'] == 'SF02' and key == 'R12' and row['result'] == 'pass':
            ir.require(set(state['order'][:2]) <= {e['scene'] for e in evidence}, 'early payoff evidence')
        if key == 'A07' and row['result'] == 'pass':
            ir.require({state['order'][0], state['order'][-1]} <= {e['scene'] for e in evidence}, key)
        if key in ('A04','A05') and row['result'] == 'pass':
            ir.require(any(s.strip() for s in row.get('sources', [])), key+' needs sources')
        if row['result'] == 'issue':
            issues.append(key)
    if report['lengthFailures']:
        issues.append('A08')
    return dict(pending=pending, issues=issues, items=rows)


def run(doc, profile, revision, review, selected):
    current = len(doc['history'])
    state = ir.replay(doc)
    body, measures = inspect(state, profile)
    binding = dict(project=doc['project'], revision=current, stateHash=ir.digest(state),
                   profileHash=ir.digest(profile))
    if review is not None:
        ir.require(review['binding'] == binding, 'stale review')
    report = dict(binding=binding, **measures, **evaluate(state, profile, measures, review or {}))
    report['researchIssues'] = research.inspect(state, profile['id']) if profile['id'] in ('SF01','SF02') else []
    report['sha256'] = hashlib.sha256(body.encode()).hexdigest()
    files = {'manuscript.txt': body}
    if revision is not None:
        ir.require(0 <= revision < current, 'invalid draft revision')
        old = ir.replay(doc, revision)
        ir.require(old['order'] == state['order'], 'order changed')
        original, report['draft'] = inspect(old, profile)
        changed = [k for k in state['order'] if old['prose'][k] != state['prose'][k]]
        ir.require(set(changed) <= set(selected) <= set(state['order']), 'outside selected scenes')
        report.update(changed=changed, draftRevision=revision, selected=selected)
        files['revision.diff'] = ''.join(difflib.unified_diff(
            (original+'\n').splitlines(True), (body+'\n').splitlines(True), 'draft', 'current'))
    report['status'] = 'blocked' if report['issues'] or report['researchIssues'] else (
        'incomplete' if report['pending'] else 'review-recorded')
    if profile['id'] == 'SF02':
        report['readerReview'] = 'pending independent reader feedback'
    for name, data in [('audit', report), ('requirements',profile), ('project',doc)]:
        files[name+'.json'] = json.dumps(data, ensure_ascii=False, indent=2)
    return files, report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', default=PROFILE)
    parser.add_argument('--project')
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--review')
    parser.add_argument('--draft', type=int)
    parser.add_argument('--selected', nargs='+', default=[])
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    profile = read(args.profile)
    if args.preflight:
        ir.require(args.project and profile['id'] in ('SF01','SF02') and not
                   (args.out or args.review or args.selected or args.draft is not None), 'invalid preflight')
        state = ir.replay(read(args.project))
        issues = research.inspect(state, profile['id'])
        print(json.dumps(dict(stateHash=ir.digest(state), researchIssues=issues)))
        return 2 if issues else 0
    if not args.project:
        ir.require(not (args.review or args.out or args.selected or args.draft is not None), 'missing project')
        print(json.dumps(plan(profile)))
        return 0
    ir.require(args.out and (not args.selected or args.draft is not None), 'check output or draft')
    files, report = run(read(args.project), profile, args.draft,
                        read(args.review) if args.review else None, args.selected)
    args.out.mkdir()
    for name, data in files.items():
        path = args.out / name
        path.write_bytes(data.encode())
        ir.require(path.read_bytes() == data.encode(), 'export mismatch')
    print(report['status'], report['total'])
    return 0 if report['status'] == 'review-recorded' else 2


if __name__ == '__main__':
    sys.exit(main())
