// Exercise the exact Worker module locally or a supported HTTPS endpoint.
import assert from "node:assert/strict";
import worker from "./worker.mjs";

const endpoint = process.argv[2];
if (endpoint) {
  const url = new URL(endpoint);
  assert.equal(url.protocol, "https:");
  assert.match(url.hostname, /^(?:narrative-engine-impact\.[a-z0-9-]+\.workers\.dev|[a-z0-9-]+\.vercel\.app)$/);
  assert.equal(endpoint, url.origin + "/mcp");
}
async function rpc(method, params, id) {
  const body = JSON.stringify({jsonrpc:"2.0", method, params, id});
  const request = new Request(endpoint || "https://local.invalid/mcp", {
    method:"POST", redirect:"error", body, signal:AbortSignal.timeout(10000),
    headers:{"Content-Type":"application/json",Accept:"application/json, text/event-stream",
      "MCP-Protocol-Version":"2025-06-18"}
  });
  const response = endpoint ? await fetch(request) : await worker.fetch(request);
  if (id === undefined) return assert.equal(response.status, 202);
  assert.equal(response.status, 200);
  const data = await response.json();
  assert.equal(data.id, id);
  assert.equal(data.jsonrpc, "2.0");
  assert.ok(data.result);
  return data.result;
}
const init = await rpc("initialize", {protocolVersion:"2025-06-18",capabilities:{},
  clientInfo:{name:"impact-check",version:"1.0"}},1);
assert.equal(init.protocolVersion,"2025-06-18");
const name = "trace_scene_impact";
await rpc("notifications/initialized",{});
assert.deepEqual((await rpc("tools/list",{},2)).tools.map(t=>t.name),[name]);
const graph = {lengths:[100,200,300],edges:[[0,1],[1,2]],roots:[0],mode:"causal"};
let id=2;
const call = patch=>rpc("tools/call",{name,arguments:{...graph,...patch}},++id);
for (const [patch,review,score] of [
  [{},[0,1,2],36], [{mode:"title"},[0],10], [{mode:"direct"},[0],26],
  [{roots:[0,2]},[0,1,2],36], [{roots:[]},null,null]
]) {
  const result=(await call(patch)).structuredContent;
  assert.deepEqual(result.review,review);
  assert.equal(result.coverage,"partial");
  assert.equal(result.effort?.score ?? null,score);
}
for (const patch of [{edges:[[0,3]]},{roots:[-1]},{extra:1}])
  assert.equal((await call(patch)).isError,true);
console.log("PASS: initialization, discovery and 8 synthetic impact checks",endpoint || "local");
