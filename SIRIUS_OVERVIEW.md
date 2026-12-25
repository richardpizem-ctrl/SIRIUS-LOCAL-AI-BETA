> **Historical v6.2.0 reference.** For current v6.3.0 functionality and packaging, see [documentation](DOCS.md) and [release notes](docs/RELEASE-v6.3.0.md).

## BETA v6.2.0 release context — 2026-11-27

v6.2.0 is an offline-first symbolic Windows Source Preview with separate SK/EN graphs, local explanations and user-confirmed learning. Optional ENVOY retrieval needs network access and approval. The corrected launcher requires a local Python environment; port 18787 connects the desktop panel to the orchestrator. The broader workstation capabilities below are historical design scope, not a list of newly validated v6.2.0 features.

[Current documentation](DOCS.md) · [Release notes](RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# 🌌 SIRIUS LOCAL AI — Unified Autonomous Workstation Overview  
**Status:** ✔ Active (Enhanced)  
**Version:** 6.0.1 UNIFIED  
**Architecture:** Modular, Deterministic, Explainable, Single-Process Orchestrated, Dual-Language KG, Native Lossless Merge, COLNÍK Guard Hardened, HitL Safe Trash, Autonomy‑Supervised  
**Scope:** PC + Workstation Offline AI Operating Environment (Port 8080)  
**Author:** Richard Pizem  

---

## 🎯 Purpose  
SIRIUS Local AI is a fully offline, modular, deterministic autonomous workstation designed to operate Windows 11 and mobile environments safely, intelligently, and explainably.  
It combines symbolic multi-hop reasoning, an isolated dual-language Knowledge Graph schema (`autosave_kg.json` for SK, `autosave_kg_en.json` for EN), native in-memory entity consolidation (`kg merge`), ontological & taxonomical category deduction (`KG_VERIFY`), non-destructive reverse location reasoning with anti-flora protection, entry-level Token Guard sanitization, greedy trailing punctuation stripping (`.rstrip("?")`), compound noun phrase preservation (`InputParser5`), autonomous encyclopedic disambiguation triage (`EnvoyExecutionLayer5`), contextual domain shielding (`EnvoyNormalizer5`), a decoupled 4-Panel UI Suite, centralized execution via `sirius_orchestrator.py` on local port 8080 with embedded `TerminalAssistant` and `TimeCore`, COLNÍK Guard shell access control (0.0s hard blocks), Human-in-the-Loop Safe UI Trash (`GET /trash`), automated sliding-window quarantine rotation (100-file ceiling), interactive `PanelAPI` confirmation loops (`[ÁNO/NIE]` / `[YES/NO]`) with confirmation state latching, real-time hardware/security supervision via `TimeCore` (`cycle_delta()`) and `Guard`, supervised autonomy with zero proposal recurrence, and customs-grade enterprise validation (COLNIK‑6.x).

SIRIUS is built to **parse, think, deduce, merge, verify, disambiguate, shield, isolate, persist, explain, validate, repair, and execute** — with absolute zero cloud dependency.

---

## 🧩 Core Architecture  
SIRIUS is composed of tightly integrated, decoupled subsystems operating within a unified single-process daemon:

- **Single-Process Orchestrator (`sirius_orchestrator.py`)** — central execution daemon hosting HTTP/WebSocket IPC natively on port 8080 with embedded `TerminalAssistant` and `TimeCore`  
- **Dual-Language Isolated Knowledge Stores** — complete logical and physical partition between Slovak (`autosave_kg.json`) and English (`autosave_kg_en.json`) graphs with dynamic language context switching  
- **Native Lossless KG Merge Engine (`kg merge`)** — direct runtime consolidation relocating all properties, descriptions, and habitat records from source to target while generating directional alias edges (`src -[alias]-> tgt`)  
- **Ontological & Taxonomical Deduction (`KG_VERIFY`)** — context-aware classification recognizing biological sub-taxa (e.g., macropods/kangaroos committed under mammals) with persistent edge auto-commits  
- **Non-Destructive Reverse Location Engine** — multi-stem regional matching (*Austrálii*, *Austrália*, *Australia*) with False-Positive Flora Guard and standardized `get_attributes()` traversal  
- **Entry-Level Token Guard** — immediate input-level drop of malformed or dangerous symbolic injection sequences (`@#$%^&*`)  
- **COLNÍK Guard Shell Filter** — 0.0s hard blocking of forbidden commands (`format`, `diskpart`, `rmdir /s`, `del /f /s /q c:`, `drop database`), prompt checks for risky commands, and latency profiling via TimeCore `cycle_delta()`  
- **Human-in-the-Loop Safe UI Trash** — interceptor preventing unverified disk destruction by routing deletions into quarantine for manual review via `GET /trash`  
- **Sliding-Window Quarantine Rotator** — automatic maintenance enforcing a strict 100-file ceiling inside `COLNIK-6.x/envoy/quarantine/`  
- **Punctuation Hygiene & Confirmation State Latching** — greedy trailing punctuation stripping (`.rstrip("?")`) preventing token lookup mismatch, and turn-persistent confirmation latching for pending proposals  
- **Multi-Word Semantic Parser (`InputParser5`)** — extraction and preservation of compound noun phrases (`ovcia vlna`, `mobilny telefon`, `pevna linka`) and strict copula verb separation (`je`, `sú`, `is`, `are`)  
- **Autonomous ENVOY 6 & Disambiguation Triage** — encyclopedic disambiguation resolution, Anti-Prefix Guard, Strip-Bracket Fallback, and Non-Bio Domain Shield (`EnvoyNormalizer5`) bound to language endpoints (`sk.wikipedia.org` / `en.wikipedia.org`)  
- **PanelAPI & TimeCore/Guard** — interactive non-blocking `[ÁNO/NIE]` / `[YES/NO]` confirmation loops and real-time CPU, RAM, Disk hardware telemetry  
- **Zero Proposal Recurrence Engine** — permanent elimination of redundant learning proposals once entities, aliases, or taxonomical edges are committed  
- **ReasoningEngine 6.0.1** — deterministic multi‑hop symbolic inference, orbital jumps, property inheritance, and proof-tree generation  
- **COLNIK‑6.x Customs Decision Gate** — primitive ALLOW / DENY / TRIAGE customs validation across Standard, High-Performance IPC, and COLNÍK Guard modes  
- **AUTONOMY 6.x (Control, Guard, Safe Trash & Triage Mode)** — supervised proposal generation, hardware anomaly containment, and triage routing in `COLNIK-6.x/triage`  
- **EXECUTE 6.x** — deterministic mutation executor and atomic dual-disk committer  
- **4-Panel UI Suite (Port 8080)** — browser dashboard (`Duplicates`, `Triage`, `Navigation`, `Terminal`) with automatic module context reset (`currentModule = "none"`)  
- **Security Family 6.x & Identity Engine 3.1** — constant-time O(1) access tiers (OWNER / FAMILY / STRANGER) and academic bypass  
- **System Agent 6** — hardened OS‑level gatekeeper enforcing reversibility, terminal isolation, and COLNÍK Guard compliance  
- **Workflow Engine 6.0.1** — deterministic multi-step state machine with proof-tree dispatch  
- **Self‑Repair Layer 6.0** — SHA-256 cryptographic hash sealing, baseline shadow restoration, and dual-graph partition healing  

Each module is strictly bounded, fully inspectable, explainable, and validated through COLNIK‑6.x.

---

## 🧠 Intelligence Model  
SIRIUS operates on a hybrid symbolic intelligence framework:

### **Symbolic, Semantic & Dual-Language Intelligence**
- dual-language graph isolation eliminating cross-lingual pollution and bilingual hallucinations  
- native lossless entity merging (`kg merge <src> into <tgt>`) with zero property loss  
- contextual taxonomical deduction (`KG_VERIFY`) auto-committing sub-taxa relationships directly to disk  
- non-destructive reverse location reasoning protected by the False-Positive Flora Guard  
- compound noun phrase preservation without token mutilation (`InputParser5`)  
- greedy trailing punctuation stripping (`.rstrip("?")`) ensuring exact node lookups  
- Knowledge Graph multi-alias dual-key mapping  
- deterministic relation and property inheritance (`DedicsnostVlastnostiRule`)  
- transitive equivalence chaining (`TranzitivneRelacieRule`)  
- orbital category leaping (`MultiHopOrbitInferenceRule`)  
- automatic structural typing (`AutoTypeInferenceRule`)  

### **Autonomy & Supervisory Intelligence**
- supervised autonomy with active human-in-the-loop oversight  
- confirmation state latching preserving pending targets across interactive turns  
- zero proposal recurrence on stored concepts and deduced taxonomies  
- single-process orchestration loop (`sirius_orchestrator.py` on port 8080) with embedded `TerminalAssistant` and `TimeCore`  
- interactive human gating via `PanelAPI` (`[ÁNO/NIE]` / `[YES/NO]`)  
- autonomous Wikipedia disambiguation triage (*„môže byť...“*)  
- Anti-Prefix Guard eliminating semantic query drift (*Káva* -> *Kavala*)  
- safe fallback logic and terminal state release  

### **System, Security & Telemetry Intelligence**
- COLNÍK Guard shell command control with 0.0s hard blocks on destructive routines  
- Human-in-the-Loop Safe UI Trash for non-destructive file disposal (`GET /trash`)  
- Token Guard raw input sanitization dropping `@#$%^&*`  
- sliding-window quarantine rotation capping payloads at 100 JSON records  
- real-time host hardware auditing via Guard (CPU, RAM, Disk) with less than 1% overhead  
- latency profiling via TimeCore `cycle_delta()`  
- Non-Bio Domain Shield preventing false habitat properties on technical concepts  
- Sentence-Bound extractor requiring explicit occurrence verbs (*žije*, *obýva*, *lives*, *occurs*)  
- execution loop anomaly detection and automated throttling  
- quarantined containment in `COLNIK-6.x/triage`  

---

## 🔐 Safety & Customs Validation  
SIRIUS delivers verifiable enterprise safety:

- **COLNIK-6.x Customs Clearance:** all mutations, workflows, and shell invocations clear a primitive ALLOW / DENY / TRIAGE decision matrix  
- **COLNÍK Guard Shell Firewall:** 0.0s hard blocking of forbidden commands (`format`, `diskpart`, `rmdir /s`, etc.) before OS process creation  
- **Human-in-the-Loop Safe Trash:** file deletion operations are diverted into quarantine storage, requiring explicit user approval via `GET /trash`  
- **Token Guard Input Filter:** malformed injection characters (`@#$%^&*`) are dropped at runtime threshold  
- **AUTONOMY 6.x Supervision:** autonomous proposals mandate human confirmation for novel concepts, while suppressing recurrence for verified ones  
- **Terminal Input Decoupling:** clearing command input immediately resets `currentModule = "none"`, permanently preventing conversational queries from executing as host OS shell commands  
- **Reversibility Guarantee:** direct unverified disk deletions are barred; duplicate files enforce a strict `REPORT_ONLY` policy  
- **Identity Enforcement:** constant-time evaluation of OWNER, FAMILY, and STRANGER profiles, with guaranteed academic bypass for schoolwork  
- **Cryptographic Integrity:** continuous SHA-256 hash checks and shadow restoration via Self-Repair Layer 6.0  

---

## 🖥 4-Panel UI Suite & OS Automation (Port 8080)  
Accessible via browser on `http://127.0.0.1:8080`, the interface isolates management tasks into four dedicated panels:

- **Duplicates Panel:** Displays duplicate file status, monitors Guard hardware metrics, enforces non-destructive scanning, and routes removals to HitL Safe Trash.  
- **Triage Panel:** Real-time visual queue of all quarantined files, unparsed web payloads, and held mutations (`COLNIK-6.x/triage`).  
- **Navigation Panel:** Deterministic, state-safe switching across Runtime Core, Knowledge Graph, Envoy, and Autonomy modules.  
- **Terminal Panel:** Decoupled CLI console with automatic context clearance (`currentModule = "none"`), ensuring conversational text never captures host terminal focus, backed by COLNÍK Guard command validation.  

Host automation operations mediate through System Agent 6 with strict sandbox isolation and verified reversibility.

---

## 📚 Dual-Language Knowledge Graph  
The unified Knowledge Graph provides:

- strict physical and logical partition across `autosave_kg.json` (SK) and `autosave_kg_en.json` (EN)  
- native lossless entity merging (`kg merge`) with alias preservation and zero attribute loss  
- automated biological taxonomical deduction (`KG_VERIFY`) with edge auto-commits  
- non-destructive reverse location searching with False-Positive Flora Guard  
- compound entities and multi-word concepts natively indexed  
- dual-key alias mapping (colloquial query <-> formal encyclopedic title)  
- atomic persistence committed independently to dual storage backends  
- cycle-safe bounded traversal and pathfinding (`KG_RELATE`)  
- developer comfort commands (`kg add entity`, `kg merge`, `kg verify`, `kg where`, `kg reverse location`, `kg switch language`, `kg list`, `kg release`)  
- Non-Bio Domain Shielding preventing categorical ontological pollution  

---

## 🔍 Deep Explainability (XAI)  
Every deduction and system decision in SIRIUS is verifiable:

- `KG_EXPLAIN` direct relation and property justification  
- `KG_EXPLAIN_DEEP` hierarchical proof trees (rendered in ASCII and HTML)  
- rule derivation provenance and confidence scoring  
- autonomy proposal evidence trees  
- COLNIK customs validation audit trails  

Explainability is mandatory across all execution layers.

---

## ⚙ Deterministic Workflow Pipeline  
```text
User / Web UI / Shell Terminal (Port 8080)
  │
  ▼
Token Guard (Immediate drop of @#\$%^&*)
  │
  ▼
InputParser5 (.rstrip("?") trailing punctuation stripping & compound noun extraction)
  │
  ▼
Language Context Router (Binds to autosave_kg.json [SK] or autosave_kg_en.json [EN])
  │
  ▼
sirius_orchestrator.py (Single-Process Daemon on Port 8080 with TerminalAssistant & TimeCore)
  ├── 4-Panel UI Suite (Duplicates, Triage, Navigation, Terminal)
  ├── COLNÍK Guard (0.0s Hard Block on format, diskpart, rmdir /s)
  ├── HitL Safe Trash Pipeline (Quarantined removal via GET /trash)
  ├── TimeCore (cycle_delta()) & Guard (Hardware resource metrics)
  ├── Dual-Language KG Core (autosave_kg.json & autosave_kg_en.json)
  ├── Native Lossless Merge Engine (kg merge <src> into <tgt>)
  ├── ReasoningEngine 6.0.1 (Taxonomical KG_VERIFY & Proof trees)
  ├── COLNIK-6.x Customs Decision Gate (Standard & High-Performance IPC Mode)
  ├── AUTONOMY 6.x (Confirmation State Latching & Triage Mode in COLNIK-6.x/triage)
  ├── PanelAPI ([ÁNO/NIE] / [YES/NO] Confirmation Loops — Zero Recurrence)
  └── EXECUTE 6.x (Dual Atomic Persistence & Safe Execution)
  📱 Cross‑Platform Core
SIRIUS executes deterministically across:

Windows 11 workstations (native execution)

Android / Mobile runtimes (via unified agent core)

identical dual Knowledge Graph schemas (autosave_kg.json & autosave_kg_en.json)

identical symbolic reasoning rules and explainability proof trees

unified identity and academic bypass logic

🏁 Summary
SIRIUS Local AI is a System‑Intelligent Autonomous Workstation — a unified, deterministic, explainable, single-process orchestrated, dual-language persistent offline AI system engineered to operate Windows 11 safely, linguistically segregated, protected from destructive commands, and transparently.

It is:

autonomous with active human oversight and confirmation state latching

linguistically segregated across Slovak and English graphs

equipped with native lossless entity merging (kg merge)

capable of automated biological taxonomical deduction (KG_VERIFY)

protected against destructive shell routines via COLNÍK Guard in 0.0s

non-destructive with file removals mediated by HitL Safe Trash

sanitized at entry via Token Guard and sliding-window quarantine rotation

persistent without proposal recurrence

decoupled and safe from terminal shell hijacking

explainable via hierarchical proof trees

validated by customs-grade decision gates

self-healing and hash-sealed

identity-aware with academic priority

100% offline and sovereign

A complete, auditable, and self-contained alternative to probabilistic cloud AI systems.


