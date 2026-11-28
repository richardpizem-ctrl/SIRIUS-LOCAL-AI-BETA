# Source tree migration — 28 November 2026

## Current application source

The root of main now follows the runnable Windows source preview. Its baseline is the maintainer's local copy of the published archive:
- SIRIUS-LOCAL-AI-BETA-v6.2.0-Windows-Source-Preview.zip
- SHA-256: 8529ba52f24a85f5cd1f2be70ddc8a7d1091893c35bfc9e49ba37b85b882704c
- Baseline archive: 367 files, integrity verified.

The baseline was extracted in isolation. Five changed program files and nine required supporting files from the working installation were selected explicitly. These provide the existing limited Inspector General layer and the authenticated, request-bound same-PC GAMA bridge. Old one-off patchers, backups, caches, pairing secrets and operational data were excluded. The released SK/EN knowledge graphs were retained unchanged.

The pre-migration repository is preserved at [archive/pre-source-migration-20261128](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/tree/archive/pre-source-migration-20261128), based on commit 9c4757a19fe0358a502190b555ab136ba4762351. Git history is retained. Older runtime trees, duplicate root modules, obsolete backups and the Windows-invalid InputParser5.py.backup. entry are absent from the active source tree. Root documentation, media, repository workflows, traffic history and the historical bridge patch are retained where relevant.

## Entry points

- SPUSTIT-SIRIUS.cmd → launch_sirius.py → start_updated_beta.py → sirius_orchestrator.py.
- SPUSTIT-INSPEKTOR.cmd / start_inspektor.py: supported limited console.
- runtime5/runtime_core_5.py: current RuntimeCore. runtime5/runtime_core.py is a compatibility import.
- UI_PANEL: existing desktop UI and panels. COLNIK-6.x: existing file proposal/execution components.
- gama_beta_bridge.py and gama_bridge_protocol.py: opt-in loopback bridge. No pairing means no bridge listener.
- requirements.txt: Python dependencies. Python and WebView2 are not bundled.

Use the current README and setup guide for these paths. Older architectural documents may still describe historical modules; their presence is not proof that every old feature is active.

## Evidence and limits

The isolated candidate passed:
- Python syntax checks for 346 application files.
- 25 Inspector General test methods, 50 runtime regressions and 17 HTTP/IPC checks.
- Two starts of the complete orchestrator with four SK/EN answers through the real panel HTTP handler on a dynamic test port, followed by orderly shutdown.
- Manifest verification, Windows path checks and exclusion of operational files.

The bridge separately passed 35 protocol tests and 26 isolated HTTP/UI checks. The maintainer manually verified the two-consent slnko query between the installed GAMA and BETA desktop applications. That manual result concerns the installed copies, not a new manual GUI test of the migrated checkout. The migrated candidate's graphical window has not been manually verified.

CI adds fresh-checkout checks on Windows Python 3.10 and 3.12: manifest/syntax, paths, isolated console queries, orchestrator start/restart and protocol tests. These are headless checks, not a claim of GUI testing on CI or a clean end-user PC installation.

The Inspector remains a limited rule-based layer. General conversation, the open composed-introduction failure, Android-to-PC transport, PIN/biometrics and complete claim-level provenance remain open. No external LLM is added. No new release tag, release ZIP, EXE or APK is created by this migration.

