# Editorial inspection for complete NE-1 manuscripts

Use this supplemental review for motivation, emotional cause, tension, reader disclosure and clock questions. Keep the canonical project and existing author workflow. A review never authorizes a rewrite. The host maps natural language to evidence. The scripts do not infer character psychology.

1. Check and view the latest project. Require complete prose and no pending scenes. Prepare an evidence JSON object with binding containing exactly project, revision and before from the view. Add worldOrder as a verified array of scene IDs when world.world_time_order is absent. Never assume disclosure order equals event order. Preserve the evidence file separately for rebuilding.
2. Add tables with exactly four objects named motivation, emotion, tension and reader. Each maps globally unique IDs to rows. Each row needs scene, actor (null allowed for reader), quote matching one unique verbatim span in that scene, and deps listing earlier row IDs. Add a short note explaining the inference. Record only supported links. Use an empty object for uncovered tables. A reader row needs type question, reveal or answer. An answer links its question. A motivation needs value. An emotion needs a linked cause. A tension deadline needs a later resolution row depending on it, or intentionalOpen. A decision row has decision true, offer pointing to a dependency, and stakes listing motivation values. Include the motives in deps. A priorAct should match an earlier action linked to the same actor.
3. Run from the package root with Python 3.

~~~sh
python3 -B scripts/editorial.py compile project.json evidence.json review.json
python3 -B scripts/editorial.py inspect review.json FINGERPRINT node:goal
python3 -B scripts/editorial.py inspect review.json FINGERPRINT node:deadline --hour 0
~~~

Use the actual fingerprint in the compile receipt and the mapped node ID. Retain the receipt with the project revision. Rebuild after any change to project or annotations. Only use the index for a matching pinned revision. Without access to the current project, label results as snapshot-only.

4. Explain affected chapters or scene units and uncertainty. Unit numbers start at one. Within a chapter scenes are joined by two line feeds. Clock offsets are zero-based Unicode positions with exclusive ends. The old hour is a 24-hour integer. The optional scan includes the previous hour, other matching clocks and direct fact consumers. It can over-select and miss implicit times. It covers selected Korean and numeric expressions. No English prose time parsing is promised.
5. Unknown scope means unresolved. Never interpret it as no impact. Ask for missing evidence or clarify ambiguous mappings. Distinguish review from rewrite. Use the normal author preview and approval path for any actual edit. Do not claim the graph covers all causal paths.
