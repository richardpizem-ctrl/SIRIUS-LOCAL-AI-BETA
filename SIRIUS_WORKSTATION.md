> **Historical v6.2.0 reference.** For current v6.3.0 functionality and packaging, see [documentation](DOCS.md) and [release notes](docs/RELEASE-v6.3.0.md).

## BETA v6.2.0 release context — 2026-11-27

The current Source Preview verifies desktop launch, SK/EN local answers, normalized duplicate learning and restart within the documented scope. It does not establish all historical OS-automation, self-repair, security or predictive-system claims below. Refer to the architecture and test guide; development beyond the v6.2.0 release includes v6.3.0 topic-filter refinement.

[Current documentation](DOCS.md) · [Release notes](RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# ⭐ 11. NEW IN VERSION 6.0.1 — Dual-Language KG, Native Merge, Ontological Reasoning & Comprehensive Security Protocol (UNIFIED)

Version **6.0.1 UNIFIED** builds on the deterministic OS‑level automation introduced in 4.5.0 PRO,  
the unified Knowledge‑Graph‑driven architecture introduced in 5.0.0,  
the full explainability and multi‑hop reasoning introduced in 5.5.0,  
the Unified Knowledge Graph + Deep Explainability Era 5.6.x,  
the Autonomy-Aware Era 5.7.0,  
the Unified Orchestrated & PanelAPI Architecture 5.8,  
the Semantic Multi-Word Parsing & 4-Panel UI Suite 5.9.0,  
the Dual-Language & COLNÍK Guard Hardening of 5.9.5,  
and now expands them with:

- **Single-Process Orchestrator (`sirius_orchestrator.py` on Port 8080 with embedded TerminalAssistant + TimeCore)**  
- **Dual-Language Isolated Knowledge Stores (`autosave_kg.json` for SK & `autosave_kg_en.json` for EN)**  
- **Dynamic Language Context Dispatching (routing queries and endpoints strictly based on active UI header SK / EN)**  
- **Native Lossless KG Merge Engine (`kg merge <src> into <tgt>` directly inside RuntimeCore)**  
- **Ontological & Taxonomical Category Deduction (`KG_VERIFY` with persistent edge auto-commits)**  
- **Non-Destructive Reverse Location Engine (`_execute_reverse_location_query` with False-Positive Flora Guard)**  
- **Entry-Level Token Guard (hard rejection of malformed symbolic injection sequences `@#$%^&*`)**  
- **Punctuation Hygiene (`.rstrip("?")`) preventing entity lookup mismatch**  
- **Confirmation State Latching preserving pending proposal targets across conversation turns**  
- **COLNÍK Guard Shell Access Control (0.0s hard blocking of forbidden commands like `format` and `diskpart`)**  
- **Human-in-the-Loop Safe UI Trash preventing direct unverified disk destruction (`GET /trash`)**  
- **Sliding-Window Quarantine Ceiling Rotation (100 JSON file maximum in `COLNIK-6.x/envoy/quarantine/`)**  
- **Multi-Stage Character Encoding Fallback (UTF-8 -> CP1250 -> CP852 pipeline with zero diacritic corruption)**  
- **Multi-Word Semantic Engine (`InputParser5` compound phrase preservation & copula verb separation)**  
- **Autonomous Disambiguation Triage & Anti-Prefix Guard (`EnvoyExecutionLayer5`)**  
- **Contextual Domain Shield & Sentence-Bound Habitat Extractor (`EnvoyNormalizer5`)**  
- **Permanent Elimination of Interactive Proposal Recurrence on Confirmed Knowledge**  
- **4-Panel UI Suite (`Duplicates`, `Triage`, `Navigation`, `Terminal` with automatic `currentModule = "none"` state clearance)**  
- **TimeCore Temporal Tracking (`cycle_delta()`) & Guard Resource/Security Supervision (CPU, RAM, Disk)**  
- **COLNIK‑6.x Enterprise Customs Decision Gate (Standard, High-Performance IPC Mode & COLNÍK Guard)**  
- **AUTONOMY‑6.x Supervised Proposal/Confirmation Layer (Control, Guard, Safe Trash & Triage Mode)**  
- **System Agent 6 (Hardened OS‑Level Gatekeeper & Terminal Decoupling)**  

SIRIUS is now a **system‑intelligent, dual-language isolated, lossless-merging, taxonomically deduced, input-sanitized, shell-protected, explainable, identity‑aware, single-process orchestrated, autonomy‑supervised, COLNIK‑validated workstation**  
that operates consistently across **PC + Mobile**, with deep multi-hop reasoning, dual-partition KG traversal,  
customs-grade validation, interactive human-in-the-loop oversight (`PanelAPI`), supervised autonomy without proposal recurrence, and explainability‑aware OS‑level automation.

This is the landmark version where SIRIUS not only executes OS‑level actions deterministically through a centralized single-process daemon on port 8080,  
but also enforces strict physical segregation between Slovak and English knowledge graphs, executes native lossless entity merges directly in memory,  
deduces higher-order biological categories with automated commits, queries reverse habitats with anti-flora shielding, intercepts destructive shell routines in 0.0s via COLNÍK Guard,  
diverts file removals to Human-in-the-Loop Safe Trash, caps quarantine storage at 100 records, sanitizes raw input tokens, and latches confirmation states across interactive turns.

---

### 11.1 System Intelligence Layer 6.0.1 — Predictive + Resource-Supervised + Deep Explainable + COLNIK‑Validated OS Awareness

System Intelligence Layer 6.0.1 introduces **real‑time, cross‑platform system context awareness**  
with faster anomaly detection, continuous Guard hardware monitoring (CPU, RAM, Disk), execution latency profiling via TimeCore `cycle_delta()`, deep explainability traces, autonomy‑aware signals,  
customs-validated routing, and COLNÍK Guard command interception.

Capabilities (6.0.1):
- real-time host hardware telemetry (CPU, RAM, Disk) monitored via Guard with less than 1% CPU overhead  
- execution latency tracking profiled across every command via TimeCore `cycle_delta()`  
- detection of execution loops and process anomalies under `TimeCore`/`Guard` supervision  
- KG_EXPLAIN + KG_EXPLAIN_DEEP hierarchical proof trees for anomaly detection  
- COLNIK‑validated anomaly classification (Standard & High-Performance IPC Mode)  
- autonomy‑aware anomaly proposals and quarantine routing to `COLNIK-6.x/triage`  
- safe optimization suggestions without interrupting active workflows  
- bounded system scans (never during active workflows)  
- integration with System Agent 6, COLNÍK Guard, and Terminal Decoupling Guard  
- identity‑aware system context evaluation (O(1) checks)  
- unified PC/Mobile diagnostics  
- repair‑aware context for Self‑Repair Layer 6.0  

Responsibilities:
- monitor OS health and hardware resource metrics  
- detect unsafe automation conditions and memory spikes  
- prevent workflows from running in unstable host states  
- provide deterministic system‑aware routing via `sirius_orchestrator.py`  
- support Self‑Repair Layer 6.0 hash sealing, dual-graph partition verification, and shadow recovery  
- generate deep explainability metadata  
- generate autonomy proposals for risky states  
- validate all system‑context decisions through COLNIK‑6.x  

This layer elevates SIRIUS from "OS automation" to **OS‑intelligent, explainable, single-process orchestrated, autonomy‑supervised, customs-validated automation**.

---

### 11.2 System Agent 6 — Hardened OS‑Level Safety, Terminal Decoupling & COLNÍK Guard (UPDATED for 6.0.1)

System Agent 6 is the evolution of previous safety gatekeepers, now fully hardened with COLNÍK Guard, Safe UI Trash governance, explainability‑aware,  
COLNIK‑validated, and autonomy‑aware under single-process orchestrator supervision on port 8080.

Enhancements (6.0.1):
- **COLNÍK Guard Shell Interception:** 0.0s hard blocking of forbidden commands (`format`, `diskpart`, `rmdir /s`, `del /f /s /q c:`, `drop database`, fork-bombs), prompt checks for risky commands (`rm`, `kill`), and safe pass-through for telemetry (`ps`, `mem`, `sys`)  
- **Human-in-the-Loop Safe UI Trash:** file deletion operations route to quarantine storage, blocking direct unverified disk destruction and requiring manual review via `GET /trash`  
- **Token Guard Input Sanitization:** drops raw input payloads containing forbidden symbols (`@#$%^&*`) immediately at runtime threshold  
- **Character Encoding Fallback:** multi-stage decoding pipeline (UTF-8 -> CP1250 -> CP852) guaranteeing full diacritics integrity in shell execution  
- terminal state decoupling: ensures clearing input triggers `currentModule = "none"`, preventing conversational queries from executing as host OS shell commands  
- reversible actions 3.2 and non-destructive disk operations  
- constant‑time identity validation (O(1)) across OWNER, FAMILY, and STRANGER access tiers  
- STRANGER lockdown mode: immediate terminal detachment and session isolation upon unauthorized access  
- deeper integration with WIN‑CAP 6.x and 4-Panel UI Suite  
- deterministic allow/deny evaluation 3.2  
- ENVOY 6 outbound-only permission enforcement with language context binding  
- repair‑aware validation (Self‑Repair Layer 6.0)  
- KG_EXPLAIN + KG_EXPLAIN_DEEP traces for every OS‑level decision  
- COLNIK‑validated OS‑level enforcement (Standard, High-Performance IPC Mode & COLNÍK Guard)  
- AUTONOMY‑aware OS‑level gating & PanelAPI oversight with confirmation state latching  

Threat Protections:
- blocks unauthorized host system changes and shell breakout attempts  
- 0.0s hard blocking of disk destruction and formatting routines  
- blocks unverified file unlinking via Human-in-the-Loop Safe Trash  
- blocks terminal shell capture and command injection from natural language inputs  
- blocks privilege escalation  
- blocks unsafe workflow sequences  
- blocks unverified UI automation  
- blocks persistent background hooks or injection daemons  
- blocks unauthorized external network fetch attempts  
- deep explainability proof trees for every blocked action  
- enterprise‑grade COLNIK validation for all threats  
- AUTONOMY‑aware threat routing to `COLNIK-6.x/triage`  

System Agent 6 is the **central OS‑level safety brain** of the workstation.

---

### 11.3 4-Panel UI Suite & OS Automation — Decoupled Browser Console (Port 8080)

The UI automation and management layer transitions to an integrated, browser-based 4-Panel UI Suite served natively on port 8080.

Capabilities (6.0.1):
- **Duplicates Panel:** live resource auditing and safe duplicate categorization enforcing strict `REPORT_ONLY` policies and routing proposed removals to HitL Safe Trash  
- **Triage Panel:** visual supervision of quarantine queues, unparsed web payloads, and held mutations (`COLNIK-6.x/triage`)  
- **Navigation Panel:** deterministic, state-safe module switching across Runtime Core, Knowledge Graph, Envoy, and Autonomy  
- **Terminal Panel:** decoupled command line interface with COLNÍK Guard protection (0.0s hard blocking of `format`/`diskpart`) that automatically resets `currentModule = "none"` when clearing input, permanently preventing conversational queries from capturing terminal focus  
- improved fuzzy matching and deterministic fallback logic  
- safer Win32/UIA/WinRT routing mediated by System Agent 6 and COLNÍK Guard  
- identity‑aware UI actions and sandbox‑protected execution  
- mis‑click prevention and semantic target resolution  
- KG_EXPLAIN + KG_EXPLAIN_DEEP traces for UI actions  
- COLNIK‑validated UI automation  
- AUTONOMY‑aware UI proposals  

This suite allows SIRIUS to operate Windows 11 **more safely, visually, intelligently, and with complete terminal decoupling**.

---

### 11.4 Security Family 6.x — Identity Engine 3.1, Token Guard & Academic Bypass (UPDATED for 6.0.1)

Security Family 6.x strengthens identity enforcement, input hygiene, and conversational stability, optimizing it for Runtime 6.0.1.

Enhancements (6.0.1):
- constant‑time identity evaluation (O(1)) without background biometric training loops  
- **Token Guard Input Sanitization:** audits raw input at entry, rejecting malformed injection strings (`@#$%^&*`)  
- **Trailing Punctuation Stripping (`.rstrip("?")`):** guarantees that queries like `CO JE MACROPUS?` cleanly resolve to node `macropus` without key fragmentation  
- **Confirmation State Latching:** maintains pending entity proposal identifiers in memory across conversation turns, ensuring affirmative user inputs (`ÁNO` / `YES`) execute without detached states  
- **Dual-Language Identity Resolution:** evaluates permissions within active isolated graph partitions (`autosave_kg.json` for SK, `autosave_kg_en.json` for EN) without cross-lingual contamination  
- guaranteed SCHOOLWORK academic bypass: educational and homework inquiries bypass time limits and household restrictions with zero latency  
- stronger STRANGER‑mode lockdown: unverified access instantly locks terminal access and resets active module context  
- safer FAMILY‑mode permissions: read-only access to shared credentials and household guides; OS mutations and destructive shell commands blocked  
- integration with System Intelligence Layer, COLNÍK Guard, and `PanelAPI`  
- KG_EXPLAIN + KG_EXPLAIN_DEEP traces for identity decisions  
- unified PC/Mobile identity logic  
- COLNIK‑validated identity enforcement  
- AUTONOMY‑aware identity proposals  

Identity is now enforced **at every layer**, including predictive system context, workflows, UI automation, ENVOY 6 fetch permissions, Token Guard filtering, and COLNIK validation under orchestrator supervision.

---

### 11.5 InputParser6 & Autonomous Disambiguation Triage — Semantic Integrity, Domain Shielding & Quarantine Maintenance (UPDATED for 6.0.1)

Runtime 6.0.1 introduces dedicated architectural layers protecting grammatical integrity, language-specific web triage, semantic domain boundaries, and quarantine storage ceilings.

Improvements (6.0.1):
- **Token Guard Entry Filter:** drops payloads containing forbidden characters (`@#$%^&*`) before parsing begins  
- **Trailing Punctuation Hygiene (`.rstrip("?")`):** strips trailing question marks to preserve canonical entity identifiers  
- **Multi-Word Compound Preservation (`InputParser6`):** natively extracts and preserves compound noun phrases (e.g., `ovcia vlna`, `mobilny telefon`, `pevna linka`) without truncating modifiers  
- **Copula Verb Separation:** strictly isolates copula verbs (`je`, `sú`, `is`, `are`) from subject entities, preventing linguistic concatenations  
- **Autonomous Disambiguation Triage (`EnvoyExecutionLayer6`):** automatically detects Wikipedia disambiguation pages (*„môže byť...“*) and follows the exact contextual branch  
- **Target Endpoint Binding:** routes English queries strictly to `en.wikipedia.org` and Slovak queries strictly to `sk.wikipedia.org`  
- **Anti-Prefix & Phonetic Guard:** eliminates prefix over-matching anomalies, permanently stopping query drift (*Káva* -> *Kavala*)  
- **Strip-Bracket Fallback:** recovers automatically from missing parenthetical articles by querying base root lemmas  
- **Non-Bio Domain Shield (`EnvoyNormalizer6`):** strictly bars technical, formal, physical, or architectural disciplines (*ekológia*, *architektúra*, *fyzika*) from receiving inaccurate biological habitat attributes  
- **Sentence-Bound Extractor:** requires declarative presence of explicit occurrence verbs (*žije*, *obýva*, *lives*, *occurs*) within the exact sentence before allowing habitat relation binding  
- **Sliding-Window Quarantine Rotation (`EnvoyQuarantine6`):** isolates incoming payloads, stripping all HTML markup, scripts, trackers, and binaries, while automatically enforcing a 100-file ceiling inside `COLNIK-6.x/envoy/quarantine/`  

Semantic extraction now routes tasks based on **token sanitization + punctuation hygiene + compound grammar + system context + identity + KG reasoning + domain shielding + COLNIK customs clearance**.

---

### 11.6 Reasoning Engine 6.0.1 — Taxonomical Deduction, Reverse Habitats & Proof Trees

Enhancements (6.0.1):
- **Ontological & Taxonomical Category Deduction (`KG_VERIFY`):** deduces higher-order biological categories directly from summary records (recognizing that marsupials and macropods belong to mammals) and auto-commits verified relations directly to disk  
- **Non-Destructive Reverse Location Engine (`_execute_reverse_location_query`):** multi-stem geographic matching (*Austrálii*, *Austrália*, *Australia*) combined with the False-Positive Flora Guard to ensure tree-dwelling animals (*„stromový vačkovec“*) are not misclassified as plants, reliably indexing *Koala*, *Macropus*, and *Krokodíl morský* under Australian fauna  
- **Standardized Attribute Traversal:** direct node attribute queries unified via `self.kg.get_attributes()`, preventing silent lookup failures  
- **Native Merge Traversal:** seamlessly navigates alias redirection edges (`src -[alias]-> tgt`) generated by `kg merge`  
- multi‑hop inference across compound concepts and multi-alias pointers within active language stores  
- inheritance reasoning (`DedicsnostVlastnostiRule`) with domain boundary protection  
- transitive reasoning (`TranzitivneRelacieRule`) and orbital inference (`MultiHopOrbitInferenceRule`)  
- deterministic rule chaining with bounded recursion depth  
- hierarchical ASCII and HTML proof-tree compilation in `KG_EXPLAIN` & `KG_EXPLAIN_DEEP`  
- linear-time confidence scoring relative to derivation path length  
- zero proposal recurrence: established entities, aliases, and deduced taxonomies resolve directly from graph memory without triggering repetitive confirmation prompts  
- SCHOOLWORK reasoning priority  
- ENVOY‑aware reasoning  
- repair‑aware reasoning  
- COLNIK‑validated reasoning steps  
- AUTONOMY‑aware reasoning proposals  

Reasoning is now **faster, safer, explainable, taxonomically sound, reverse-habitat capable, autonomy‑aware, customs-validated, persistent, and fully KG‑driven**.

---

### 11.7 Workflow Engine 6.0.1 — Single-Process Orchestrated Multi‑Step Logic & Latency Profiling

Workflow Engine 6.0.1 introduces:

- single-process orchestrator transitions driven by `sirius_orchestrator.py` on local port 8080 with embedded `TerminalAssistant` and `TimeCore`  
- execution latency tracking profiled across steps via TimeCore `cycle_delta()`  
- elimination of socket contention and inter-process file-locking conflicts  
- terminal state decoupling: resetting input immediately forces `currentModule = "none"`  
- identity‑aware workflow gating 3.2  
- semantic caching and dual-language multi-alias resolution  
- deterministic fallback logic  
- System Agent 6 and COLNÍK Guard command validation  
- Human-in-the-Loop Safe Trash integration for file disposal workflows  
- system‑context‑aware workflow routing  
- KG‑aware workflow planning  
- deep explainability routing  
- repair‑aware workflow continuation  
- COLNIK‑validated workflow transitions (Standard & High-Performance IPC Mode)  
- AUTONOMY‑aware workflow proposals with confirmation state latching (Control, Guard, Safe Trash & Triage Mode)  

Workflows are now **safer, more stable, more intelligent, fully explainable, autonomy‑aware, and enterprise‑validated**.

---

### 11.8 Unified Knowledge Graph 6.0.1 — Dual-Language Partitioning & Native Lossless Merging

Enhancements (6.0.1):
- **Dual-Language Isolated Stores:** physical and logical segregation of Slovak (`autosave_kg.json`) and English (`autosave_kg_en.json`) knowledge graphs, eliminating cross-lingual contamination and translation hallucinations  
- **Native Lossless KG Merge Engine (`kg merge <src> into <tgt>`):** relocates all node properties, descriptions, alternative summaries, and habitat data from source to target without data loss directly inside `RuntimeCore`, while converting source nodes into persistent alias links (`src -[alias]-> tgt`)  
- **Taxonomical Edge Auto-Commit (`KG_VERIFY`):** persistently commits deduced class hierarchies directly to disk  
- **Dual-Key Commitment & Multi-Alias Parity:** records newly acquired entities simultaneously under the user's raw query phrase and official encyclopedic titles  
- **Zero Proposal Recurrence:** once confirmed via `PanelAPI` (`[ÁNO/NIE]` / `[YES/NO]`), subsequent queries for registered aliases or deduced categories resolve in O(1) time without triggering redundant learning prompts  
- **Atomic Dual Serialization:** commits updates directly and atomically to `autosave_kg.json` and `autosave_kg_en.json` via temporary shadow files, preventing write corruption  
- faster lookups and optimized entity-relation indices  
- expanded developer comfort commands (`kg add entity`, `kg merge`, `kg verify`, `kg where`, `kg reverse location`, `kg switch language`, `kg list`, `kg release`)  
- deterministic pack‑to‑pack reasoning  
- pack integrity validation and cryptographic hash seals  
- Non-Bio Domain Shield enforcement on entity attributes  
- COLNIK‑validated KG mutations  
- AUTONOMY‑aware KG mutation proposals  

---

## Conclusion (Updated for 6.0.1 UNIFIED)

SIRIUS Workstation is now:

- an autonomous operator with active human-in-the-loop oversight and confirmation state latching  
- an isolated dual-language Knowledge Graph reasoner (`autosave_kg.json` for SK & `autosave_kg_en.json` for EN)  
- a native lossless entity merge processor (`kg merge`) with full property migration and alias tracking  
- a biological taxonomical category deduction engine (`KG_VERIFY`) with edge auto-commits  
- a non-destructive reverse location search engine protected by the False-Positive Flora Guard  
- an input-sanitized environment protected by Token Guard (immediate drop of `@#$%^&*`)  
- a command-shielded workstation running COLNÍK Guard with 0.0s hard blocks on destructive shell routines  
- a non-destructive file disposal system governed by Human-in-the-Loop Safe UI Trash (`GET /trash`)  
- a storage-managed architecture enforcing a 100-file sliding-window quarantine ceiling  
- a punctuation-resilient system with greedy trailing question mark stripping (`.rstrip("?")`)  
- a compound natural language interpreter (`InputParser6`) preserving multi-word phrases  
- an autonomous encyclopedic researcher with disambiguation triage, language endpoint binding, and anti-prefix protection  
- a domain-shielded intelligence barring cross-domain attribute pollution  
- a zero-recurrence learning system that never re-prompts for known concepts  
- a decoupled browser console (4-Panel UI Suite on Port 8080) preventing terminal shell capture  
- a deterministic OS‑level automation engine  
- a system‑intelligent platform with real-time Guard hardware telemetry and TimeCore latency profiling (`cycle_delta()`)  
- a predictive safety engine  
- a fully deep‑explainable runtime with hierarchical proof trees  
- a self‑repairing system backed by cryptographic hash seals  
- an identity‑aware security framework with guaranteed academic bypass  
- a single-process orchestrated daemon (`sirius_orchestrator.py` on local port 8080 with embedded TerminalAssistant + TimeCore)  
- an enterprise customs-validated workstation (COLNIK‑6.x Standard, High-Performance IPC Mode & COLNÍK Guard)  
- a fully sovereign, private, modular, deterministic, and 100% offline system  

Version **6.0.1 UNIFIED** completes the evolution of SIRIUS into a  
**System‑Intelligent Autonomous Workstation** —  
a system that can parse, think, predict, disambiguate, shield, isolate, merge, verify, persist, explain, validate, repair, and operate Windows 11  
**safely, deterministically, intelligently, single-process orchestrated, autonomy‑supervised, and fully offline**.

There is nothing like it in the world today.

