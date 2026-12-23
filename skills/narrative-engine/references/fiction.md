# Short fiction production

For a collected run with manifest.json and nine object tables, use `python3 -B scripts/ne2.py RUN_FOLDER SCENE_ID [SCENE_ID ...]` for read-only plan queries. Label the output revision zero. Do not infer revised prose or author acceptance from it.
Use the author's language. Report only actions actually executed. Disclose any manual evidence checks. Use the current conversation for writing and a separate critique pass. Identify any shared model. Run Python 3 from the package root. Keep working files outside the package.

## Plan

Use assets/short-fiction.json as a template. Adjust scene count, ranges, requirements and audit criteria to the request. Use a new profile ID for custom work. Keep A08 for counts, A04 and A05 for sourced claims and A07 for opening and closing evidence when relevant. Keep the exact request and profile text in immutable project sources. Check that the supplied profile matches the stored text before each run. Preserve extra constraints from the request as additional R IDs. Use one project per work.

    python3 scripts/fiction.py --profile assets/short-fiction.json

The planner intersects the overall and scene limits, then divides the available length across scenes. Count Unicode code points including spaces and line feeds. Exclude the title and headings. Join verbatim LF scene bodies with two LF characters. No automatic trailing newline. Recount the exported file.

Before writing SF01, record both years, ages and occupations, the previous loss, access and failure rules, the rival's interests, and a single divergence. Keep documented facts with sources separate from inventions. Record each scene's goal, obstacle, decision, knowledge changes and causal links. Check available equipment and dates against sources. Flag uncertainty. Use the normal project approval process for changes. Keep the first draft revision.

## Research preflight

This optional path covers legacy five-scene historical profiles supplied by the writer. SF01 checks a single historical divergence. SF02 checks historical continuity and a specialist knowledge source as described in [continuity](continuity.md). Do not apply these presets to general work. For custom profiles perform a separate manual source review. Keep request, goals, setting, scene budgets, style, exclusions, revision scope and delivery instructions.

Run the following with the applicable user-supplied profile. Resolve or disclose every researchIssues entry. Exit 2 indicates blockers.

    python3 scripts/fiction.py --profile profile.json --preflight --project plan.json

- In world.research record hero and rival cast IDs, their stakes, loss, limits, and both lives. Allow a one-year birthday offset. Provide world_time_order or numeric scene times, plus integer scene years.
- Link the documented baseline and equipment availability to immutable source keys via record. Store publication details, excerpts and locators. Put only fictional actions and outcomes in the fork. Record one final divergence.
- Connect hypothesis, failure, correction and verification scenes with explicit or approved REQUIRES edges. Record controls, objection, cause and result. Record preliminary testing separately from the final demonstration.
- Give each claim an origin and record. Archive claims stay tentative and private. For decisive uses list claim, actor, scene and independent proof ID. The proof must test that claim and precede the decision. Use separate scenes for acquisition, check and reliance. This conservative check cannot resolve within-scene timing.
- Check every important use against the prose manually. The script checks declared dependencies and cited record presence. It cannot discover omitted uses, establish truth, authenticate a citation or prove that a real person would act as written. A changed premise such as removing Archive requires a separately versioned profile and a new review.

## Audit

    python3 scripts/fiction.py --project draft.json --out scan

Always pass the same --profile for a custom work. Exit 2 with an audit file means incomplete or blocked. Invalid inputs fail separately. Use a fresh directory each time. Read scan/audit.json and the actual manuscript. S01 onward correspond to reading order. Review every R, S and A item except automatic A08. Inspect repeatedLines (exact lines of 20 or more characters) and distinguish intentional callbacks from redundancy. Review semantic repetition separately. Compare the first and last scenes and inspect every character's access to evidence.

Copy binding from the scan into review.json. Populate items keyed by the pending IDs. Example row for an unresolved question:

    {"result":"unknown","reason":"Primary record unavailable","evidence":[]}

For pass or issue, provide a reason and evidence entries with scene (actual project ID for that scene) and quote (exact excerpt). A07 pass requires both ends. A04 and A05 passes require sources as a list of nonempty source citations. Verify sources manually. Never manufacture evidence to clear a check.

    python3 scripts/fiction.py --project draft.json --review review.json --out reviewed

## Revise and verify

Keep the initial audit. For each issue, identify the cause and affected IDs. Prefer changing an experiment, objection, decision or consequence when the defect is structural. Preview and obtain approval under the normal change workflow. Perform one scoped revision for SF01. Re-scan and review the revised manuscript from scratch. Example for draft revision 1 and selected scene C:

    python3 scripts/fiction.py --project revised.json --draft 1 --selected C --review final-review.json --out final

The diff compares endpoint prose within the same history. Check approval context, intermediate revisions, unresolved project flags and unchanged constraints separately. A review-recorded result only confirms recorded checks. It cannot prove quality, reviewer independence, factual accuracy or completion of the revision cycle. Report outstanding issues even when export succeeds. Keep project JSON, both audits and diff available. For SF01 report title, measured length, actual manuscript link, key fixes and unresolved issues. Never pass a synthetic test off as a finished work.

## Indexed previews

Use `python3 -B scripts/dependencies.py INDEX.json actor:E` with a matching NE-2.index.1 file. Check the project, run, revision and source digests against the selected compilation before trusting a cached result. Use scene:c for a changed outcome, label:c for metadata, module:physics for usage or world:year for an era. Queries return a review scope only. Unknown symbols require extraction. Partial coverage cannot certify absence. Never send the entire manuscript to a model for an indexed lookup. Refresh missing evidence at compilation time and keep the original index version.
