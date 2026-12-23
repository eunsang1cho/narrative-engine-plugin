# Narrative Engine

**Free writing plugin · English and Korean · 0.1.2**

If a letter arrives one day later, which scenes still make sense? Narrative Engine helps writers trace that question through a story, review a proposed edit and keep the earlier version.

I’m sharing this skill for free. I don’t make money from it. If this idea and the work I put into it help even one person, that’s enough for me.

[한국어 안내](GUIDE.ko.txt) · [Skill instructions](skills/narrative-engine/SKILL.md) · [Plugin manifest](plugin.json)

[Download the 0.1.2 plugin ZIP](https://github.com/eunsang1cho/narrative-engine-plugin/raw/main/dist/narrative-engine-0.1.2.zip) · [Source snapshot](https://github.com/eunsang1cho/narrative-engine-plugin/tree/0e5cc12f853d9baa0a4499e76308279029430ad6)

On December 23, 2026, the OpenAI dashboard declined new skills-only submissions before review. This version is distributed through GitHub. For hosts that accept plugin ZIPs, use the download above. For hosts that accept skill folders, extract the ZIP and select `skills/narrative-engine`.

[Optional remote impact preview](mcp/README.md) · [Live endpoint guide](https://narrative-engine-plugin.vercel.app) · [Demo](https://narrative-engine-plugin.vercel.app/walkthrough.mp4) · The stable download above stays offline.

[Deployment setup](DEPLOY.md) · [Automated checks](https://github.com/eunsang1cho/narrative-engine-plugin/actions/workflows/impact.yml)

## Start in conversation

Use a host that supports Agent Plugins and skill execution. Once installed, ask in plain language.

| Your starting point | Try saying |
|---|---|
| A premise | Plan a mystery where a missing key delays a train. Save the plan and wait before drafting. |
| A manuscript | Import this UTF-8 text. Show who knew about the key before departure. Flag uncertain claims. |
| A saved project | Open this project JSON. Show the last revision and anything still awaiting review. |
| A proposed change | Suppose the key is found tomorrow. Which scenes need review? Leave the manuscript alone. |
| A correction | Show me the exact change before applying it. Keep the previous revision. |

Save the latest project JSON after each accepted change. Attach it in a new conversation to resume. A ZIP of the plugin contains the tools only. It cannot restore a lost project.

## How changes work

1. The host interprets the request and maps story details to source passages. The writer can correct the interpretation.
2. A dependency index identifies recorded links. A missing link can hide an affected scene. Treat unknown scope as an open question.
3. Review a proposed change, check the effort estimate and decide whether to proceed. The score runs from 0 to 100 and measures estimated scope. It does not predict price or token counts.
4. Keep the original. Save approved changes as a new revision. To undo an edit, review the inverse change against the current project.

## Included resources

| Task | Guide |
|---|---|
| Premise and manuscript intake | [Start](skills/narrative-engine/references/start.md) |
| Project recovery and permission to draft | [Session](skills/narrative-engine/references/session.md) |
| Change proposals and decisions | [Author](skills/narrative-engine/references/author.md) |
| Timeline, causal replay and evidence | [Replay](skills/narrative-engine/references/replay.md) |
| Motivation, reader knowledge and deadlines | [Editorial review](skills/narrative-engine/references/editorial.md) |
| Scene budgets and manuscript review | [Short fiction](skills/narrative-engine/references/fiction.md) |
| Optional historical continuity profile | [Continuity](skills/narrative-engine/references/continuity.md) |
| Experimental indexed working copies | [Pipeline](skills/narrative-engine/references/pipeline.md) |

The [scripts](skills/narrative-engine/scripts/) implement the checks. The [assets](skills/narrative-engine/assets/) include a customizable short-fiction profile, localized messages and the icon. The [agent settings](skills/narrative-engine/agents/openai.yaml) describe how to present the skill.

## Requirements and limitations

Verified file workflows require Python 3 and Node.js 24 in the host environment. The packaged scripts use standard libraries. No separate API key, hosted backend or MCP server is required. Access and usage limits depend on the host. Clock detection covers selected Korean expressions and numeric times. Check historical claims and creative judgments independently. A structural check cannot establish that an interpretation is complete.

## Privacy and support

The plugin has no publisher-operated server or built-in telemetry. Your host processes the text and files you provide under its own policies. Projects can contain full source text and revision history. Keep them private. For help, open an issue with a minimal invented example and the version number. Do not attach a private manuscript, personal details or credentials.

## Package layout

The plugin archive contains root plugin.json and the complete skills/ directory. The reading guides at the repository root are for visitors. To reproduce the upload layout from a checkout, run this command at the root.

    git archive --format=zip --output=narrative-engine-0.1.2.zip HEAD plugin.json skills
