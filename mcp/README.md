# Remote impact preview · 0.2.0

The [hosted preview](https://narrative-engine-plugin.vercel.app) accepts MCP requests at `/mcp`. Watch the [recorded response replay](https://narrative-engine-plugin.vercel.app/walkthrough.mp4) using synthetic graphs. The stable ZIP remains offline. The [0.2.0 candidate](../dist/narrative-engine-0.2.0.zip) is available for testing. Directory approval is unconfirmed. [Data handling](PRIVACY.md) · [Usage terms](TERMS.md)

## Try locally

Use Node.js 24 and Python 3.12 with the Python MCP SDK 1.29.0. Run from the repository root.

    python3 -B mcp/check.py

The check starts a loopback server on a random port, calls it with the SDK, compares results against the bundled Python engine and shuts it down. On 2026-12-23 this passed 46 comparisons (five from a three-scene import and 41 generated graphs including cycles and a 256-scene case), three rejected input cases and five HTTP checks. These are local results. Production latency and CPU usage remain unmeasured.

Example tool arguments for trace_scene_impact

    {"lengths":[100,200,300],"edges":[[0,1],[1,2]],"roots":[0],"mode":"causal"}

The key changes in scene 0. Scene 1 uses it to open the gate. Scene 2 requires an open gate. Review all three, 600 characters and 11 units, Effort 36. A title change with the same root reviews one scene, zero prose characters and Effort 10. An unknown root reports unresolved. These scores estimate review scope only. Use the local index and [projection](project_graph.py) instead of sending prose. See [routing](routing.md).

## Hosting

For Vercel Hobby, see the [deployment guide](../DEPLOY.md). Run npm test and python3 -B mcp/check.py --vercel to test the adapter locally.

### Cloudflare alternative

Use a new Worker on a confirmed Workers Free account. No other services or secrets are needed. Deploy worker.mjs as a module with observability and preview URLs disabled. For Wrangler, run wrangler deploy from this directory after confirming the target account and unused service name. Do not enable billing. The public tool can exhaust the free quota. Use local fallback when unavailable. Request limits are 32 KiB, 256 scenes, 1,024 distinct directed edges and 1,000,000 characters per scene.

Use the assigned HTTPS origin and path /mcp. For domain verification, configure OPENAI_CHALLENGE with the public challenge value provided by the portal. Check the exact plain text at /.well-known/openai-apps-challenge. Remove the value when no longer needed. Test the live MCP connection with synthetic data before submission.

## Candidate packaging

After verifying the public service and recording a reviewer-accessible demo, run from the repository root with a bare HTTPS origin and video URL.

    python3 -B mcp/package.py "$WORKER_ORIGIN" "$DEMO_URL" narrative-engine-0.2.0.zip

The builder uses the stable release as input and adds opt-in routing, numeric projection, anonymous MCP configuration, listing links, five positive cases, three negative cases and release notes. Review the publisher details, policy pages and links before uploading. The production scan and human review are separate steps.

Tool annotation rationale for reviewers

- Read-only and non-destructive. No file, account or external resource is modified.
- Closed-world. All computations use the supplied graph. There are no outbound fetches.
- Idempotent. Replaying the same ordered input yields the same result.
