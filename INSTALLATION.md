# Install BETA v6.3.0 Windows Source Preview

1. Download [SIRIUS-LOCAL-AI-BETA-v6.3.0-Windows-Source-Preview.zip](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/download/v6.3.0/SIRIUS-LOCAL-AI-BETA-v6.3.0-Windows-Source-Preview.zip) from the [v6.3.0 release](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.3.0). Choose the named release asset, not GitHub's automatically generated **Source code** archives.
2. Extract the entire ZIP into a new writable folder. Open the inner application folder containing `SPUSTIT-SIRIUS.cmd` and `PRECITAJ-MA.txt`.
3. Close other SIRIUS copies, then double-click **SPUSTIT-SIRIUS.cmd**.
4. Select **SK** or **EN** in the panel. Exit through **EXIT** and allow saving to finish.

This is a **Windows Source Preview**. Python and dependencies are **not bundled**, and there is no new standalone EXE in this release. Python **3.10+**, the packages in `requirements.txt`, and Microsoft Edge WebView2 Runtime are required. Windows source CI passed on Python 3.10 and 3.12; physical clean-PC installation is not guaranteed.

The launcher checks for an existing local environment with the required imports. It does not install packages automatically. If none is available, open a terminal in the application folder and prepare an environment:

```cmd
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If the `py` launcher is unavailable, use a confirmed Python 3.10+ executable instead of `py -3`. Run `SPUSTIT-SIRIUS.cmd` again after installation. Package installation may require Internet access; local graph answers do not.

## First checks

Ask **Čo je gravitačné pole?** in SK, then **What is electromagnetic field?** in EN. Both should return the supplied local explanations. Close through EXIT, restart the same extracted application, and repeat the SK question. Do not run two copies on the same port.

## Data locations and upgrades

`start_updated_beta.py` changes to the application folder and sets `SIRIUS_DATA_DIR` to its `private-data` folder. The two active knowledge graphs remain `autosave_kg.json` and `autosave_kg_en.json` in the application root. The public seed snapshot contains 1944 SK / 1705 EN entities; local counts can change after learning. Private recipes are separately stored under the local user profile.

Extract updates to a new folder and back up your graphs before migration. Replacing a ZIP does not update an already extracted application. Do not overwrite an active working graph with a release seed graph.

## Troubleshooting

- **`No module named webview`:** this means the chosen Python lacks `pywebview`. The corrected launcher searches for a prepared environment. Otherwise install `requirements.txt` using the same `.venv\Scripts\python.exe` shown above; installing into another Python will not fix that environment.
- **Port 18787 in use:** exit the other SIRIUS copy, then retry. Do not change Windows security settings to work around an unexplained error.
- **Window does not open:** keep the console error and include the exact ZIP name, Windows/Python versions and reproduction steps in an issue. Review logs before sharing personal paths or content.

Python's normal import-cache writes are disabled by `-B` in the launcher. This does not mean the application creates no operational data.

Check the ZIP with the separate SHA-256 checksum on the release page.

Fresh dependency installation on a clean PC has not yet been verified. The older v6.1.0 EXE package is a separate historical distribution.


**Slovensky:** stiahnite pomenovaný ZIP v6.3.0, rozbaľte celý obsah, pripravte závislosti a spustite `SPUSTIT-SIRIUS.cmd`. Pred aktualizáciou zálohujte existujúce grafy. Podrobnosti: [poznámky k vydaniu](docs/RELEASE-v6.3.0.md).

## Historical reference — v6.2.0

# Install BETA v6.2.0 Windows Source Preview

1. Download [SIRIUS-LOCAL-AI-BETA-v6.2.0-Windows-Source-Preview.zip](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/download/v6.2.0/SIRIUS-LOCAL-AI-BETA-v6.2.0-Windows-Source-Preview.zip) from the [v6.2.0 release](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.2.0). Choose the named release asset, not GitHub's automatically generated **Source code** archives.
2. Extract the entire ZIP into a new writable folder. Open the inner application folder containing `SPUSTIT-SIRIUS.cmd` and `PRECITAJ-MA.txt`.
3. Close other SIRIUS copies, then double-click **SPUSTIT-SIRIUS.cmd**.
4. Select **SK** or **EN** in the panel. Exit through **EXIT** and allow saving to finish.

This is a **Windows Source Preview**. Python and dependencies are **not bundled**, and there is no new standalone EXE in this release. Python **3.10+**, the packages in `requirements.txt`, and Microsoft Edge WebView2 Runtime are required. The developer PC was verified with Python 3.10; other Python versions and a fresh PC installation have not been established by that test.

The launcher checks for an existing local environment with the required imports. It does not install packages automatically. If none is available, open a terminal in the application folder and prepare an environment:

```cmd
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If the `py` launcher is unavailable, use a confirmed Python 3.10+ executable instead of `py -3`. Run `SPUSTIT-SIRIUS.cmd` again after installation. Package installation may require Internet access; local graph answers do not.

