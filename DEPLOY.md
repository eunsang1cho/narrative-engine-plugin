# Narrative Engine · Deploy the optional impact service

[Workflow runs](https://github.com/eunsang1cho/narrative-engine-plugin/actions/workflows/impact.yml) · [Worker source](mcp/worker.mjs) · [Review package](mcp/README.md)

The 0.1.2 ZIP runs without this service. Choose one provider. Keep the other disabled. There is no model API, database, custom domain or paid build runner in this workflow. Never add payment details for this setup.

## Vercel Hobby

For a personal, noncommercial project, use an existing Hobby workspace. Stop if a plan upgrade, trial or payment is requested. Import eunsang1cho/narrative-engine-plugin on the main branch with the repository root as project root. Use the Other preset and leave the build settings in vercel.json. Limit GitHub access to this repository. Do not add API keys or Cloudflare credentials. Keep WORKERS_FREE_CONFIRMED unset.

Vercel runs its own build checks on Git pushes. GitHub runs the Python parity suite independently. Use the public production origin, not a protected preview. Run the synthetic check with the actual URL.

    node mcp/smoke.mjs https://YOUR-PROJECT.vercel.app/mcp

For OpenAI verification, set OPENAI_CHALLENGE in the production environment to the exact public challenge string, redeploy and check /.well-known/openai-apps-challenge. The route returns 404 until configured. Keep verification separate from publishing. See [candidate packaging](mcp/README.md#candidate-packaging).

## Cloudflare alternative

### Before enabling deployment

1. In the [Cloudflare dashboard](https://dash.cloudflare.com/), confirm Workers Free on the target account. Set up a workers.dev subdomain. Confirm that narrative-engine-impact is unused or is the Worker dedicated to this project. Deployment replaces the code at that name.
2. Create a [Cloudflare API token](https://developers.cloudflare.com/workers/ci-cd/external-cicd/github-actions/) scoped to the selected account and Worker deployment. Prefer a dedicated free account. Keep the token out of chats, Git, screenshots and issue reports.
3. In [Actions secrets](https://github.com/eunsang1cho/narrative-engine-plugin/settings/secrets/actions), create repository secrets CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN. Use the account ID, not a zone ID or global key.
4. In [Actions variables](https://github.com/eunsang1cho/narrative-engine-plugin/settings/variables/actions), set WORKERS_SUBDOMAIN to the single label immediately before .workers.dev. Set WORKERS_FREE_CONFIRMED to true last. This flag records your confirmation. It cannot detect a later billing plan change.
5. Open [Narrative impact](https://github.com/eunsang1cho/narrative-engine-plugin/actions/workflows/impact.yml), select Run workflow and choose main. Check both jobs. Only use the HTTPS URL printed in the summary after the live smoke test passes.

### Operation

Changes to the Worker directory, skill scripts or workflow trigger checks. Pull requests run tests and bundle validation without deployment credentials. Deployment runs only after verification on the original public repository's main branch with the opt-in variable enabled. A stale revision stops before upload. The Cloudflare credentials are available only in the deployment step. A live check failure does not undo the upload. Inspect Workers deployments and roll back to a known good version if necessary.

Remove WORKERS_FREE_CONFIRMED to pause future deployments. Cancel pending runs and revoke the token to remove access. Disable the live Worker separately to stop traffic. Recheck the plan before changing accounts. Review [Workers limits](https://developers.cloudflare.com/workers/platform/limits/) and [GitHub runner billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions). Stay on the free plan and keep the local fallback if quota is exhausted.
