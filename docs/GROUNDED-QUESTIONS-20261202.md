# Grounded follow-up questions — test implementation, 2026-12-02

## Trigger and behavior

Richard reported `Prečo vznikajú sopky?` returning `Sopky alias: sopka.`
The screenshot is evidence of incorrect output, not proof of its exact code path.
On main 6ae80c3, InputParser5 classifies this question as `kg.relations`
with relation `vznikaju`; English `Why do volcanoes form?` similarly becomes
relation `do`. In the synthetic real-runtime baseline this led to an ENVOY
proposal, rather than a causal answer. The screenshot's exact alias output
has **not** been reproduced from the GitHub snapshot.

The Inspector now preserves the question kind and formation aspect before
legacy dispatch, resolves all alias branches using TECHNIC, and selects
only separately labelled causal/process evidence. Definitions still use
existing dispatch. Unrecognised WHY predicates request clarification.
`A prečo?` / `why` use the topic and aspect from the same session, channel
and language. Missing follow-up evidence no longer appends the previous
answer. No web request, knowledge insertion or graph mutation is introduced.

## Data contract and limits

- Formation causes: attributes `formation_causes`, `priciny_vzniku` (also
  accented spelling); outgoing relations `vzniká v dôsledku`,
  `vzniká pretože`, `is formed because of`.
- Formation process: attributes `formation`, `formation_process`, `vznik`,
  `proces_vzniku`; relations `vzniká procesom`, `forms through`,
  `formation process`.
- Generic topic cause: `cause`, `causes`, `reason`, `pricina`, `priciny`;
  relations `má príčinu`, `is caused by`, `caused by`.
- Keep source metadata on the entity/edge. Unknown provenance is displayed
  explicitly, never invented. This is stored evidence, not truth validation.
- Only supported phrasings are implemented. This is not general language
  understanding or free-text causal extraction. Arbitrary inflections need
  graph aliases; no volcano-specific knowledge or suffix guessing was added.
- The cause of an eruption and the cause of formation are different questions;
  unsupported predicates cannot silently reuse formation data.
- No production knowledge about volcanoes was added. A graph with only a
  definition/process must report a missing cause. New facts still require
  the existing approved learning/import workflow.

## Repair register

| File | Problem | Change | Verified / remaining |
| --- | --- | --- | --- |
| inspektor_general/controller.py | WHY fell through to legacy; follow-ups could replay prior text | Route supported questions with aspect; remove prior-text fallback | Synthetic inspector and real RuntimeCore exercised; desktop EXE pending |
| inspektor_general/question_answering.py | Names and evidence need intent-aware selection | Read-only alias resolution and explicit cause/process contracts | SK/EN, ambiguous/cyclic aliases, multiword topics, missing evidence, sources, isolation and no network/mutation tested |
| MANIFEST-SHA256.json | New source module must reach disposable source/packaging copies | Add module and update controller hash | Manifest and fresh-source start/restart pass |
| tests/test_grounded_questions.py | No regression for this question sequence | Ten tests including disposable real runtime | Pass locally; Windows CI pending |
| .github/workflows/source-preview.yml | New regression must run on Windows | Add grounded question tests to existing 3.10/3.12 matrix | Configured; CI pending |

Validation: `python -m unittest discover -s tests -v`: **65 tests passed**
on the Linux test checkout, including ten new question tests, source startup
and restart, consent and exchange regressions. Network is blocked during
the new question tests. Fixture text is synthetic and is not production KG.
No change has been deployed to Richard's Windows desktop BETA or GAMA.
