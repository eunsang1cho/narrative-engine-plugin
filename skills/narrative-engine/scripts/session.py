"""Open a project and bind a short pitch to the exact proposed writing task."""
import argparse
import json
import ir
import pipeline
import revision
from pipeline import digest, read
from story import ensure


def inspect(doc):
    if doc.get('schema')=='NE-1':
        state = ir.replay(doc)
        n = len(doc['history'])
        project = doc['project']
        pending = sorted(ir.pending(doc,n))
        order = state['order']
        prose = state['prose']
        kind = 'NE-1'
    else:
        idx = doc.get('index')
        ensure(idx and idx.get('schema')=='NE-2.index.1','missing or unsupported index')
        binding = idx['binding']
        project = binding['project']
        obj,prose = doc['objects'],doc['prose']
        order = obj['story']['order']
        pending = doc.get('pending',[])
        if doc.get('schema')=='NE-2.trial.1':
            kind = 'NE-2.literal'
            n = binding['revision']
            rebuilt = pipeline.compile_project(project,obj,prose,doc['symbols'],n)
            ensure(rebuilt['index']==idx,'stale literal index')
        else:
            ensure('schema' not in doc,'unsupported semantic format')
            kind = 'NE-2.semantic'
            n = binding['proseRevision']
            ensure(revision.fingerprint(obj)==binding['objects'] and
                   revision.fingerprint(doc['anchors'])==binding['annotations'] and
                   revision.body_hash(order,prose)==binding['manuscript']==doc['manuscript'],
                   'stale semantic source')
            ensure(set(order)==set(prose) and idx['lengths']=={k:len(v) for k,v in prose.items()},
                   'stale scene lengths')
    return dict(project=project,format=kind,revision=n,source=digest(doc),order=order,
                pending=pending,missing=[k for k in order if not prose.get(k)],
                bodyLength=len('\n\n'.join(prose[k] for k in order)) if all(prose.get(k) for k in order) else None)


def pitch(doc, request):
    summary = request['summary']
    ensure(isinstance(summary,list) and 2 <= len(summary) <= 5,'expected 2 to 5 lines')
    ensure(all(isinstance(s,str) and s.strip() and s.splitlines()==[s] for s in summary),'invalid line')
    ensure(isinstance(request['constraints'],dict) and request['constraints'],'missing constraints')
    ensure(request['instruction'].strip(),'missing instruction')
    binding = inspect(doc)
    stage = 'awaiting-author'
    return dict(stage=stage,binding=binding,request=request,token=digest([stage,binding,request]))


def decide(doc, ticket, response):
    ensure(ticket==pitch(doc,ticket['request']) and response['token']==ticket['token'],'stale pitch')
    ensure(response['decision'] in ('approve','reject') and response['words'].strip(),'explicit response required')
    return dict(stage='draft-only' if response['decision']=='approve' else 'rejected',
                pitch=ticket,response=response)


def verify(doc, request, receipt):
    ensure(receipt==decide(doc,pitch(doc,request),receipt['response']) and receipt['stage']=='draft-only',
           'approval for current draft required')
    return dict(stage='draft-only',project=receipt['pitch']['binding']['project'],token=receipt['pitch']['token'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['open','pitch','decide','verify'])
    parser.add_argument('project')
    parser.add_argument('--request')
    parser.add_argument('--ticket')
    parser.add_argument('--response')
    parser.add_argument('--receipt')
    parser.add_argument('--out')
    args = parser.parse_args()
    doc = read(args.project)
    if args.action=='open':
        result = inspect(doc)
    elif args.action=='pitch':
        result = pitch(doc,read(args.request))
    elif args.action=='decide':
        result = decide(doc,read(args.ticket),read(args.response))
    else:
        result = verify(doc,read(args.request),read(args.receipt))
    text = json.dumps(result,ensure_ascii=False,indent=2)
    if args.out:
        with open(args.out,'x',encoding='utf8') as out:
            out.write(text+'\n')
    else:
        print(text)


if __name__=='__main__':
    main()
