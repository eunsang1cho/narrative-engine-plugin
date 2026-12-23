"""Keep NE-1 history and lock enforcement behind the author interface."""
import json
import tempfile
from pathlib import Path
import dependencies
import ir
from pipeline import read
from story import ensure, chronology


def index(doc, refs=()):
    state = ir.replay(doc)
    timeline, known = chronology(state)
    ensure(known,'resolve scene chronology before indexing')
    research = state['world'].get('research',{})
    obj = dict(initial=state['world'].get('initial',{}),story=dict(order=state['order'],scenes=state['scenes']),
               relations=dict(castByScene=state['scenes'],edges=state['edges'],
                              uses=research.get('uses',[])),
               timeline=dict(order=timeline),characters=state['cast'],knowledge=state['knowledge'])
    lengths = {k:len(state['prose'].get(k,'')) for k in timeline}
    links = []
    for symbol,scene,kind,quote in refs:
        text = state['prose'].get(scene,'')
        ensure(quote.strip() and quote in text,'unverified reference')
        links.append((symbol,scene,kind,1+text.count('\n',0,text.index(quote))))
    binding = dict(schema='NE-1',project=doc['project'],revision=len(doc['history']),
                   before=ir.digest(state),source=ir.digest(doc))
    return dependencies.build(obj,links,binding,lengths)


def execute(doc, proposal, approval=None):
    with tempfile.TemporaryDirectory() as folder:
        source, change, result = [Path(folder)/k for k in ('source','change','result')]
        source.write_text(json.dumps(doc),encoding='utf8')
        change.write_text(json.dumps(proposal),encoding='utf8')
        args = ['preview' if approval is None else 'apply',str(source),
                '--proposal',str(change),'--out',str(result)]
        if approval is not None:
            args.extend(['--approval',approval])
        ir.main(args)
        return read(result)
