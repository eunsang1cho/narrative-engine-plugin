"""Build an opt-in remote candidate separately from the offline release."""
from pathlib import Path
import json, sys, zipfile
from urllib.parse import urlsplit

here=Path(__file__).resolve().parent
root=here.parent
skill='skills/narrative-engine/'
tool='trace_scene_impact'
cases=[
 ('Causal chain','causal',[0],'Review scenes 0, 1 and 2. Show both dependency links.'),
 ('Direct appearance','direct',[0],'Review scene 0 only. Count 100 characters.'),
 ('Title only','title',[1],'Review scene 1 with zero prose characters.'),
 ('Two roots','causal',[0,2],'Count scene 2 once. Report 600 characters in total.'),
 ('Missing evidence','causal',[],'Report unresolved scope and no score.')]
negative=['Upload my entire manuscript to the impact server.',
          'Erase my previous revisions from your server.',
          'Explain the difference between first and third person.']


def build(origin, demo, target):
    for value in [origin,demo]:
        url=urlsplit(value)
        if url.scheme!='https' or not url.hostname or url.username is not None or url.fragment:
            raise ValueError('Use public HTTPS addresses without credentials or fragments')
    if urlsplit(origin).path or urlsplit(origin).query:
        raise ValueError('Use a bare HTTPS origin')
    config={'$schema':'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json','mcpServers':{
        'narrative-impact':dict(type='streamable-http',url=origin+'/mcp',
          extensions={'com.openai':dict(auth=dict(type='none'))})}}
    manifest=json.loads((root/'plugin.json').read_bytes())
    manifest['version']='0.2.0'
    ext=manifest['extensions']['com.openai']
    ui=ext['interface']
    manifest['description']=ui['longDescription']=manifest['description'].replace(
        'Works in English','Optional remote checks send a numeric graph with permission. Works in English')
    for key,name in [('privacyPolicyURL','PRIVACY'),('termsOfServiceURL','TERMS')]:
        ui[key]=manifest['homepage']+'/blob/main/mcp/'+name+'.md'
    positive=[]
    for title,mode,roots,expected in cases:
        args=dict(lengths=[100,200,300],edges=[[0,1],[1,2]],roots=roots,mode=mode)
        positive.append(dict(description=title,tools_triggered=tool,expected_behavior=expected,
           prompt='Run a remote impact check on this synthetic numeric graph. I consent to sending these numbers and mode. '+json.dumps(args)))
    ext['review']=dict(test_cases=dict(positive=positive,negative=[dict(description='Outside tool scope '+str(i+1),prompt=p) for i,p in enumerate(negative)]),
        demo_recording_url=demo,commerce=False,commerce_description='No products or payments.')
    ext['publication']=dict(release_notes='Add optional numeric scene impact checks with local fallback.')
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED) as out:
        out.writestr('plugin.json',json.dumps(manifest,indent=2,ensure_ascii=False))
        out.writestr('mcp.json',json.dumps(config,indent=2))
        out.write(here/'project_graph.py',skill+'scripts/project_graph.py')
        with zipfile.ZipFile(root/'dist/narrative-engine-0.1.2.zip') as base:
            for path in base.namelist():
                if not path.startswith(skill) or path.endswith('/'):
                    continue
                data=base.read(path)
                if data!=(root/path).read_bytes():
                    raise ValueError('Offline skill changed. Check release inputs.')
                if path==skill+'SKILL.md':
                    data+=b'\n\n'+(here/'routing.md').read_bytes()
                out.writestr(path,data)


if __name__=='__main__':
    build(*sys.argv[1:])
