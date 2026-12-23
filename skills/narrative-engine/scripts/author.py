"""Conversation adapter for indexed NE-2 working copies."""
import argparse
import difflib
import json
from pathlib import Path

import dependencies
import legacy
import pipeline
import revision
import session
from pipeline import digest, read
from story import ensure, estimate

LABELS = read(Path(__file__).resolve().parents[1]/'assets'/'messages.json')


def plan(index, request):
    language = request.get('language','en')
    labels = LABELS[language]
    instruction = request['instruction'].strip()
    ensure(instruction, 'missing author instruction')
    symbol = request['symbol']
    scope = dependencies.query(index,symbol)
    if scope['review'] is None:
        return dict(stage='unresolved',message=labels['unknown'],request=request)
    action = request['action']
    if action=='inspect':
        operation = None
    elif action=='patch':
        b = index['binding']
        ensure(b.get('schema')=='NE-1','patch requires NE-1')
        operation = dict(project=b['project'],revision=b['revision'],before=b['before'],
                         patch=request['patch'],observations=request.get('observations',{}))
    elif action=='replace':
        ensure('values' in index,'requires literal working copy')
        operation = pipeline.propose(index,symbol,request['value'])
        width = max(len(operation['before']),len(operation['after']))
        scope['effort'] = estimate(dict(review=scope['review'],prose={
            k:len(offsets)*width for k,offsets in index['anchors'][symbol].items()}))
        operation['scopeEstimate'] = operation.pop('effort')
        operation['effort'] = scope['effort']
    elif action=='rewrite':
        ensure('limits' in index['binding'],'requires semantic working copy')
        ensure(isinstance(request['preserve'],list) and all(
            k in index['reverse'] for k in request['preserve']), 'unknown protected symbol')
        operation = revision.plan(index,request)
    else:
        raise ValueError('unknown action')
    names = [f'S{ord(k)-96:02}' if len(k)==1 and 'a'<=k<='z' else k for k in scope['review']]
    summary = labels['scope'].format(scenes=', '.join(names),score=scope['effort']['score'])
    return dict(stage='inspected' if operation is None else 'planned',
                message=summary,request=request,operation=operation,scope=scope,
                binding=digest(index))


def preview(doc, proposal, drafts=None, limits=None, consent=None):
    request = proposal['request']
    if doc.get('schema')=='NE-1':
        idx = legacy.index(doc)
        ensure(request['action']=='patch' and proposal==plan(idx,request),'stale NE-1 plan')
        inner = legacy.execute(doc,proposal['operation'])
        blockers = inner['analysis']['blockers']
        return dict(stage='blocked' if blockers else 'awaiting-approval',
                    source=digest(doc),proposal=proposal,candidate=inner,diff=inner['diff'],
                    message=str(blockers) if blockers else LABELS[request.get('language','en')]['review'])
    ensure(proposal['stage']=='planned' and proposal==plan(doc['index'],request),'stale plan')
    operation = proposal['operation']
    if request['action']=='replace':
        ensure(drafts is None,'unexpected drafts')
        inner = pipeline.preview(doc,pipeline.propose(doc['index'],request['symbol'],request['value']))
        edits = inner['edits']
    else:
        ensure(request['action']=='rewrite' and consent,'draft consent required')
        task = consent['request']
        session.verify(doc,task,consent['receipt'])
        ensure(task['instruction']==request['instruction'] and
               task['constraints'].get('planDigest')==digest(proposal),'different draft plan')
        ensure(drafts and limits,'missing drafts or profile')
        inner = revision.preview(doc,operation,drafts,limits)
        edits = {k:d['body'] for k,d in drafts.items()}
    diff = {}
    for key,value in edits.items():
        diff[key] = list(difflib.unified_diff(doc['prose'][key].splitlines(keepends=True),
                         value.splitlines(keepends=True),fromfile=key,tofile=key,n=1))
    labels = LABELS[request.get('language','en')]
    review = dict(stage='awaiting-approval',message=labels['review'],proposal=proposal,
                  source=digest(doc),candidate=inner,diff=diff)
    if request['action']=='rewrite':
        review['consent'] = consent
    return review


def decide(doc, review, response, limits=None):
    ensure(review['stage']=='awaiting-approval' and response['token']==digest(review)
           and review['source']==digest(doc),'stale decision')
    ensure(isinstance(response['words'],str) and response['words'].strip(),'missing response')
    if response['decision']=='reject':
        return dict(stage='rejected',source=review['source'])
    ensure(response['decision']=='approve','explicit decision required')
    proposal = review['proposal']
    inner = review['candidate']
    ensure(review==preview(doc,proposal,inner.get('drafts'),limits,review.get('consent')),'modified preview')
    args = digest(inner),response['words']
    if doc.get('schema')=='NE-1':
        return legacy.execute(doc,inner,response['words'])
    if proposal['request']['action']=='replace':
        result = pipeline.apply(doc,inner,*args)
    else:
        result = revision.apply(doc,inner,limits,*args)
    result['history'][-1]['authorRequest'] = proposal['request']
    result['history'][-1]['reviewToken'] = response['token']
    if 'consent' in review:
        result['history'][-1]['draftToken'] = review['consent']['receipt']['pitch']['token']
    return result


def run(action, data, params):
    if action=='index':
        if data.get('schema')=='NE-1':
            return legacy.index(data)
        ensure(data.get('index') and data['index'].get('schema')=='NE-2.index.1','refresh index first')
        return data['index']
    if action=='plan':
        return plan(data,params)
    if action=='preview':
        return preview(data,params['proposal'],params.get('drafts'),params.get('limits'),params.get('consent'))
    if action=='decide':
        return decide(data,params['review'],params['response'],params.get('limits'))
    raise ValueError('unknown action')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['index','plan','preview','decide'])
    parser.add_argument('source')
    parser.add_argument('--params')
    parser.add_argument('--out',required=True)
    args = parser.parse_args()
    result = run(args.action,read(args.source),read(args.params) if args.params else {})
    with open(args.out,'x',encoding='utf8') as handle:
        json.dump(result,handle,ensure_ascii=False,indent=2)
    if result.get('stage') in ('planned','awaiting-approval'):
        print(digest(result))
    print(result.get('message',result.get('stage','saved')))
