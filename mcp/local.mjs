// Test bridge. Never expose the loopback listener as a public server.
import {createServer} from "node:http";
import worker from "./worker.mjs";
const server=createServer(async(req,res)=>{
  try{
    const request=new Request('http://127.0.0.1:'+server.address().port+req.url,{
      method:req.method,headers:req.headers,body:req.method==="POST"?req:undefined,duplex:"half"});
    const out=await worker.fetch(request,{OPENAI_CHALLENGE:"local-test"});
    res.writeHead(out.status,Object.fromEntries(out.headers));
    res.end(Buffer.from(await out.arrayBuffer()));
  }catch{res.writeHead(400);res.end();}
});
server.listen(0,"127.0.0.1",()=>console.log("http://127.0.0.1:"+server.address().port));
