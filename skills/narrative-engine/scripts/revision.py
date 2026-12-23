"""Reindex semantic branches and preview scoped story decisions."""
from copy import deepcopy
from dependencies import build, query
from pipeline import digest
from semantic import body_hash
from story import ensure
from ne2 import assemble
import hashlib
import json


def fingerprint(value):
    return hashlib.sha256((json.dumps(value, indent=2, ensure_ascii=False,
                                      sort_keys=True)+'\n').encode()).hexdigest()


def compile_revision(branch, anchors, limits):
    obj, prose = branch['objects'], branch['prose']
    order = obj['story']['order']
    ensure(set(prose)==set(order)==set(anchors),'incomplete scene coverage')
    ensure(len(order)==len(limits['scenes']), 'wrong profile')
    ensure(body_hash(order,prose)==branch['manuscript'],'stale manuscript')
    links, lengths, line = [], {}, 1
    for scene, (low,high,_) in zip(order,limits['scenes']):
        assemble(obj,scene)
        text = prose[scene]
        lengths[scene] = len(text)
        ensure(low<=len(text)<=high, 'scene length '+scene)
        for symbol,kind,quote in anchors[scene]:
            ensure(quote.strip() and text.count(quote)==1,'missing or ambiguous anchor '+symbol)
            if symbol.startswith('module:'):
                ensure(symbol[7:] in obj['context']['fan']['implants'],'retired module')
            links.append((symbol,scene,kind,line+text.count('\n',0,text.index(quote))))
        line += text.count('\n')+2
    low,high = limits['total']
    ensure(low<=sum(lengths.values())+2*(len(order)-1)<=high,'total length')
    parent = branch['parent']
    binding = dict(project=parent['project'],run=parent['run'],objects=fingerprint(obj),
                   manuscript=branch['manuscript'],annotations=fingerprint(anchors),
                   planRevision=parent['planRevision']+1,proseRevision=parent['proseRevision']+1,
                   limits=digest(limits),parent=digest(parent))
    return build(obj,links,binding,lengths)


def refresh(branch, anchors, limits):
    out = deepcopy(branch)
    out['index'] = compile_revision(out,anchors,limits)
    out['anchors'] = deepcopy(anchors)
    out['pending'] = [v for v in branch['pending'] if v!='refresh semantic anchors']
    return out


def plan(index, request):
    ensure(request['instruction'].strip() and request['preserve'], 'missing intent')
    scope = query(index,request['symbol'])
    ensure(scope['review'],'unresolved dependency')
    return dict(index=digest(index),request=request,scope=scope)


def preview(doc, proposal, drafts, limits):
    idx = doc['index']
    ensure(proposal==plan(idx,proposal['request']), 'stale plan')
    ensure(compile_revision(doc,doc['anchors'],limits)==idx, 'stale branch')
    targets = proposal['scope']['review']
    ensure(set(drafts)==set(targets), 'wrong scope')
    child = deepcopy(doc)
    child['parent'] = idx['binding']
    order = child['objects']['story']['order']
    for key, change in drafts.items():
        ensure(change['body']!=doc['prose'][key], 'unchanged draft')
        child['prose'][key] = change['body']
        child['anchors'][key] = change['anchors']
        child['objects']['story']['scenes'][key]['intent'] = change['intent']
        old = {s for s,_,_ in doc['anchors'][key]}
        new = {s for s,_,_ in change['anchors']}
        ensure(set(change.get('retired',[]))==old-new, 'unexplained anchor loss')
    child['manuscript'] = body_hash(order,child['prose'])
    child.pop('approval',None)
    child.pop('candidateHash',None)
    child = refresh(child,child['anchors'],limits)
    for symbol in proposal['request']['preserve']:
        ensure(symbol in idx['reverse'] and set(idx['reverse'][symbol]) <= set(child['index']['reverse'].get(symbol,{})), 'lost protected dependency')
    return dict(source=digest(doc),proposal=proposal,drafts=drafts,child=child,
                preserved={k:digest(doc['prose'][k]) for k in order if k not in drafts})


def apply(doc, candidate, limits, token, approval):
    ensure(approval.strip() and token==digest(candidate),'approval mismatch')
    ensure(candidate==preview(doc,candidate['proposal'],candidate['drafts'],limits),'modified candidate')
    child = deepcopy(candidate['child'])
    ensure(all(digest(child['prose'][k])==v for k,v in candidate['preserved'].items()),'unselected change')
    child.update(approval=approval,candidateHash=token)
    child.setdefault('history',[]).append(dict(parent=candidate['source'],approval=approval,
                                               token=token,proposal=candidate['proposal']))
    return child


def main():
    import argparse
    from pipeline import read
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['refresh','plan','preview','apply'])
    parser.add_argument('source',help='Index for plan, working copy otherwise')
    parser.add_argument('input',help='Anchors, request, plan, or candidate')
    parser.add_argument('--limits')
    parser.add_argument('--drafts')
    parser.add_argument('--token')
    parser.add_argument('--approval',default='')
    parser.add_argument('--out',required=True)
    args = parser.parse_args()
    data, item = read(args.source),read(args.input)
    if args.action=='plan':
        result = plan(data,item)
    else:
        ensure(args.limits,'limits required')
        limits = read(args.limits)
        if args.action=='refresh':
            result = refresh(data,item,limits)
        elif args.action=='preview':
            ensure(args.drafts,'drafts required')
            result = preview(data,item,read(args.drafts),limits)
            print(digest(result))
        else:
            result = apply(data,item,limits,args.token,args.approval)
    with open(args.out,'x',encoding='utf8') as handle:
        json.dump(result,handle,ensure_ascii=False,indent=2)


if __name__=='__main__':
    main()
