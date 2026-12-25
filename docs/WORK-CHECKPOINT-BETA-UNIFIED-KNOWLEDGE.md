# BETA: general-purpose knowledge pipeline, point 1 of 5

Base: merged PR #114 (`f2cf9cbd6e45ce9ffc69340bed4c90907e0f0cd1`). Richard requested five individually tested PRs, no desktop changes before he merges, with a consolidated email after all five. No entity-specific answer patches.

## Baseline
28 questions (14 SK + 14 EN) from the real field trials on private copies of the saved graph, with network denied: 2 supported audited conclusions (cube versus square), 26 evidence gaps. Examples: spider/insect and ice/water information already occurs in separate reference providers; whale/bat/brass are not exact SK main-graph entities. Gaps are not automatically false.

## Point 1: common local inventory
`inspektor_general.knowledge_index` is read-only and records original subject, predicate, value, layer, exact provenance, polarity, and scope. Adapters cover KG, classification, geometry, periodic table, comparison profiles, aspect supplements, documented names, structured references, material presence and qualified planet Earth. `aspect_view` replaces the existing supplement reader without changing its precedence or output. A common index can expose more than 64 records but later proof selection must remain bounded. Facts are candidates, not an audit verdict. Missing source is retained but marked untraceable. No automatic global alias, cross-language mixing, implicit identity or negative from absence. Known scoped count supplement aliases bind only to reviewed taxon names; documented alternate names remain aspect-scoped. No network, writes, graph copy publication or new dependency.

## Tests
All 118 element records in SK and EN, all classification and geometry labels/aliases, all comparative profiles, 240 newly introduced synthetic entities, direct/inverse inventory, immutability, restart snapshot refresh, source quality, ambiguous names, alias scope and existing aspect-view compatibility. Baseline polar-question answers remain unchanged in point 1; reasoning and Professor/Envoy integration follow in later PRs.

Full regression on initial index and unchanged routing: 548/548 methods, including 11/11 nested acceptance cases. Added the remaining structured/material/Earth adapters and repeated inventory and Windows source-preview checks on the final candidate.

Final candidate: 67/67 Windows source-preview, 49/49 grounded questions (including inventory tests), and 11/11 question-aspects tests (including the nested acceptance runner). Actual private graph snapshots: SK 1,760 / EN 1,391 inventory records, 1,059 traceable source records in total. Both private graph checksums unchanged. No private snapshots committed.
