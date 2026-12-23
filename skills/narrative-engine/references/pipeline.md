# NE-2 working copy guide

Run from the package root with Python 3. Keep all files private. Use fresh paths. The author supplies a natural-language request. Translate it to one explicitly named symbol and value. If the request changes causality, ability, history or style, stop the literal route and use the existing impact and author review workflow.

1. Prepare input.json with project (unique working copy ID), objects (nine NE-2 plan tables), prose (one body per scene ID) and symbols. A sample symbols map is `{"prop:lace.color":{"value":"orange"}}`. Known fictional cast names are registered automatically when historical is explicitly false. Optional references are arrays of scene and kind objects for review-only dependencies. Check correspondence between the supplied plan and manuscript. Preserve source locks and never use this experimental route to change a protected source.
2. Run the first three commands below. Planning uses only the extracted index. Present before and after values, occurrence count, affected scenes, indirect review and scope Effort. Read the rendered changes and check every literal occurrence, including possible homonyms, grammatical particles and aliases. Show the exact draft and ask for approval.
3. Only after approval use the digest printed by preview and the actual approval words. The digest binds the candidate, not the user's identity. Save the new working copy. Regenerate its index file for the next edit. Preserve all earlier files.

    python3 scripts/pipeline.py init input.json --out r0.json
    python3 scripts/pipeline.py index r0.json --out index.json
    python3 scripts/pipeline.py plan index.json --symbol prop:lace.color --value purple --out plan.json
    python3 scripts/pipeline.py preview r0.json --proposal plan.json --out draft.json
    python3 scripts/pipeline.py apply r0.json --proposal draft.json --approved DIGEST --approval "AUTHOR WORDS" --out r1.json

The preview and apply stages verify hashes. Apply updates affected anchors and reuses unrelated offsets, checks new literal collisions, and rebuilds structural links. This remains an in-memory file workflow. It cannot certify semantic completeness, replace historical research or establish authorization by itself.

## Experimental module removal

Use scripts/semantic.py only on disposable copies with NE-2.4 trial bindings. Supply an optional module ID and alternatives containing intent, mechanism, tradeoff, origin and an available via module for archive access. Include additional scene IDs when a strategy needs new setup. Call propose(index, objects, module, option) per strategy. This operation uses structured data only. Compare targets, dependency paths and Effort with the author. Scores estimate review and full target length, not model billing.

After the author selects a strategy, supply drafts only for its exact targets to preview(index, objects, plan, prose, edits, limits). Show affected passages and the full plan. Apply only with the candidate digest and actual approval words. The trial intentionally invalidates the previous index and requires fresh premise review. Do not promote this output to canon. Structural checks do not validate literary intent. Check the active profile for required modules before acceptance.

## Continue a semantic branch

Use revision.py for a disposable semantic branch after module removal. Supply reviewed scene anchors as a JSON object keyed by scene ID. Each entry is a list of triples [symbol, kind, unique exact excerpt]. Register offstage references and protect setup and payoff. Keep the changed premise pending.

    python3 scripts/revision.py refresh branch.json anchors.json --limits limits.json --out working.json
    python3 scripts/pipeline.py index working.json --out index.json
    python3 scripts/revision.py plan index.json request.json --out plan.json
    python3 scripts/revision.py preview working.json plan.json --drafts drafts.json --limits limits.json --out candidate.json
    python3 scripts/revision.py apply working.json candidate.json --limits limits.json --token DIGEST --approval "AUTHOR WORDS" --out next.json

Translate the author's instruction to instruction, symbol and a nonempty preserve list of protected symbols. Until scope is reviewed, use only the index. Unknown dependencies need annotation. For each targeted scene supply body, intent, complete anchors and explicitly retired symbol IDs. Present the proposed change and relevant passages before accepting real approval. Repeat from index extraction after each apply. Retain the parent file. The digest binds the exact candidate, not the identity of the approver. Check literary plausibility, chronology and the revised profile separately. This path checks declared references, state replay, scene lengths and preservation. It cannot establish semantic completeness.
