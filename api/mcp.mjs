// Adapt Vercel's rewritten path without reading or logging the request body.
import worker from "../mcp/worker.mjs";

export default {
  fetch(request) {
    const url = new URL(request.url);
    if (url.pathname === "/api/mcp") url.pathname = "/mcp";
    else if (!["/mcp","/.well-known/openai-apps-challenge"].includes(url.pathname))
      return new Response(null, {status:404});
    return worker.fetch(new Request(url, request), {
      OPENAI_CHALLENGE: process.env.OPENAI_CHALLENGE
    });
  }
};
