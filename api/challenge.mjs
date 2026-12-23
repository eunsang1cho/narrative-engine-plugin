// Serve the exact public proof only when explicitly configured.
export default {
  fetch(request) {
    const token = process.env.OPENAI_CHALLENGE;
    if (!token || request.method !== "GET") return new Response(null,{status:404});
    return new Response(token,{headers:{"Content-Type":"text/plain","Cache-Control":"no-store"}});
  }
};
