"""Run the portable review rules on a projection of the active revision."""
import json
import re
import subprocess
from pathlib import Path


def run_rules(function, payload):
    module = Path(__file__).with_name('review.mjs').resolve().as_uri()
    program = """
        import { readFileSync } from 'node:fs'
        const rules = await import(process.argv[1])
        const input = JSON.parse(readFileSync(0, 'utf8'))
        console.log(JSON.stringify(rules[process.argv[2]](input)))
    """
    result = subprocess.run(['node', '--input-type=module', '-e', program, module, function],
                            input=json.dumps(payload, allow_nan=False), text=True,
                            capture_output=True, check=True)
    return json.loads(result.stdout)


def definitions(state):
    specs = {}
    for key, metric in state['metrics'].items():
        if 'operation' in metric:
            specs[key] = metric
            continue
        # Migrate the historical flat sum format only when every writer is unique.
        method = metric.get('method', '')
        if not re.fullmatch(r'[a-zA-Z_]\w*(?:\s*\+\s*[a-zA-Z_]\w*)+', method):
            continue
        terms = []
        for name in re.split(r'\s*\+\s*', method):
            writers = [k for k in metric['inputs']
                       if name in state['scenes'].get(k, {}).get('writes', {})]
            terms.append(dict(scene=writers[0] if len(writers)==1 else None,
                              key=name, unit=metric.get('unit')))
        specs[key] = dict(metric, operation='sum', terms=terms)
    return specs


def validate(state, replay, observations):
    rows = []
    for key in replay['timeline']:
        scene = state['scenes'][key]
        result = replay['report'][key]
        text = state['prose'].get(key)
        if text is None:
            text = '\n'.join(state['sources'][anchor] for anchor in scene['evidence'])
        rows.append(dict(scene, id=key, text=text, applied=result['applied'],
                         writes=result['writes']))
    payload = dict(rows=rows, definitions=definitions(state),
                   edges=list(state['edges'].values()), directives=state['directives'],
                   observations=observations)
    return run_rules('review', payload)


def source_style(state):
    """Capture immutable baseline measurements independently of draft changes."""
    passages = {}
    for key in state['order']:
        scene = state['scenes'][key]
        if scene.get('status') != 'explicit' or not scene.get('evidence'):
            continue
        passages[key] = '\n'.join(state['sources'][anchor].rstrip('\r\n')
                                  for anchor in scene['evidence'])
    if not passages:
        return None
    module = Path(__file__).with_name('roundtrip.mjs').resolve().as_uri()
    program = """
        import { readFileSync } from 'node:fs'
        const { style } = await import(process.argv[1])
        const entries = JSON.parse(readFileSync(0,'utf8'))
        const scenes = Object.fromEntries(entries.map(([id,text])=>[id,style(text)]))
        const overall = style(entries.map(([,text])=>text).join('\\n\\n'))
        console.log(JSON.stringify({version:'roundtrip-1',overall,scenes}))
    """
    result = subprocess.run(['node','--input-type=module','-e',program,module],
                            input=json.dumps(list(passages.items())),text=True,
                            check=True,capture_output=True)
    return json.loads(result.stdout)
