> **Historical v6.2.0 reference.** For current v6.3.0 functionality and packaging, see [documentation](DOCS.md) and [release notes](docs/RELEASE-v6.3.0.md).

## BETA v6.2.0 release context — 2026-11-27

The public BETA release is v6.2.0 Windows Source Preview. Delivered work includes normalized duplicate protection, SK/EN confirmed learning, physical-field explanations and an initial Professor topic filter. Further filtering belongs to v6.3.0. The broader workstation and BETA–GAMA vision below remains a plan; no world-unique or independently benchmarked corporate-equivalence claim is established by these release tests.

[Current documentation](DOCS.md) · [Release notes](RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# 🌟 Future Vision (v6.0.1 and Beyond)

SIRIUS LOCAL AI is evolving from a modular automation runtime into a **full offline household, developer, and symbolic reasoning-driven AI workstation**, while remaining safe, deterministic, explainable, and 100% local.

This **v6.0.1 unified edition** reflects the upgraded Dual-Language KG Architecture, Native Lossless Entity Merge, Ontological Habitat Reasoning, SafeRollback Crash Resilience, Professor Validator Middleware & COLNÍK Guard Security Protocol, including:

- Single-Process Orchestrator (`sirius_orchestrator.py` executing natively on port 8080 with embedded TerminalAssistant + TimeCore)  
- Dual-Language Isolated Knowledge Stores (`autosave_kg.json` for SK and `autosave_kg_en.json` for EN)  
- Dynamic Language Context Dispatching (routing requests and external endpoints strictly based on UI language flag SK / EN)  
- Native Lossless KG Merge Engine (`kg merge <src> into <tgt>` with zero-loss property migration and alias tracking)  
- Ontological & Taxonomical Category Deduction (`KG_VERIFY` automatically committing sub-taxa relations like marsupials -> mammals)  
- Non-Destructive Reverse Location Engine (`_execute_reverse_location_query` with anti-flora classification guards)  
- Greedy Trailing Punctuation Stripping (`.rstrip("?")`) preventing entity matching fragmentation  
- Confirmation State Latching preserving pending proposal targets across conversation turns  
- Entry-Level Token Guard blocking malicious character sequences (`@#$%^&*`)  
- Automatic Sliding-Window Quarantine Rotation enforcing a 100-file ceiling  
- SafeRollback Crash Resilience (`safe_rollback.py` with granular `shutil.copytree` backups and `shutil.rmtree` restorations)  
- Professor Validator Middleware enforcing strict `PASS / WARN / REJECT` cognitive verification  
- COLNÍK Guard Shell Access Control (0.0s hard blocking of forbidden commands like `format` and `diskpart`)  
- Human-in-the-Loop Safe UI Trash preventing direct unverified disk destruction (tested in `dist_V6_CHECK`)  
- Multi-Word Compound Semantic Parser (`InputParser5` preserving compound noun phrases)  
- Autonomous Encyclopedic Disambiguation Triage & Strip-Bracket Fallback (`EnvoyExecutionLayer5`)  
- Phonetic & Anti-Prefix Guard (neutralizing query drifts and prefix matching errors)  
- Contextual Domain Shield & Sentence-Bound Bio Extractor (`EnvoyNormalizer5`)  
- Permanent Elimination of Interactive Proposal Recurrence on Confirmed and Inferred Knowledge  
- 4-Panel UI Suite (`Duplicates`, `Triage`, `Navigation`, `Terminal` with deterministic state clearance)  
- Native High-Performance IPC Bridge eliminating file contention and race conditions  
- PanelAPI Interactive Confirmation Loops (`[ÁNO/NIE]` / `[YES/NO]`)  
- TimeCore Heartbeat & Guard System Resource Telemetry (`cycle_delta()`, CPU, RAM, Disk monitoring)  
- COLNIK‑6.x Customs Validation Layer (Standard & High-Performance IPC Mode)  
- AUTONOMY 6.x (Control, Guard & Triage Mode in `COLNIK-6.x/triage`)  
- KG_EXPLAIN & KG_EXPLAIN_DEEP (Hierarchical proof trees & XAI attribution)  
- Reasoning Engine 5.x (Multi-hop, inheritance, transitivity, orbital & taxonomical inference rules)  

This document describes:

1. **What has already been delivered** (v1.0.0 → v6.0.1)  
2. **What each major milestone introduced**  
3. **What Runtime 6.0.1 consolidates and operationalizes**  
4. **Long-term architectural direction (v7.0.0 and beyond)**  

All capabilities adhere strictly to:

- 100% offline, zero-cloud architecture (with optional user-approved ENVOY web lookups)  
- household- and family-safe isolation  
- deterministic symbolic deduction  
- verifiable explainability (XAI)  
- human-in-the-loop oversight  
- modular and replaceable layer boundaries  

---

# ✅ 1. What Has Already Been Delivered

## 🟦 Version 1.0.0 – Foundational Runtime
Delivered:
- modular architecture
- Runtime Core 1.x
- Filesystem Agent
- Context Memory Engine
- Workflow Tracker
- early AITE & early WIN‑CAP
- foundational project documentation

**Purpose:** Establish a stable local AI execution runtime.

---

## 🟩 Version 2.0.0 – Stable Runtime Architecture
Delivered:
- Runtime Core 2.0 & NL Router 2.0
- Workflow Engine 2.0 & Plugin System 2.0
- AI Loop 2.0 & GUI Layer 2.0
- AITE 2.0 & WIN‑CAP 2.0
- deterministic execution pipelines
- initial security scaffolding for SECURITY FAMILY

**Purpose:** Build an extensible, safe, and modular runtime.

---

## 🟦 Version 3.0.0 – Intelligent Runtime
Delivered:
- Runtime Core 3.0 & Plugin System 3.0
- Workflow Engine 3.0 & AI Loop 3.0
- GUI 3.0 & AITE 3.0 (schoolwork detection)
- SECURITY FAMILY (identity profiles, time-limits v3, academic bypass)
- initial household assistance modules
- intelligent semantic routing

**Purpose:** Transform SIRIUS into an **offline daily-life assistant**.

---

# 🚀 2. Version 4.0.0 → 4.5.0 – Semantic PRO Evolution

Delivered:
- Reasoning Engine 4.x with symbolic rule inference
- AITE 4.x with semantic triage
- SECURITY FAMILY 4.x & System Agent 4.x
- Self-Repair & Health-Check Layer
- Knowledge Packs & Context Router
- UI Automation Engine 4.x (UIParser, UIWorkflow, UIActions, WinCapabilities)
- SIRIUS ENVOY 4.0 safe external retrieval

**Purpose:** Integrate symbolic deduction, UI automation, and safe quarantined retrieval.

---

# 🧩 3. Version 5.0.0 → 5.5.0 – Unified Logic & Deep Explainability

Delivered:
- merged PC and Mobile execution logic into a single deterministic layer
- Reasoning Engine 5.5 (multi-hop deduction, inheritance, transitivity)
- KG_EXPLAIN & KG_EXPLAIN_DEEP generating step-by-step proof trees
- AITE 5.5 with natural language “why?” query detection
- Unified Knowledge Graph Core with comfort commands and autoloading
- hardened quarantine sandbox in ENVOY 5

**Purpose:** Establish transparent, explainable AI (XAI) backed by symbolic proof trees.

---

# 🚀 4. Version 5.6.2 → 5.8 – Centralized Orchestration & Dual Verification

Delivered:
- centralized orchestrator (`sirius_orchestrator.py`) replacing scattered CLI scripts  
- interactive `PanelAPI` loops with explicit `[ÁNO/NIE]` confirmation prompts  
- `TimeCore` temporal tracking and `Guard` security supervision  
- COLNIK‑6.x Customs Validation Layer (Standard & IPC Mode)  
- AUTONOMY 6.x (Control & Triage Mode) for supervised decision generation  
- Unified Knowledge Graph schema serialized into `autosave_kg.json`  

**Purpose:** Centralize execution and implement strict customs-style validation for all mutations.

---

# 🚀 5. Version 5.9.0 – Semantic Multi-Word Parsing, Disambiguation Triage & 4-Panel UI Suite

Delivered:
- Multi-Word Compound Parser (`InputParser5`) preserving noun phrases without truncation  
- Autonomous Disambiguation Triage and Strip-Bracket Fallback (`EnvoyExecutionLayer5`)  
- Anti-Prefix & Phonetic Guard preventing query drift  
- Contextual Domain Shield & Habitat Filtering (`EnvoyNormalizer5`)  
- Multi-Alias Graph Persistence with dual-key commitment  
- 4-Panel UI Suite (`Duplicates`, `Triage`, `Navigation`, `Terminal`) with automatic decoupling (`currentModule = "none"`)  
- Integrated single-process IPC daemon running natively on port 8080  

**Purpose:** Establish multi-word semantic parsing, encyclopedic web triage, and host terminal decoupling.

---

# 🚀 6. Version 6.0.1 – Dual-Language KG Architecture, Lossless Entity Merge, SafeRollback, Professor Validator & Comprehensive Security Protocol (Current Milestone)

Version 6.0.1 introduces a major architectural leap, solving language collision issues, enabling native in-memory entity consolidation, establishing automated taxonomical inference, safeguarding system states via SafeRollback, verifying cognitive outputs via Professor Validator, and delivering a multi-layered local security architecture.

Delivered:

### 🌐 Dual-Language Isolated KG Architecture (`autosave_kg.json` & `autosave_kg_en.json`)
- strict physical and logical partition between Slovak (`autosave_kg.json`) and English (`autosave_kg_en.json`) graphs, eliminating bilingual query contamination and mixed summaries  
- dynamic language context switching: `RuntimeCore` automatically binds queries, node retrieval, attributes, and relations dynamically based on the active UI language flag (`SK` / `EN`)  
- independent atomic dual autosaves on runtime shutdown or post-enrichment  

### 🔀 Native Lossless KG Merge Engine (`kg merge <src> into <tgt>`)
- integrated directly inside `RuntimeCore` without external scripts or brittle import pathways  
- zero-loss attribute relocation: migrates all properties, descriptions, alternative summaries, and habitat data from source to target  
- automatic alias transition: source entities are preserved as lightweight alias nodes (`src -[alias]-> tgt`), enabling seamless bi-directional discovery  

### 🧬 Taxonomical & Marsupial Inference (`KG_VERIFY`)
- context-aware biological deduction: automatically recognizes that marsupials and macropods belong to mammals without requiring rigid Wikipedia exact matches  
- persistent edge auto-commit: once verified via Envoy or inference, relations (`kangaroo -[is_a]-> mammal`, `macropus -[je]-> cicavec`) are committed directly to disk with zero confirmation recurrence  

### 🌍 Non-Destructive Reverse Location Engine (`_execute_reverse_location_query`)
- universal multi-stem matching supporting inflected geographical terms across both languages (*Austrálii*, *Austrália*, *Australia*)  
- false-positive flora guard: eliminated naive substring collisions that previously misclassified tree-dwelling animals (*„stromový vačkovec“*) as flora  
- direct attribute access: standardized traversal via `self.kg.get_attributes()`, preventing silent lookup failures  

### 🔤 Punctuation Hygiene & Confirmation State Latching
- greedy trailing punctuation stripping (`.rstrip("?")`): prevents entity lookup mismatch (e.g., `CO JE MACROPUS?` cleanly resolves to node `macropus`)  
- confirmation state latching: workflow fallback prompts strictly maintain pending entity identifiers in memory, ensuring affirmative user confirmations (`ÁNO`, `YES`) trigger Envoy execution reliably  

### 🔄 SafeRollback Crash Resilience & Professor Validator
- SafeRollback Module (`safe_rollback.py`): granular module-level backups (`shutil.copytree`) and instant restorations (`shutil.rmtree`) protecting system state and configuration integrity  
- Professor Validator Middleware (`professor_validator.py`): strict decision verification matrix (`PASS / WARN / REJECT`) evaluating all cognitive outputs before UI rendering or graph commits  

### 🛡️ Comprehensive Security Protocol (COLNÍK Guard & HitL Safe Trash)
- Safe UI Trash (Human-in-the-Loop): files flagged for removal (duplicates, empty folders, damaged files) are quarantined; direct unverified file destruction is blocked, requiring explicit approval via `GET /trash` (tested in `dist_V6_CHECK`)  
- COLNÍK Guard Shell Access Control: 0.0s hard blocking of forbidden commands (`format`, `rmdir /s`, `del /f /s /q c:`, `diskpart`, `drop database`), prompt checks for risky commands, and safe execution for telemetry (`mem`, `ps`, `sys`)  
- Token Guard: entry-level sanitization rejecting corrupted or dangerous symbol sequences (`@#$%^&*`) on raw input before runtime processing  
- Automatic Sliding-Window Quarantine Rotation: enforces a strict 100-file ceiling inside `COLNIK-6.x/envoy/quarantine/`, automatically pruning older JSON payloads upon new arrivals  
- Character Encoding Stabilization: multi-stage shell output decoding (UTF-8 -> CP1250 -> CP852 fallback) ensuring full diacritics integrity  

---

# 🚀 7. Long-Term Vision (v7.0.0 and Beyond)

## 📦 Standalone Binary Distribution (.exe)
- compilation of the complete SIRIUS runtime into an isolated, standalone executable  
- zero dependency on host-installed Python runtimes or external environment managers  
- single-click execution for local Windows 11 workstations  

## 🧠 7.0.0 – Self-Repair Intelligence 2.0
- autonomous code and graph integrity scanning  
- dependency healing and automatic rollback recovery  
- runtime self-diagnostics and anomaly isolation  
- kernel-level self-repair pipelines  

## 🏠 Household AI Evolution
- autonomous household task planning and inventory workflows  
- multi-step offline troubleshooting procedures  
- local device diagnostics via offline hardware inspection  
- sensory multimodal object recognition 2.0  

## 🧒 Adaptive Family Safety
- behavioral profile adaptation and identity-based policy enforcement  
- dynamic, schedule-aware time allowances  
- guaranteed, unrestricted bypass for academic schoolwork  
- child-safe filtered Knowledge Graph navigation  

## 🧰 Developer Automation Workspace
- offline IDE integration and semantic code refactoring  
- local symbolic documentation indexing  
- automated test generation from symbolic proof trees  

## 🎤 Offline Voice & Interaction
- local, offline speech-to-text input processing  
- household voice command parsing via `InputParser5`  
- spoken explainability summaries  

---

# 🛡️ Hybrid Isolation Layer (HIL) – Future Security Architecture (v7.x)

Modern operating systems rely primarily on sandboxing to isolate untrusted software:

- Chrome Sandbox  
- Android Sandbox  
- Windows Defender Sandbox  
- Docker Containers  

However:

### ❌ A technical sandbox is NOT the same as an OS logical quarantine.

A sandbox isolates a *process*.  
SIRIUS Quarantine isolates *logic*.

SIRIUS introduces an architectural paradigm that protects the host from internal logical failure:

### **SIRIUS Quarantine isolates:**
- malformed modules and configuration drifts  
- inconsistent Knowledge Graph mutations  
- unverified autonomy proposals  
- broken workflow steps  
- conflicting reasoning deductions  
- duplicate, conflicting, or corrupted file states  
- invalid semantic transitions  

### **Sandbox = Technical Isolation**  
Protects the OS *from applications*.

### **Quarantine = Logical Isolation**  
Protects the OS *from its own faulty logic*.

---

# 🌐 Hybrid Isolation Layer (HIL) – v7.x Innovation

SIRIUS v7.x will unify both paradigms into the:

## **Hybrid Isolation Layer (HIL)**

HIL integrates:

- **Quarantine Logic** – identifies corrupt, unverified, or drifting system logic  
- **Isolation Room** – sandboxed execution chamber for unverified processes  
- **Self-Repair Chamber** – automated root-cause analysis, verification, and graph healing  
- **ENVOY Gatekeeper** – strict permission enforcement and domain-bounded retrieval  
- **SystemAgent Handler** – safe execution, rollback dispatch, or secure disposal  

HIL establishes a **dual-layer isolation system** uniting:

- technical process sandboxing  
- logical semantic quarantine  
- symbolic reasoning validation  
- Knowledge Graph-driven integrity checks  
- deterministic workflow auditing  
- complete offline explainability  

This combined architecture delivers a self-healing, logically isolated AI operating environment engineered for long-term autonomous stability.

---

# 📄 Document Status

**Version:** **6.0.1** (Dual-Language KG Architecture, Native Lossless Entity Merge, Ontological Habitat Reasoning, SafeRollback, Professor Validator & Comprehensive Security Protocol)  
Updated to reflect the **6.0.1 milestone release** and the roadmap progression toward standalone binary packaging, self-repair intelligence, and next-generation hybrid isolation.