## First checks

Ask **Čo je gravitačné pole?** in SK, then **What is electromagnetic field?** in EN. Both should return the supplied local explanations. Close through EXIT, restart the same extracted application, and repeat the SK question. Do not run two copies on the same port.

## Data locations and upgrades

`start_updated_beta.py` changes to the application folder and sets `SIRIUS_DATA_DIR` to its `private-data` folder. The two active knowledge graphs remain `autosave_kg.json` and `autosave_kg_en.json` in the application root. The initial release snapshot contains 1944 SK / 1705 EN entities; counts can change after learning.

Extract updates to a new folder and back up your graphs before migration. Replacing a ZIP does not update an already extracted application. Do not overwrite an active working graph with a release seed graph.

## Troubleshooting

- **`No module named webview`:** this means the chosen Python lacks `pywebview`. The corrected launcher searches for a prepared environment. Otherwise install `requirements.txt` using the same `.venv\Scripts\python.exe` shown above; installing into another Python will not fix that environment.
- **Port 18787 in use:** exit the other SIRIUS copy, then retry. Do not change Windows security settings to work around an unexplained error.
- **Window does not open:** keep the console error and include the exact ZIP name, Windows/Python versions and reproduction steps in an issue. Review logs before sharing personal paths or content.

Python's normal import-cache writes are disabled by `-B` in the launcher. This does not mean the application creates no operational data.

SHA-256: `8529ba52f24a85f5cd1f2be70ddc8a7d1091893c35bfc9e49ba37b85b882704c`.

Fresh dependency installation on a clean PC has not yet been verified. The older v6.1.0 EXE package is a separate historical distribution.

## Historical reference — earlier releases and designs

The material below retains its original version and evidence scope. Where it differs from v6.2.0 installation, paths or verification, use the current sections and linked guides above.

# Install SIRIUS LOCAL AI BETA v6.1.0 on Windows

1. Download [SIRIUS-LOCAL-AI-BETA-v6.1.0-Windows-Preview.zip](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/download/v6.1.0/SIRIUS-LOCAL-AI-BETA-v6.1.0-Windows-Preview.zip) from the [v6.1.0 release](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.1.0).
2. Extract the entire ZIP to a fresh folder. Keep `_internal` beside `SiriusOrchestrator.exe`.
3. Double-click `SiriusOrchestrator.exe`. The Preview bundles its Python runtime.
4. Select **SK** or **EN** in the desktop panel. Close the application through **EXIT**.

The executable is unsigned. Windows may block startup depending on its security settings. If startup is blocked, record your Windows version, ZIP filename and exact message for the issue report.

## Data and first check

The app uses writable graph copies in `SIRIUS_DATA`. Keep the complete distribution together and back up the writable data separately before moving or replacing a working installation. The shipped graphs are used to initialize the working copies.

