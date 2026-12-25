> **Historical v6.2.0 reference.** For current v6.3.0 functionality and packaging, see [documentation](DOCS.md) and [release notes](docs/RELEASE-v6.3.0.md).

## BETA v6.2.0 release context — 2026-11-27

This page is a versioned module/design reference. Current public distribution is [v6.2.0 Windows Source Preview](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.2.0), which requires Python and uses the desktop loopback bridge on port 18787. Use the current [installation](INSTALLATION.md) and [testing scope](TESTING_GUIDE.md) for verified behavior. Historical commands, transcripts, module-version labels and design guarantees below are not evidence that every scenario passed in v6.2.0.

[Current documentation](DOCS.md) · [Release notes](RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# 🛃 COLNÍK 6.x — Customs & Security Validation Layer  
**Status:** ✔ Production-Enhanced  
**Version:** 6.x (Updated for Runtime 5.x UNIFIED)  
**Component:** COLNÍK  
**Role:** Core security gatekeeper, IPC gateway, terminal command validator, Token Guard filter, quarantine rotator, SafeRollback protector, Professor Validator coordinator, and Human-in-the-Loop (HitL) Safe Trash supervisor.

---

## 🎯 1. Purpose  
The COLNÍK 6.x module is the mission-critical security and customs inspection gateway of the SIRIUS Local AI ecosystem (v6.0.1).  
Its primary mission is to intercept, audit, filter, and validate all incoming terminal commands, IPC messages, knowledge mutations, and file operations before they interact with the core runtime or persistent disk storage.

COLNÍK 6.x guarantees zero unauthorized system modifications, enforces strict command blacklists (0.0s hard blocks), manages the 100-file sliding window quarantine rotation, supervises SafeRollback crash resilience, coordinates Professor Validator decisions, and implements non-destructive Human-in-the-Loop (HitL) Safe Trash governance (tested in `dist_V6_CHECK`).

---

## 🧩 Architecture Overview  
**User Input / IPC Request (Port 8080) → Token Guard (@#\$%^&*) → COLNÍK Guard (Command Categorization) → Professor Validator (PASS/WARN/REJECT) → SafeRollback Protection → IPC Handshake (Standard & High-Performance Mode) → Workflow Engine / Dual-Language KG Commit**

### Core Responsibilities  
- **Token Guard Sanitization:** Immediate entry-level rejection of malformed or malicious symbolic inputs containing forbidden characters (`@#$%^&*`).
- **COLNÍK Guard Shell Security:** Real-time categorization of terminal inputs with instant 0.0s hard blocks on destructive routines (`format`, `diskpart`, `rmdir /s`).
- **Professor Validator Middleware:** Strict decision verification matrix (`PASS / WARN / REJECT`) evaluating all cognitive outputs before UI rendering.
- **SafeRollback Crash Resilience:** Granular module-level backups (`shutil.copytree`) and instant restorations (`shutil.rmtree`) ensuring absolute state integrity.
- **Human-in-the-Loop Safe Trash:** Rerouting all requested file removals into isolated quarantine storage awaiting manual user confirmation (`GET /trash`, tested in `dist_V6_CHECK`).
- **Quarantine Sliding-Window Rotation:** Automatically maintaining a strict 100-file ceiling inside `COLNIK-6.x/envoy/quarantine/` via automated pruning upon new arrivals.
- **Dual-Language IPC Gateway:** Orchestrating secure communications between the single-process HTTP IPC daemon (port 8080) and isolated Slovak (`autosave_kg.json`) / English (`autosave_kg_en.json`) knowledge graphs.

---

## 🛡️ 2. Security Rules & Command Matrix

### **Command Access Classification**
- 🛑 **FORBIDDEN (0.0s Hard Block):** `format`, `rmdir /s`, `del /f /s /q c:`, `diskpart`, `drop database`, fork-bombs.
- ⚠️ **RISKY (Explicit Prompt Required):** `rm`, `kill`, `taskkill`, `del`.
- ✅ **ALLOWED:** `ps`, `top`, `mem`, `sys`, `grep`, `info`, `cat`, `head`, `tail`, `check`, `template`, `python`, `git`, `pip`, `ls`, `dir`, `cd`, `pwd`, `mkdir`, `touch`, `help`.

---

## 📊 3. Module Status (v6.0.1)
- ✔ Fully updated & verified for Runtime 5.x architecture  
- ✔ Dual-Language Graph Isolation (`autosave_kg.json` & `autosave_kg_en.json`) active  
- ✔ Token Guard input filtering operational  
- ✔ COLNÍK Guard shell security (0.0s hard block) active  
- ✔ SafeRollback backup & restore module integrated  
- ✔ Professor Validator decision matrix (`PASS / WARN / REJECT`) active  
- ✔ Human-in-the-Loop Safe Trash pipeline active (tested in `dist_V6_CHECK`)  
- ✔ Envoy quarantine sliding-window rotation (100-file ceiling) active  
- ✔ Single-process IPC bridge on port 8080 synchronized

