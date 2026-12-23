# SF02 continuity and reader acceptance

This optional legacy profile is only for a matching user-supplied project. Follow the [fiction workflow](fiction.md) with explicit profile selection at every stage.

    python3 scripts/fiction.py --profile profile.json --preflight --project plan.json

Use NE-1 world.research. Retain the experiment, proof and period equipment records. Set forks to an empty list. Invent personal consequences only in historical gaps. Never silently revise locked dates, deaths, publications or attitudes. Keep the fictional premise separate from the source record. A new timeline requires separate authorization.

## Character and access

- before.year is 2030 and after.year is 1905. Distinguish calendar displacement from lived years. Record fan.transition and transitionStatus. Leave the latter unresolved until the author confirms the mechanism. Record ages separately and check biological plausibility against that mechanism manually.
- fan has youngAdult true, training enthusiast, formalScience false, implants [core, physics], purchase savings, private true, externalPower false and favorite as a cast ID. Core is ubiquitous in fictional 2030. Physics is optional and paid. Do not assume an expert medical or manufacturing implant. Access without external charging is a fictional premise.
- Record module on each Archive claim. Use depth derivation for personal mathematical understanding and learnedAt for its prior learning scene. Familiarity with a name is insufficient. Cite the early Physics claim in uses and verify independently. Preserve the fan's own curiosity and decisions.
- Track desired encounters separately from attended scenes. A wish, a name in dialogue or a letter does not place a person in a room.

## Evidence windows

All dates use YYYY-MM-DD. Each record field points to an immutable source containing a bibliographic locator, supporting passage and scope. Never fabricate precision. Use only defensible windows and mark gaps unresolved.

- Under history.people map each historical cast ID to born, died, record, places and positions. Mark other supporting cast historical false. Each place includes start, end, place, available and record. Each position includes start, end, work, stance and record. Bounds are inclusive. Use supports, opposes, reserved or undecided only with evidence. A missing position is unknown. Split positions on substantive changes, including reversals.
- Each scene has date, year, place and actors physically present. Set encounters by actor to fictional-gap or documented. The latter needs meetingRecords by actor with record. Do not infer that two people met merely because they lived in one city.
- Map history.works IDs to submitted and/or published dates and record. For each attributed view add a history.statements entry with scene, actor, work, stance, access date, route and record. Public access requires publication and evidence of awareness. Private and author routes require privateEvidence with record. Use distinct work IDs for revisions or different claims. Date letters, talks and offprints separately from journal publication.
- Check travel, exact quotations, source quality, omissions and references in actual prose manually. The checker compares declared data only. It cannot infer who read a paper or validate claims against external archives.

## Reader gate

Require evidence from both opening scenes for R12. Ask an independent reader what changed, which advantage required Physics, and what the fan decided personally. Record feedback separately against the manuscript hash. A review-recorded status never grants reader acceptance.
