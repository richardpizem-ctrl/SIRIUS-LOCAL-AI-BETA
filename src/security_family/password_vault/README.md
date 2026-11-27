## BETA v6.2.0 release context — 2026-11-27

This page is a versioned module/design reference. Current public distribution is [v6.2.0 Windows Source Preview](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.2.0), which requires Python and uses the desktop loopback bridge on port 18787. Use the current [installation](../../../INSTALLATION.md) and [testing scope](../../../TESTING_GUIDE.md) for verified behavior. Historical commands, transcripts, module-version labels and design guarantees below are not evidence that every scenario passed in v6.2.0.

[Current documentation](../../../DOCS.md) · [Release notes](../../../RELEASE_NOTES.md)

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# 🔐 Security.PasswordVault 4.0 — Offline Password Manager

Part of **Security Family 4.x** in **SIRIUS LOCAL AI BETA**.

## Purpose

- Offline, encrypted password manager
- No cloud, no telemetry, no external sync
- Deterministic, identity‑aware, hybrid‑safe

## Features

- AES‑encrypted JSON vault on disk
- Domain + username based lookup
- No raw passwords exposed in listings
- Ready for Windows autofill integration
- Ready for LAN‑offline sync with GAMA

## Files

- `vault_core.py` — core logic (PasswordVault)
- `vault_crypto.py` — crypto helpers (to be wired to real AES)
- `vault_storage.py` — encrypted JSON storage
- `vault_api.py` — high‑level API for other modules
- `vault_events.py` — event names for Security Family
- `vault_storage.json` — encrypted vault file (runtime‑created)

