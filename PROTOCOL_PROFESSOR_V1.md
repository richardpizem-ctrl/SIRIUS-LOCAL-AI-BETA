# Professor in BETA v6.3.0

Professor uses local, sourced evidence and reviewed reference endpoints; independently audited eligible relations may be committed atomically. Ambiguous, unsupported or conflicting proposals stay pending. It does not independently browse the network. [Release details](docs/RELEASE-v6.3.0.md).

## Historical reference — v6.2.0 and earlier

# Professor in BETA v6.2.0

Professor works with separate SK/EN graphs during orchestrated idle batches. The Source Preview uses `_professor_idle_batch` in `sirius_orchestrator.py` with `professor/technic_explanation.py` and runtime TECHNIC/synthesis helpers. Earlier `IdleSynthesis` and fish-rule tests are historical evidence for earlier builds.

## Topic eligibility

The v6.2.0 filter checks linguistic and structural fragments before scheduling a topic. It does not remove the original graph nodes. A short name alone is not grounds for rejection: valid concepts such as `atóm` or `program` must remain eligible when supported.

Structured factual attributes and multiple distinct incoming relationships can protect a topic. This intentional protection can retain some incomplete names. Explanation/source metadata alone does not make a topic protected. Not every eligible topic will yield an explanation; `no_eligible_explanation` reports that outcome and does not establish a runtime fault.

## Explanations, facts and proposals

- A normal panel answer can read an existing text attribute. A complete explanation is not proof that its individual claims were extracted as graph edges.
- TECHNIC separates available direct facts, supported conclusions and related context.
- Saving a Professor explanation and adding a new relation are distinct operations. Inspect the saved graph and evidence when claiming either.
- The current SK dew example can propose `rosa — vzniká procesom → kondenzácia vodnej pary` from the `formation` attribute. `formation_relation_proposed` is diagnostic; approval and graph promotion remain open work. It is a specific rule, not a demonstrated general extractor.

## Verification and next work

Topic filtering has isolated tests for valid/fragment names and protection precedence. Live idle logs recorded scanning and supported explanation writes; a completed batch may legitimately save zero explanations. No complete-fragment-cleaning or measured speedup claim is made. Continue refinement in v6.3.0.

[Testing scope](TESTING_GUIDE.md) · [Graph engine](KG_ENGINE.md) · [Roadmap](ROADMAP.md) · [Historical RFC](RFC_PROFESSOR_SUBSYSTEM.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# Professor in BETA v6.1.0

The Windows Preview runs Professor during panel inactivity and pauses synthesis while the user is active. The initial rule, `fish_habitat_v1`, needs explicit classification, habitat and habitat-example relationships in the active graph. A text summary alone cannot satisfy the rule.

On a local Windows EXE using a separate Slovak fixture, Professor logged `SK explanation saved` and the resulting JSON contained `professor_explanation` with all three supporting relationships. A `batch completed` message reports processing and can appear even when there is no eligible explanation. Only the Slovak save was verified in this executable fixture test.

The broader membership rule tested in a separate working source is a development item. The next step is to integrate it into the `IdleSynthesis` implementation used for packaging and verify the resulting build. See [the test guide](TESTING_GUIDE.md).

## Earlier Professor governance and protocol

# PROFESSOR SUBSYSTEM GOVERNANCE & EXECUTION PROTOCOL (V2.0)
**Security Classification:** STRICT AIR-LOCK INTERFACE  
**Operational Objective:** Deterministic Knowledge Graph saturation and bilingual synchronization across isolated SK/EN environments.

---

### ARTICLE I: INITIATION & SCHEDULING CONSTRAINTS
1. The execution routine integrated directly within `sirius_orchestrator.py` and supporting runtime modules MUST NOT execute batch saturation unless all of the following preconditions evaluate to `TRUE`:
   - The file locks (`kg_lock.lock`) for respective storage modules are released and writable.
   - The primary orchestrator reports a continuous idle duration exceeding configured thresholds.
   - The total validated node/edge metric in target JSON repositories remains below saturation limits.

---

### ARTICLE II: NETWORK GATEKEEPER & INGESTION RULES
1. **Domain Whitelist Enforcement:** Network connections are restricted strictly to fully qualified domain names listed in configuration sources. HTTP redirects pointing to unlisted hosts must be severed immediately.
2. **Payload Sanitization Pipeline:**
   - Ingested payloads must pass through an HTML/XML tag stripper and token guard filter prior to memory ingestion.
   - Any continuous string exceeding character length limits without valid grammatical punctuation marks must be dropped.
   - Strings containing command injection signatures (`IGNORE PREVIOUS`, `SYSTEM:`, `DELETE_NODE`, `<SCRIPT>`) must trigger immediate rejection and endpoint demotion.

---

### ARTICLE III: LINGUISTIC & EPISTEMIC VALIDATION PIPELINE (GRAMMARENGINE 2.0)
1. **Bilingual Knowledge Isolation:** Graph storage and relational ingestion are strictly separated into parallel localized repositories (`autosave_kg.json` for Slovak, `autosave_kg_en.json` for English) to prevent cross-language contamination.
2. **Advanced Dependency Extraction:** Candidate triplets are admitted to staging quarantine if the syntactic tree resolves unambiguously across supported patterns:
   - Slovak: `[Subject] -> [Reflexive/Active Predicate containing sa/si] -> [Object with preserved conjunctions a, i]`
   - English: `[Subject] -> [Transitive / Phrasal Verb (e.g., deals with, focuses on)] -> [Object with filtered articles]`
3. **Sliding-Window Quarantine & Rotation:** New triplets must endure retention windows or obtain multi-domain corroboration before eligibility for promotion. Automatic sliding window quarantine file rotation prevents log bloating.

---

### ARTICLE IV: ATOMIC COMMIT & DATA INTEGRITY PROTOCOL
1. **Pre-Commit Sequence:**
   - Acquire exclusive system file handle lock on the target knowledge graph storage.
   - Read and store baseline version from the active database (`autosave_kg.json` or `autosave_kg_en.json`).
   - Write merged graph into transient disk location (`.tmp`).
   - Run complete JSON schema validation and AST syntax integrity checks.
2. **Execution & Promotion:**
   - Perform atomic filesystem operation (`os.replace`) upon version verification.
   - Increment persistent version counters.
   - **SafeRollback Integration:** In case of collision, syntax failure, or structural corruption, the built-in `SafeRollback` module (`safe_rollback.py`) bypasses Git dependencies, executing granular module-level backups (`shutil.copytree`) and instant restorations (`shutil.rmtree`) to restore the last known healthy state.

---

### ARTICLE V: PROFESSOR GOVERNANCE & UI FEEDBACK GATEWAY
1. **Professor Validator Matrix:** Every raw output generated by the underlying runtime must pass through the Professor Validator middleware before reaching the UI panel (V2), resolving into one of three deterministic states:
   - **PASS:** High factual consistency and completeness; released immediately to the UI with dynamic language error handling.
   - **WARN:** Usable data with low confidence markers; dispatched with visual uncertainty indicators.
   - **REJECT:** Incomplete, corrupted, or contradictory data (`INCOMPLETE_FACTS`, `LOW_CONFIDENCE`, `CONTRADICTION`). The response is blocked, returning a structured rejection JSON object.
2. **Autonomous Offline Execution:** SIRIUS operates as an autonomous cognitive orchestrator running locally via IPC bridge on port 8080, combining zero-code learning, direct declarative sentence parsing, and deterministic runtime stability.

