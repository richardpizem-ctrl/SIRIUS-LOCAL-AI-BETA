> **Historical v6.2.0 reference.** For current v6.3.0 functionality and packaging, see [documentation](DOCS.md) and [release notes](docs/RELEASE-v6.3.0.md).

## BETA v6.2.0 release context — 2026-11-27

This page is a versioned module/design reference. Current public distribution is [v6.2.0 Windows Source Preview](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.2.0), which requires Python and uses the desktop loopback bridge on port 18787. Use the current [installation](INSTALLATION.md) and [testing scope](TESTING_GUIDE.md) for verified behavior. Historical commands, transcripts, module-version labels and design guarantees below are not evidence that every scenario passed in v6.2.0.

[Current documentation](DOCS.md) · [Release notes](RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# 🚀 SIRIUS LOCAL AI — Runtime 6.0.1
### Modular Kernel • Hybrid Multimodal Analyzer • Deterministic Local AI
### Fully Offline • Zero Cloud • Secure Family Behavior Engine • COLNIK‑6.x (Standard & IPC Mode) • AUTONOMY‑6.x (Control, Guard, Safe Trash & Triage Mode) • Unified Orchestrator • 4-Panel UI Suite • Dual-Language KG Architecture

<p align="center">
  <img src="https://img.shields.io/badge/version-6.0.1-orange">
  <img src="https://img.shields.io/badge/license-MIT-blue">
  <img src="https://img.shields.io/badge/platform-Windows%2011%20%7C%20Linux%20%7C%20macOS-blue">
  <img src="https://img.shields.io/badge/runtime-Unified%20SingleProcess%206.0.1-orange">
  <img src="https://img.shields.io/badge/local%20AI-100%25-success">
</p>

---

# 🌌 Introduction — Evolution of the SIRIUS Runtime

SIRIUS Runtime **6.0.1** is the stabilized multimodal diagnostic runtime built directly on top of the unified **Dual-Language KG Architecture, Native Lossless Entity Merge, Ontological Habitat Reasoning & Comprehensive Security Protocol 6.0.1**, including:

- **Single-Process Orchestrator (`sirius_orchestrator.py` on Port 8080 with embedded TerminalAssistant + TimeCore)**
- **Dual-Language Isolated Knowledge Stores (`autosave_kg.json` for SK & `autosave_kg_en.json` for EN)**
- **Dynamic Language Context Dispatching (routing queries and external endpoints strictly based on UI language flag SK / EN)**
- **Native Lossless KG Merge Engine (`kg merge <src> into <tgt>` with complete property migration and alias tracking)**
- **Ontological & Taxonomical Category Deduction (`KG_VERIFY` automatically committing sub-taxa relations like marsupials -> mammals)**
- **Non-Destructive Reverse Location Engine (`_execute_reverse_location_query` with anti-flora classification guards)**
- **Greedy Trailing Punctuation Stripping (`.rstrip("?")`) preventing entity lookup mismatch**
- **Confirmation State Latching preserving pending proposal targets across conversation turns**
- **Entry-Level Token Guard blocking malicious character sequences (`@#$%^&*`)**
- **Automatic Sliding-Window Quarantine Rotation enforcing a 100-file ceiling inside `COLNIK-6.x/envoy/quarantine/`**
- **COLNÍK Guard Shell Access Control (0.0s hard blocking of forbidden commands like `format` and `diskpart`)**
- **Human-in-the-Loop Safe UI Trash preventing direct unverified disk destruction (tested in `dist_V6_CHECK`)**
- **Multi-Word Semantic Engine (`InputParser5` preserving compound noun phrases)**
- **Autonomous Disambiguation Triage & Anti-Prefix Guard (`EnvoyExecutionLayer5`)**
- **Contextual Domain Shield & Sentence-Bound Bio Filter (`EnvoyNormalizer5`)**
- **Permanent Elimination of Interactive Proposal Recurrence on Confirmed Knowledge**
- **4-Panel UI Suite (`Duplicates`, `Triage`, `Navigation`, `Terminal` with deterministic `currentModule = "none"` state release)**
- **Integrated High-Performance IPC Daemon eliminating socket contention and file locks**
- **PanelAPI & Interactive `[ÁNO/NIE]` / `[YES/NO]` Confirmation Loops**
- **TimeCore Temporal Tracking (`cycle_delta()`) & Guard Security/Metric Supervision (CPU, RAM, Disk)**
- **COLNIK‑6.x (Standard & High-Performance IPC Mode)**
- **AUTONOMY 6.x (Control, Guard, Safe Trash & Triage Mode in `COLNIK-6.x/triage`)**
- **Reasoning Engine 6.0.1 & Workflow Engine 6.0.1**
- **KG_EXPLAIN & KG_EXPLAIN_DEEP (Hierarchical proof trees & XAI attribution)**
- **System Agent 5 & Identity Engine 3.1 (SECURITY FAMILY 5.x)**
- **Self‑Repair Layer 5.8**

Runtime 6.0.1 merges all stabilized foundations into a **single deterministic multimodal diagnostic system** capable of analyzing:

- audio
- MIDI (pattern detection, track alignment, rhythmic harmonic structures aligned with the Yamaha standard)
- images
- video
- structured data
- multi-word compound KG entities across isolated language partitions

…fully offline, deterministic, explainable, orchestrator-supervised, and customs-validated by COLNIK-6.x.

---

# 🧠 Hybrid Multimodal Analyzer 6.0.1

A multimodal diagnostic analyzer with deterministic logic, deep explainability, and customs-grade COLNIK validation.

### 🔊 Audio / MIDI Analyzer
- tone extraction and harmonic structure analysis
- rhythmic segmentation and beat-tracking
- MIDI normalization, dynamic track alignment, and multi-track pattern parsing
- audio feature fingerprinting without external cloud DSPs
- KG-linked audio and harmonic entities
- explainability derivation traces
- COLNIK-validated audio/MIDI pipelines
- AUTONOMY-aware analysis routing

### 🖼 Image Structure Analyzer
- object detection and spatial relation classification
- structural contour and layout segmentation
- visual feature extraction linked to compound entities via `InputParser5`
- KG-linked visual entity graphs
- `KG_EXPLAIN_DEEP` evidence trees for visual attribution
- deterministic visual inference
- COLNIK-validated image pipelines
- AUTONOMY-aware visual routing

### 🎞 Video Frame Semantic Extractor
- frame-by-frame structural and perceptual analysis
- temporal event detection and motion flow tracking
- temporal segmentation and behavioral anomaly flags
- multi-hop inference across video scene transitions
- KG-linked video entities stored in active language graphs (`autosave_kg.json` / `autosave_kg_en.json`)
- COLNIK-validated video processing pipelines
- AUTONOMY-aware video routing

### 🔗 KG‑Aware Multimodal Linking & Dual-Language Persistence
- multimodal fact generation with dual-key alias resolution
- cross-modal entity linking (audio, visual, and textual definitions)
- dynamic context dispatching to active language partitions (`SK` / `EN`)
- deterministic orbital and taxonomical inference (`KG_VERIFY`)
- full `KG_EXPLAIN` + `KG_EXPLAIN_DEEP` proof tree integration
- zero proposal recurrence on confirmed multimodal concepts
- COLNIK-validated Knowledge Graph updates
- AUTONOMY-aware mutation proposals

---

# 🧩 Modular Kernel 6.0.1

A modular kernel engineered for isolation, cycle-safety, and continuous local operation.

### Key features:
- sandboxed modules executed within an isolated runtime perimeter
- kernel routing centralized via `sirius_orchestrator.py` on local port 8080 with embedded TerminalAssistant + TimeCore
- Token Guard input filter rejecting malicious symbols (`@#$%^&*`) at entry
- COLNÍK Guard 0.0s hard blocking of forbidden commands (`format`, `diskpart`, `rmdir /s`)
- Human-in-the-Loop Safe Trash preventing direct file deletions (tested in `dist_V6_CHECK`)
- unified error layer 6.0.1 with automated rollback capabilities
- deterministic execution pipeline without race conditions
- Self-Repair Layer 5.8 integration
- terminal decoupling: automatic module state reset (`currentModule = "none"`) on input clearing
- deep explainability-aware dispatch
- COLNIK-validated kernel mutations (Standard & High-Performance IPC Mode)
- AUTONOMY-aware decision logic and Guard metric supervision

---

# 🛡 Family Security Engine 6.0.1

A robust behavioral layer for household workstations and child safety.

### Features:
- behavioral anomaly scoring and caller classification
- StrangerMode 3.1 with instant UI terminal lockout
- SchoolMode 3.1: academic queries bypass restrictions with zero delay
- TimeLimits 3.1 with deterministic temporal tracking via TimeCore (`cycle_delta()`)
- identity-aware policies (OWNER / FAMILY / STRANGER)
- KG-linked safety inference
- explainability traces generated for all security actions
- Non-Bio Domain Shield and Anti-Prefix protection preventing inappropriate web leakage
- COLNIK-validated safety verdicts
- AUTONOMY-aware safety routing
- interactive `PanelAPI` human-in-the-loop gating (`[ÁNO/NIE]` / `[YES/NO]`) with confirmation state latching

---

# 🔧 Self‑Repair Layer 5.8

Autonomous diagnostic and integrity recovery engine.

- module and configuration integrity scanning
- automatic workflow reconstruction upon transient fault
- schema healing, merge verification, and multi-alias repair in `autosave_kg.json` and `autosave_kg_en.json`
- kernel-level fault recovery and process isolation
- anomaly detection synchronized with Guard telemetry (CPU, RAM, Disk)
- repair-routing logic logged directly to `COLNIK-6.x/triage`
- `KG_EXPLAIN_DEEP` generation for repair and rollback actions
- COLNIK-validated repair pipelines
- AUTONOMY-aware repair proposals

---

# 🧭 Architecture Diagram (Runtime 6.0.1)

```text
┌────────────────────────────────────────────────────────┐
│         Hybrid Multimodal Analyzer 6.0.1               │
│         (Audio / MIDI • Image • Video • Data)          │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┤
│                  Token Guard Engine                    │
│             (Hard Rejection of @#$%^&* Symbols)        │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┤
│                  InputParser5 Engine                   │
│   (Compound Noun Phrases & Punctuation Stripping)      │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┤
│      Single-Process Orchestrator (Port 8080)           │
│    (`sirius_orchestrator.py` + TerminalAssistant)      │
├───────────────────────────┬────────────────────────────┤
│ 4-Panel UI Suite          │ TimeCore & Guard (Metrics) │
│ (Duplicates/Triage/Nav/CLI│ PanelAPI Confirmation Latch│
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┤
│                   Modular Kernel 6.0.1                 │
│    (COLNIK-6.x Customs Gate • AUTONOMY 6.x Governance) │
│    (COLNÍK Guard Shell Interceptor • Safe UI Trash)    │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┤
│      Dual-Language KG Core (SK: autosave_kg.json)      │
│                            (EN: autosave_kg_en.json)   │
│    (Lossless kg merge • Taxonomical Reasoning • XAI)   │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┤
│                   Self‑Repair Layer 5.8                │
│       & Family Security Engine 6.0.1 (Identity 3.1)    │
└────────────────────────────────────────────────────────┘
📘 Installation & Execution
Launch the runtime via the central single-process orchestrator:
python src/sirius_orchestrator.py --port 8080
Access the interactive 4-Panel UI Suite via browser:
[http://127.0.0.1:8080](http://127.0.0.1:8080)

