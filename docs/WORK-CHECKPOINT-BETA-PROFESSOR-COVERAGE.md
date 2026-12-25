# BETA: complete bounded Professor candidate coverage (SK/EN)

Baseline: merged PR #108, `d7d892678d42639ecdd03f4e500cd5c2a68a02b7`. Two independent defects reproduced offline against deterministic bilingual fixtures:

1. The first occurrence of an assertion in the field order suppressed a later fully sourced copy. The same sentence in an unsourced summary and a valid definition resulted in zero links (SK and EN), while the sourced definition alone produced one link.
2. The extractor truncated each subject to its first 12 candidates; the 13th was never considered, even after its independently confirmed endpoint arrived and after restart. A 12-candidate control succeeded.

The extractor now retains distinct field/sentence/literal candidates from the existing bounded article fields, groups equivalent proposal hints, and considers complete-looking provenance first. The Auditor independently checks each alternative. A rejected or missing source cannot mask another valid one, and an earlier review entry is removed only after the same candidate is audited or already stored. Complete-looking provenance is not proof. Active opposing/conditional passages in other stored fields and explicit negative metadata are conservative review conflicts; inactive/quarantined passages do not become evidence. Anti-Graph, quarantine, exact source URL, identity, direction, status, cycle and rollback checks remain unchanged.

The idle batch still audits at most 12 candidates per subject and 16 subjects per pass. The per-subject continuation advances only after graph/queue handling succeeds. A changed text or confirmed identity invalidates the continuation and the current source is examined again. On restart persisted links are retained and the finite scan resumes from the beginning with a fresh cursor. No new entities are created; no network, SDK or new external authority. The bounded review list and its eight displayed records are diagnostics, not the set of all possible facts.

## Verification plans and results

- Original fixtures after the fix: the duplicate with valid source links in both languages; the unsourced-only control stays unlinked. The 13th candidate is extracted and eventually linked once its target is known; previous 12-candidate control is unchanged.
- New regression fixtures: 48 distinct subjects across SK/EN, eight source variants per subject (384 cases), source conflict, negative metadata, stale/invalid provenance, quarantine and Anti-Graph; durable graph reload. 12/13/25/37-candidate subjects in both languages; 36 long topics and 468 linked relationships with per-batch audit caps; export failure and changed source retry; 13 distinct sourced claims in real RuntimeCore panel answers after restart, with external network blocked.
- A read-only audit of a copied real desktop snapshot (SK 2022 entities / 836 edges; EN 1706 / 840) in separate disposable baseline and repaired data roots found 337 eligible SK/19 EN topics, 49 SK/0 EN proposal records, max 5 candidates for a real topic, and zero newly auditable links in either pass. The SK queue retains 47 review candidates; 0 EN. Neither of the two reproduced defects affected this particular snapshot. They are genuine general capability gaps proven by the controlled fixtures, not a claim that current user data contained those losses. No live graph changes.
- No deployment or publication until separately requested.

## Final verification

- Complete regression discovery: **527/527** passed on the final production code (including Windows source preview and 11/11 nested acceptance). Two additional focused tests were added while that run was underway: 12 withheld candidates with zero saves followed by a valid 13th, and a late endpoint independently acquired via mock-approved Envoy through the actual orchestrator idle entrypoint, both SK/EN. Final Professor suite: **43/43**, including both additional tests (529 distinct regression tests passed across the complete and focused runs). The restarted RuntimeCore answers contain all 13 claims and source excerpts with no extra lookup.
- Copied real snapshot rechecked on the final production code: unchanged 49/0 candidate records, 47/0 pending (SK: 43 copula review, 3 unresolved targets, 1 missing source), no new links. No artificially supplied relation.
- 495/495 manifest hashes, both repository public graphs unchanged and no live writes. Only five public files in candidate.
