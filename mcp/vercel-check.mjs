import assert from "node:assert/strict";
import api from "../api/mcp.mjs";
import proof from "../api/challenge.mjs";
import config from "../vercel.json" with {type:"json"};

const routes = Object.fromEntries(config.rewrites.map(r=>[r.source,r.destination]));
const root = "https://example.invalid";
const path = "/.well-known/openai-apps-challenge";
assert.equal(routes[path],"/api/challenge");
assert.equal(routes["/mcp"],"/api/mcp");
delete process.env.OPENAI_CHALLENGE;
assert.equal(proof.fetch(new Request(root+path)).status,404);
process.env.OPENAI_CHALLENGE="synthetic-token";
for (const p of [path,routes[path]]) {
  assert.equal(await proof.fetch(new Request(root+p)).text(),"synthetic-token");
  assert.equal(proof.fetch(new Request(root+p,{method:"POST"})).status,404);
}
for (const p of ["/mcp",routes["/mcp"]]) {
  const send = (origin=root)=>api.fetch(new Request(root+p,{method:"POST",
    headers:{origin,"Content-Type":"application/json"},
    body:JSON.stringify({jsonrpc:"2.0",id:1,method:"tools/list"})}));
  const answer = await (await send()).json();
  assert.equal(answer.result.tools[0].name,"trace_scene_impact");
  assert.equal((await send("https://untrusted.invalid")).status,403);
  assert.equal((await api.fetch(new Request(root+p))).status,405);
}
console.log("PASS: both Vercel routes, challenge, origin and method checks");
