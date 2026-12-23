"""Round-trip a real NE-1 import and synthetic graph variants over loopback MCP."""
import asyncio, json, subprocess, sys, random
from pathlib import Path
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from project_graph import project

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'skills/narrative-engine/scripts'))
import dependencies, start, legacy


def example():
    raw='Mina sends the key.\n\nThe gate opens.\n\nThe courier departs.'
    rows=[dict(id='a',title='Key',start=1,actors={'m':'Mina'},writes={'key':True}),
          dict(id='b',title='Gate',start=2,requires={'key':True},writes={'gate':True}),
          dict(id='c',title='Courier',start=3,requires={'gate':True})]
    mapping=dict(mode='import',source=start.scan(raw)['source'],timeline=list('abc'),scenes=rows)
    doc,issues=start.prepare(raw,'import',mapping,'local-only')
    assert not issues,issues
    return legacy.index(doc)


async def check(url):
    async with httpx.AsyncClient(base_url=url,trust_env=False) as h:
        assert (await h.get('/.well-known/openai-apps-challenge')).text=='local-test'
        assert (await h.get('/mcp')).status_code==405
        assert (await h.post('/mcp',headers={'Origin':'https://wrong.invalid'},json={})).status_code==403
        assert (await h.post('/mcp',json={'data':'x'*33000})).status_code==413
        assert (await h.post('/mcp',content='{',headers={'Content-Type':'application/json'})).status_code==400
    async with streamablehttp_client(url+'/mcp',httpx_client_factory=lambda **kw: httpx.AsyncClient(trust_env=False,**kw)) as (read,write,_):
        async with ClientSession(read,write) as client:
            await client.initialize()
            tools=(await client.list_tools()).tools
            assert [x.name for x in tools]==['trace_scene_impact']
            name=tools[0].name
            async def compare(idx,symbol):
                data=project(idx,symbol)
                expected=dependencies.query(idx,symbol)
                result=await client.call_tool(name,data)
                assert not result.isError
                got=result.structuredContent
                assert got['coverage']=='partial' and got['status']==expected['status']
                if expected['review'] is None:
                    assert got['review'] is None and got['effort'] is None
                    return
                ids=list(idx['lengths'])
                assert sorted(ids[i] for i in got['review'])==expected['review']
                assert got['edgeVisits']==expected['edgeVisits']
                for key,v in got['effort'].items():
                    assert expected['effort'][key]==v
                for i in got['review']:
                    path=expected['paths'][ids[i]]
                    assert got['parent'][i]==ids.index(path[-2] if len(path)>1 else path[0])
            idx=example()
            for symbol in ['scene:a','label:b','actor:m','world:year','knowledge:unknown']:
                await compare(idx,symbol)
            base=project(idx,'scene:a')
            assert 'Mina' not in json.dumps(base) and 'key' not in json.dumps(base)
            for change in [dict(prose='private'),dict(edges=[[0,3]]),dict(lengths=[True,1,2])]:
                bad=await client.call_tool(name,{**base,**change})
                assert bad.isError and 'private' not in str(bad)
            rng=random.Random(23)
            for n in list(range(1,41))+[256]:
                keys=[str(i) for i in range(n)]
                idx=dict(schema='NE-2.index.1',lengths={k:rng.randrange(1001) for k in keys},
                    graph={k:rng.sample(keys,min(n,4)) for k in keys},
                    reverse={'knowledge:k':{k:[] for k in rng.sample(keys,min(2,n))}})
                await compare(idx,'knowledge:k')
            print('PASS: MCP initialize/list/call, 46 local parity checks, 3 invalid inputs, 5 HTTP checks')


if __name__=='__main__':
    process=subprocess.Popen(['node',str(here/'local.mjs'),*sys.argv[1:]],stdout=subprocess.PIPE,text=True)
    try:
        asyncio.run(check(process.stdout.readline().strip()))
    finally:
        process.terminate()
        process.wait()
