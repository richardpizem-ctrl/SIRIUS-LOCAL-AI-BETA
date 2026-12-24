# BETA: learned relation queries (SK/EN)

- Baseline #106: 16/16 source-to-target relations persisted after mocked consented Envoy acquisition and restart; 10/16 panel replies included audited evidence.
- Explicit content, input-use and group queries now share the Inspector -> Analyst -> Auditor path. “What X uses”, “what uses X”, and “what X is used for” are distinct. Ambiguous Slovak prefix questions use an evidenced outgoing direction only when no competing incoming edge exists; otherwise request clarification. An explicit reverse question or resolved inflected object retrieves incoming edges. Inflected objects are never promoted to subjects. A real copied graph exposed why sole incoming evidence must not stand in for a missing outgoing fact (páka). Generic direct group membership is not a transitive subclass rule.
- The Auditor independently checks claim endpoint, predicate, traceable origin, negative variants and Anti-Graph denials; unknown or pending edges do not become facts. No new facts, remote calls, or dependencies are introduced. A separately sourced composition field may answer content questions only in the absence of typed rows; it cannot bypass a contradiction.
- 384 held-out panel question subcases (48 new synthetic subjects in SK/EN), including reverse direction and natural paraphrases; additional conflict, missing-data, no-source, pending, follow-up, and consent/restart tests. Fixtures are synthetic, not new real-world knowledge. Native source and proof IDs remain visible.
- Actual deployment remains separate and requires the merged PR, successful CI and Richard's instruction.

## Final local verification

- 518/518 regressions and 11/11 nested acceptance checks passed, including the actual localhost HTTP panel with six targeted questions per startup (12 checks over two starts).
- All six focused tests, including 384 new bilingual subcases, passed. Independent original corpus: 16/16 audited answers before and after restart, no additional Envoy calls.
- Read-only probes of a copied real graph confirmed sourced air composition in SK and EN and prevented the inverse lever answer from replacing a missing forward use. Remaining ambiguities and missing facts are not treated as incorrect edges or filled by fabricated facts.
