// Stateless MCP over Streamable HTTP. No SDK, storage, logging or outbound calls.
const versions = ["2025-11-25", "2025-06-18", "2025-03-26"];
const id = {type:"integer", minimum:0, maximum:255};
const list = (items,maxItems=256) => ({type:"array",items,maxItems});
const tool = {
  name:"trace_scene_impact",
  description:"Trace review scope for one indexed fiction change. Use only a locally projected graph with zero-based scene IDs, lengths in characters, directed prerequisite-to-dependent pairs and direct references. Use causal for facts, direct for appearances, title for labels. Empty roots mean unresolved. Never send text. Returns partial coverage and effort, not approval.",
  annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false,idempotentHint:true},
  inputSchema:{type:"object",additionalProperties:false, required:["lengths","edges","roots","mode"],
    properties:{lengths:{...list({type:"integer",minimum:0,maximum:1000000}),minItems:1},
      edges:list({...list(id,2),minItems:2},1024),roots:list(id),
      mode:{type:"string",enum:["causal","direct","title"]}}}
};
const object = x => !!x && typeof x==="object" && !Array.isArray(x);
const integer = (x,n) => Number.isInteger(x) && x>=0 && x<n;
function trace(a) {
  if (!object(a) || Object.keys(a).length!==4) return null;
  const {lengths,edges,roots,mode}=a;
  if (![lengths,edges,roots].every(Array.isArray) || !["direct","causal","title"].includes(mode)) return null;
  const n=lengths.length, valid=x=>integer(x,n);
  if (!n || n>256 || roots.length>n || edges.length>1024 ||
      !lengths.every(x=>integer(x,1000001)) || !roots.every(valid) ||
      new Set(roots).size!==roots.length) return null;
  const graph=lengths.map(()=>new Set());
  for(const pair of edges){
    if(!Array.isArray(pair)||pair.length!==2||!pair.every(valid)) return null;
    const [s,d]=pair;
    if(graph[s].has(d)) return null;
    graph[s].add(d);
  }
  if(!roots.length) return {status:"unresolved",coverage:"partial",review:null,effort:null};
  // One predecessor per scene preserves a shortest explanation without quadratic output.
  const parent=lengths.map(()=>-1), queue=[...roots];
  for(const r of roots) parent[r]=r;
  let edgeVisits=0;
  if(mode==="causal") for(const s of queue) for(const d of graph[s]){
    edgeVisits++;
    if(parent[d]===-1){parent[d]=s; queue.push(d);}
  }
  const review=queue.sort((a,b)=>a-b);
  const chars=mode==="title"?0:review.reduce((sum,i)=>sum+lengths[i],0);
  const units=review.length+4*Math.ceil(chars/500);
  return {status:"review-only",coverage:"partial",review,parent,edgeVisits,
    effort:{version:"effort-v1",chars,units,score:Math.min(100,Math.round(10*Math.log2(1+units)))}};
}
const response=(body,status=200)=>Response.json(body,{status,headers:{"Cache-Control":"no-store"}});
async function parse(request){
  const reader=request.body?.getReader();
  if(!reader) throw Error();
  const buf=new Uint8Array(32768);
  let size=0;
  while(true){
    const {done,value}=await reader.read();
    if(done) break;
    if(size+value.length>buf.length){await reader.cancel();throw RangeError();}
    buf.set(value,size);size+=value.length;
  }
  return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(buf.subarray(0,size)));
}
export default {async fetch(request,env={}){
  const url=new URL(request.url);
  if(url.pathname==="/.well-known/openai-apps-challenge" && request.method==="GET" && env.OPENAI_CHALLENGE)
    return new Response(env.OPENAI_CHALLENGE,{headers:{"Content-Type":"text/plain","Cache-Control":"no-store"}});
  if(url.pathname!=="/mcp" || url.search) return new Response(null,{status:404});
  const origin=request.headers.get("origin");
  if(origin!==null && origin!==url.origin && origin!=="https://chatgpt.com") return new Response(null,{status:403});
  if(request.method!=="POST") return new Response(null,{status:405,headers:{Allow:"POST"}});
  if(request.headers.get("content-type")?.split(";")[0].trim().toLowerCase()!=="application/json")
    return new Response(null,{status:415});
  const version=request.headers.get("mcp-protocol-version");
  if(version && !versions.includes(version)) return new Response(null,{status:400});
  let msg;
  const fail=(code,message,status=200,id=null)=>response({jsonrpc:"2.0",id,error:{code,message}},status);
  try{msg=await parse(request);}catch(e){return fail(-32700,"Invalid payload",e instanceof RangeError?413:400);}
  if(!object(msg)||msg.jsonrpc!=="2.0"||typeof msg.method!=="string"||
      (msg.params!==undefined && !object(msg.params)))return fail(-32600,"Invalid request",400);
  const {method,id,params={}}=msg;
  if(id===undefined && method.startsWith("notifications/"))return new Response(null,{status:202});
  if(!Number.isSafeInteger(id) && !(typeof id==="string" && id.length<=128)) return fail(-32600,"Invalid id",400);
  const ok=result=>response({jsonrpc:"2.0",id,result});
  if(method==="initialize")return ok({protocolVersion:versions.includes(params.protocolVersion)?params.protocolVersion:versions[0],
    capabilities:{tools:{listChanged:false}},serverInfo:{name:"narrative-engine",version:"0.2.0"}});
  if(method==="ping")return ok({});
  if(method==="tools/list")return ok({tools:[tool]});
  if(method!=="tools/call")return fail(-32601,"Unknown method",200,id);
  if(params.name!==tool.name)return fail(-32602,"Unknown tool",200,id);
  const result=trace(params.arguments);
  if(!result)return ok({isError:true,content:[{type:"text",text:"Invalid graph. Supply only bounded numeric graph data and an allowed mode."}]});
  return ok({content:[{type:"text",text:JSON.stringify(result)}],structuredContent:result});
}};
