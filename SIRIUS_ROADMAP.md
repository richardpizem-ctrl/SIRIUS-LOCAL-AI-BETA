> **Historical v6.2.0 reference.** For current v6.3.0 functionality and packaging, see [documentation](DOCS.md) and [release notes](docs/RELEASE-v6.3.0.md).

## BETA v6.2.0 release context — 2026-11-27

v6.2.0 is released as Windows Source Preview. Further Professor topic-fragment filtering is assigned to v6.3.0. Formation-proposal promotion, clean-PC installation and BETA–GAMA integration remain open; they are not implied by the published local-answer tests. The timeline below is historical planning, not a commitment that all items are implemented. See [ROADMAP.md](ROADMAP.md) for current status.

[Current documentation](DOCS.md) · [Release notes](RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# 🚀 SIRIUS ROADMAP — Full Development Plan (2024–2027)  
**Status:** ✔ Active (Enhanced)  
**Version:** 6.0.1 UNIFIED  
**Scope:** Runtime 5.x → Autonomy 6.x → System Intelligence 7.x  
**Author:** Richard Pizem  

---

# 🎯 Vision  
SIRIUS Local AI evolves into a **System‑Intelligent Autonomous Workstation** capable of operating Windows 11 and mobile environments safely, deterministically, explainably, identity‑aware, single-process orchestrated (`sirius_orchestrator.py` on local port 8080 with embedded `TerminalAssistant` and `TimeCore`), interactive via `PanelAPI` (`[ÁNO/NIE]` / `[YES/NO]`), time/security-supervised (`TimeCore`/`Guard`), linguistically intact for compound concepts (`InputParser5`), isolated across dual-language Knowledge Graph stores (`autosave_kg.json` for SK, `autosave_kg_en.json` for EN), natively capable of lossless entity merging (`kg merge`), verified in taxonomical habitat reasoning, hardened via COLNÍK Guard (0.0s hard block), non-destructive via Human-in-the-Loop Safe Trash, sanitized at entry via Token Guard, capped by sliding-window quarantine rotation, autonomy‑aware with zero proposal recurrence, and 100% offline.

The roadmap is structured into **three major eras**:

1. **Runtime Era (5.x)** — deterministic foundation, multi-word compound parsing, single-process orchestration, dual-language graph isolation, native entity merge, ontological reasoning, input hygiene, and hardened host security  
2. **Autonomy Era (6.x)** — supervised autonomous operation, zero-recurrence proposal cycles, hardware telemetry, Safe Trash governance, multimodal diagnostics, and customs-grade IPC synchronization  
3. **System Intelligence Era (7.x)** — predictive, self‑optimizing, and evolutionary workstation autonomy  

---

# 🟦 ERA I — Runtime 5.x (Deterministic Foundation & Orchestration)

## ✔ 5.0 — Unified KG Architecture  
- unified KG ENGINE  
- deterministic KG operations  
- autosave/autoload (`autosave_kg.json`)  
- KG comfort commands foundation  

## ✔ 5.3 — OS‑Level Automation  
- UI Automation Engine  
- safe Win32/UIA/WinRT routing  
- mis‑click prevention  

## ✔ 5.4 — Self‑Repair Layer  
- autosave_kg.json recovery  
- config stabilization  
- workflow recovery  
- baseline comparison  

## ✔ 5.5 — Deep Explainability  
- KG_EXPLAIN  
- KG_EXPLAIN_DEEP  
- multi‑hop reasoning  
- inheritance + transitive logic  

## ✔ 5.6.x — Unified KG + Explainability Era  
- KG consistency validation  
- multi‑hop inference stability  
- autosave/autoload improvements  

## ✔ 5.8 UNIFIED — Orchestrated System‑Intelligent Workstation  
- Unified Orchestrator (`sirius_orchestrator.py`)  
- PanelAPI interactive loops (`[ÁNO/NIE]`)  
- TimeCore & Guard temporal/security supervision  
- System Intelligence Layer  
- System Agent 5  
- Workflow Engine 5.8  
- UI Automation Engine 5.1  
- Security Family 5.x  
- ENVOY Permission Layer  
- AUTONOMY Proposal Engine (Control & Triage Mode)  
- COLNIK‑6.x integration (Standard & IPC Mode)  
- unified PC/Mobile runtime  

## ✔ 5.9.0 UNIFIED — Semantic Multi-Word Parsing, 4-Panel UI Suite & Multi-Alias KG  
- Single-Process Orchestrator on port 8080 eliminating IPC socket contention and file-locking bottlenecks  
- Multi-Word Semantic Engine (`InputParser5`) preserving compound noun phrases (`ovcia vlna`, `mobilny telefon`) with copula separation  
- Autonomous Disambiguation Triage (`EnvoyExecutionLayer5`) and Strip-Bracket Fallback  
- Anti-Prefix & Phonetic Guard eliminating query drift (*Káva* -> *Kavala*)  
- Contextual Domain Shield (`EnvoyNormalizer5`) and Sentence-Bound Extractor  
- Multi-Alias KG Persistence (`autosave_kg.json`) with Zero Proposal Recurrence  
- 4-Panel UI Suite (`Duplicates`, `Triage`, `Navigation`, `Terminal`) with automatic `currentModule = "none"` state clearance  
- Guard hardware telemetry auditing CPU, RAM, and Disk metrics  

## ✔ 5.9.5 / 6.0.1 UNIFIED — Dual-Language KG, Native Merge, Ontological Reasoning & COLNÍK Guard (Current Milestone)  
- **Dual-Language Isolated Knowledge Stores:** Physical and logical partition across Slovak (`autosave_kg.json`) and English (`autosave_kg_en.json`) with dynamic language context switching based on UI header  
- **Native Lossless KG Merge Engine (`kg merge <src> into <tgt>`):** Direct runtime consolidation relocating all properties, summaries, and habitat records from source to target with directional alias linking (`src -[alias]-> tgt`)  
- **Ontological & Taxonomical Category Deduction (`KG_VERIFY`):** Deduces higher-order biological categories directly from stored records (marsupials -> mammals) with persistent edge auto-commits  
- **Non-Destructive Reverse Location Engine (`_execute_reverse_location_query`):** Multi-stem regional search (*Austrálii*, *Austrália*, *Australia*) with False-Positive Flora Guard and standardized `get_attributes()` traversal  
- **Entry-Level Token Guard:** Immediate input-level rejection of malformed or dangerous symbolic injection sequences (`@#$%^&*`)  
- **Greedy Trailing Punctuation Stripping (`.rstrip("?")`):** Guarantees exact node lookups without trailing question mark fragmentation  
- **Confirmation State Latching:** Deterministic state preservation across interactive conversation turns, preventing dropped confirmation context  
- **COLNÍK Guard Shell Interceptor (`TerminalAssistant`):** 0.0s hard blocking of forbidden commands (`format`, `diskpart`, `rmdir /s`, `del /f /s /q c:`, `drop database`), prompt checks for risky commands, and latency profiling via TimeCore `cycle_delta()`  
- **Human-in-the-Loop (HitL) Safe UI Trash:** Direct unverified disk deletions are blocked; file removals route into quarantine awaiting manual approval via `GET /trash`  
- **Sliding-Window Quarantine Rotation (`EnvoyQuarantine5`):** Automatic pruning enforcing a strict 100-file ceiling inside `COLNIK-6.x/envoy/quarantine/`  
- **Multi-Stage Character Encoding Fallback:** UTF-8 -> CP1250 -> CP852 pipeline guaranteeing diacritics integrity  
- **Embedded Single-Process Daemons:** Single-process integration on port 8080 embedding TerminalAssistant and TimeCore directly into `sirius_orchestrator.py`  

---

# 🟧 ERA II — Autonomy 6.x (Supervised Autonomous Operation)

## 🔄 6.0 — Autonomy Core & Multimodal Kernel  
- supervised autonomy with single-process orchestrator routing on port 8080  
- proposal/confirmation governance with confirmation state latching & non-blocking `PanelAPI` integration  
- zero-recurrence persistence verification across dual-language knowledge stores  
- reversible autonomy actions with shadow baseline comparisons  
- autonomy explainability generating hierarchical ASCII and HTML proof trees  

## 🔄 6.1 — Hybrid Multimodal Analyzer & COLNIK Customs (Current Pipeline)  
- multimodal analysis: Audio/MIDI harmonic analysis (Yamaha 16-track alignment), structural image segmentation, video frame semantic extraction  
- enterprise-grade ALLOW / DENY / TRIAGE customs validation with COLNÍK Guard 0.0s hard blocking  
- high-performance memory-mapped IPC synchronization  
- automated threat and anomaly classification  
- identity-aware autonomy enforcing OWNER, FAMILY, and STRANGER access tiers  

## 🔄 6.2 — Autonomous Workflow Planning  
- autonomy-aware multi-step workflow routing  
- adaptive fallback logic and non-destructive rollbacks via HitL Safe Trash  
- safe-mode workflows with automatic terminal state reset (`currentModule = "none"`)  
- multi-step autonomy proposals with pre-flight simulation  

## 🔄 6.3 — Autonomous KG Reasoning, Taxonomies & Lossless Merging  
- native in-memory entity consolidation proposals (`kg merge`)  
- automated taxonomical category deduction (`KG_VERIFY`) across dual linguistic partitions  
- automated cycle-detection and schema conformance auditing  
- safe KG mutation gating mediated by COLNIK-6.x customs inspection  
- automated orbital clustering and relation discovery (`KG_RELATE`)  

## 🔄 6.4 — Autonomous UI Operation & Terminal Shielding  
- autonomy-aware UI automation with sandbox protection  
- mis-click prevention and semantic element targeting  
- host terminal isolation guaranteeing zero shell command leakage via COLNÍK Guard  
- identity-restricted UI gating and execution auditing  

## 🔄 6.5 — Autonomous System Optimization & Resource Balancing  
- telemetry-driven CPU, RAM, and Disk optimization proposals via Guard  
- non-destructive duplicate file management enforcing `REPORT_ONLY` policies and Safe Trash routing  
- process lifecycle auditing and erratic loop throttling  
- repair-aware resource optimization  

## 🔄 6.6 — Autonomous Self‑Repair & Integrity Healing  
- SHA-256 cryptographic hash seal scanning across all core manifests and dual-language stores  
- automated reconstruction of damaged JSON stores from baseline templates  
- repair proposal synthesis and proof-tree explainability  
- supervised repair execution with interactive `PanelAPI` gating  

---

# 🟥 ERA III — System Intelligence 7.x (Predictive Autonomous Workstation)

## 🔜 7.0 — Predictive OS Awareness & Anomaly Forecasting  
- predictive host OS anomaly detection before runtime stalls occur  
- risk forecasting for complex multi-hop workflow transitions  
- unsafe workflow sequence prediction and proactive diversion  
- automation-unsafe UI detection and layout mutation tracking  

## 🔜 7.1 — System‑Intelligent Resource Balancing  
- predictive CPU/RAM scheduling based on historical workflow profiles  
- predictive disk health and storage fragmentation management  
- proactive, non-intrusive workflow rerouting during system stress  

## 🔜 7.2 — Autonomous PC/Mobile Synchronization  
- unified dual-language Knowledge Graph synchronization across devices  
- cross-platform supervised autonomy state synchronization  
- decentralized identity and permission profile synchronization  

## 🔜 7.3 — Full System‑Intelligent Workstation Autonomy  
- proactive, background workstation maintenance with zero cloud reliance  
- autonomous execution of complex, multi-stage developer workflows  
- autonomous UI navigation and administrative system operation under COLNÍK Guard  
- continuous autonomous Knowledge Graph enrichment, taxonomy pruning, and native entity merging  

## 🔜 7.4 — Self‑Evolving Deterministic Runtime  
- runtime self-optimization preserving strict determinism and auditability  
- dynamic module self-tuning based on hardware execution metrics  
- adaptive autonomy thresholds governed by Identity Engine policies  
- self-healing codebase restoration using verified cryptographic baselines  

---

# 🟩 Long‑Term Goals (2027+)

### **1 — Sovereign Autonomous Workstation**
SIRIUS operates Windows 11 fully autonomously with guaranteed safety, non-destructive reversibility, HitL Safe Trash disposal, and continuous human-in-the-loop oversight (`PanelAPI`).

### **2 — Predictive System Intelligence**
SIRIUS predicts operational and hardware failures before they manifest, utilizing continuous `TimeCore` (`cycle_delta()`) and `Guard` telemetry.

### **3 — Unified Cross-Device Intelligence Core**
A single dual-language Knowledge Graph, unified symbolic reasoning engine, native merge processor, and consistent identity enforcement framework running across PC and mobile environments.

### **4 — Enterprise‑Grade Customs Authority**
COLNIK-6.x matures into COLNIK-7.x, providing multi-layered formal verification, cycle-safety enforcement, and cryptographic payload inspection.

### **5 — Self‑Optimizing Symbolic Runtime**
Runtime modules adapt, tune, and optimize execution pipelines dynamically based on workload patterns without introducing probabilistic drift or hallucinations.

---

# 🏁 Summary  
The SIRIUS Roadmap defines the methodical architectural journey from:

- deterministic runtime, compound parsing, dual-language graph isolation, and single-process orchestration (`sirius_orchestrator.py` on Port 8080) ->  
- supervised autonomy, native lossless entity merging, taxonomical reasoning, COLNÍK Guard shell access control (0.0s hard block), HitL Safe Trash, sliding-window quarantine maintenance, zero proposal recurrence, and terminal decoupling (`PanelAPI` / `autosave_kg.json` / `autosave_kg_en.json`) ->  
- predictive, self-optimizing system intelligence  

This roadmap transforms SIRIUS into a **fully offline, sovereign, autonomous, explainable, identity-aware, and system-intelligent workstation** setting the standard for deterministic local computing.