To verify a local response, disconnect the network and try **Čo je Slnko?** in SK or **What is the Sun?** in EN. See the [testing guide](TESTING_GUIDE.md) for Professor, DELTA-MEDIC and ENVOY scenarios.

## Earlier source installation instructions

# 📥 INSTALLATION GUIDE — SIRIUS LOCAL AI (v6.0.1 UNIFIED)
**Status:** ✔ Production-Enhanced  
**Version:** 6.0.1  
**Component:** Installation & Deployment  
**Role:** Step-by-step local deployment guide for setting up SIRIUS LOCAL AI (v6.0.1) on Windows 11 with single-process orchestration on port 8080, dual-language graph isolation, SafeRollback crash resilience, Professor Validator middleware, and COLNÍK Guard security.

---

## 🎯 1. Overview & System Requirements  
SIRIUS Local AI is an offline-first, modular symbolic AI runtime (with optional user-approved ENVOY web lookups). It requires **no active cloud connectivity during core execution**, no external API keys, and operates entirely on local hardware.

### **System Requirements**
- **Operating System:** Windows 11 (tested and optimized) or compatible local environment  
- **Python Version:** Python 3.10 or higher  
- **Port Allocation:** Port `8080` (reserved for the single-process HTTP/IPC orchestrator daemon)  
- **Storage:** ~50 MB local disk space for core modules, dual-language knowledge graphs (`autosave_kg.json`, `autosave_kg_en.json`), and quarantine storage  

---

## ⚙️ 2. Step-by-Step Installation Instructions

### **Step 1: Clone or Download the Repository**  
Obtain the latest SIRIUS Local AI release package (`SIRIUS-KG-ALIAS-Windows-x64-REVIEW.zip`) or clone the repository directly from GitHub:
```cmd
git clone https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA.git
cd SIRIUS-LOCAL-AI-BETA
```

### **Step 2: Verify Python Environment**  
Ensure Python is installed and accessible in your system PATH:
```cmd
python --version
```

### **Step 3: Review Directory Structure & Core Modules**  
Ensure the root directory contains the updated v6.0.1 modules:
- `sirius_orchestrator.py` (Central orchestrator and IPC daemon on port 8080)  
- `core/safe_rollback.py` (SafeRollback backup and restore module)  
- `professor/professor_validator.py` (Professor Validator decision middleware)  
- `autosave_kg.json` (Slovak knowledge graph store)  
- `autosave_kg_en.json` (English knowledge graph store)  
- `ui/index.html` (4-Panel UI Suite dashboard)  

---

## 🚀 3. Launching the Runtime

To start the complete SIRIUS Local AI ecosystem (v6.0.1) via the unified single-process orchestrator, execute:
```cmd
python sirius_orchestrator.py
```

This command initializes:
- The single-process HTTP/IPC daemon bound to port 8080  
- Embedded TerminalAssistant and TimeCore heartbeat telemetry  
- Dual-language isolated knowledge stores (`autosave_kg.json` & `autosave_kg_en.json`)  
- Token Guard input sanitization and COLNÍK Guard shell security (0.0s hard blocks)  
- SafeRollback backup supervision (`safe_rollback.py`)  
- Professor Validator cognitive verification matrix (`PASS / WARN / REJECT`)  
- Human-in-the-Loop Safe Trash quarantine pipeline (`GET /trash`, tested in `dist_V6_CHECK`)  
- The 4-Panel UI Suite dashboard (`Duplicates`, `Triage`, `Navigation`, `Terminal`)  

---

## 🛡️ 4. Verification & Testing

Once launched, verify system operation:
1. Open your web browser and navigate to: `http://localhost:8080`  
2. Confirm that the 4-Panel UI Suite loads successfully and displays active system telemetry.  
3. Test terminal input clearance to ensure automatic state reset (`currentModule = "none"`).  
4. Verify dual-language knowledge graph isolation by toggling between SK and EN modes.  

---

## 📂 Related Files & Documentation
- Architecture  
- Module Map  
- Code of Conduct  
- Contributing  
- Security Protocol  

