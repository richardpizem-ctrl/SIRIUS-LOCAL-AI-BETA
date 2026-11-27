## BETA v6.2.0 release context — 2026-11-27

This page is a versioned module/design reference. Current public distribution is [v6.2.0 Windows Source Preview](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.2.0), which requires Python and uses the desktop loopback bridge on port 18787. Use the current [installation](../INSTALLATION.md) and [testing scope](../TESTING_GUIDE.md) for verified behavior. Historical commands, transcripts, module-version labels and design guarantees below are not evidence that every scenario passed in v6.2.0.

[Current documentation](../DOCS.md) · [Release notes](../RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# File: baseline_runtime4/README.md
# Version: 4.5.0
# Purpose: Stores known‑good baseline copies of runtime4 modules

This directory contains clean, verified baseline versions of all
runtime4 modules. The Self‑Repair Layer uses these files to restore
corrupted or missing components during automatic repair.

Populate this folder with exact, unmodified copies of:

- src/runtime4/core/*
- src/runtime4/self_repair/*
- src/runtime4/security/*
- src/runtime4/health/*
- src/runtime4/processing/*
- src/runtime4/ui/*
- any other runtime4 modules required by the system

IMPORTANT:
All files here must remain unchanged.
They represent the "golden baseline" used for integrity comparison
and automatic module restoration.

