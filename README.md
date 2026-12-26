# SIRIUS LOCAL AI BETA v6.3.0

**Unified Knowledge & Reasoning** · Windows Source Preview

[Release v6.3.0](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.3.0) · [What is new / Čo je nové (EN/SK)](docs/RELEASE-v6.3.0.md) · [Installation](INSTALLATION.md)

**Public download:** SIRIUS LOCAL AI BETA is publicly available on GitHub. No registration, account, invitation, beta access code, activation key or e-mail address is required to download or run the Windows Source Preview.

**Verejné stiahnutie:** SIRIUS LOCAL AI BETA je verejne dostupný na GitHube. Na stiahnutie ani spustenie ukážky pre Windows netreba registráciu, účet, pozvánku, beta kód, aktivačný kľúč ani e-mailovú adresu.

IPC means local inter-process or module communication; it is not an e-mail inbox or a beta access system. Optional ENVOY online retrieval still requires explicit user approval.

IPC označuje lokálnu komunikáciu procesov alebo modulov, nie e-mailovú schránku ani systém prístupu. Voliteľné online vyhľadávanie ENVOY naďalej vyžaduje výslovný súhlas.

The five coordinated changes introduce a shared read-only knowledge index, grounded Professor relationship discovery, typed multi-step TECHNIC reasoning, independent audit and consented Envoy search for missing evidence. The graphs remain separate by language. No external language model is required for supported offline answers.

**Slovensky:** SIRIUS prepája doložené fakty pomocou všeobecných pravidiel, ukazuje podklady a prizná chýbajúci dôkaz. Na internet ide iba s príslušným súhlasom. Naďalej je to BETA, nie univerzálna inteligencia.


## Local knowledge exchange with GAMA — 1 December 2026

A shared validated format now supports local BETA ↔ GAMA adapters. The Android 0.1.5 test build can preview, approve and store a knowledge JSON, then answer offline. The maintainer verified a small imported SK pack on Redmi 13C. Direct mobile-PC transport and simplified one-action receiving remain planned.

See the [current checkpoint and next priority](docs/WORK-CHECKPOINT-20261201.md) and [format guide](docs/KNOWLEDGE-EXCHANGE-SK.md). Exporting with `export_knowledge_pack.py` is explicit and local; this does not add a foreign LLM or automatic synchronization.


![SIRIUS LOCAL AI Logo](./SIRIUS%20LOCAL%20FUTURISTICKY%20OBR.png)

**Windows Source Preview · Offline-first symbolic AI · Slovak and English**

SIRIUS runs a local symbolic runtime with separate Slovak and English knowledge graphs. The desktop panel can read local explanations, process supported graph queries and ask for confirmation before learning new facts. Optional web retrieval through ENVOY requires user approval.

## Foreground questions before background review

Professor yields to a pending panel request between idle work phases and topics, and before publishing a prepared background graph update. The active question stays on the read-only local answer path. In SK and EN, an explicitly labelled use or applications field can support a **use** answer, but cannot stand in for **how something works**. If a known topic has no local evidence for a supported aspect, SIRIUS can offer a targeted Wikipedia lookup through Envoy.

## Targeted Envoy for a known topic

For a missing **definition, use, composition, mechanism or formation process**, the panel may offer a targeted lookup. It searches only after an exact **ÁNO/YES** in the same language and session; **NIE/NO**, a new question, or expiry invalidates the offer. An existing answer, ambiguous topic, denied evidence, or an audit error does not trigger a lookup.

Envoy checks the exact article in the selected language and accepts only a complete passage explicitly addressing the requested aspect. It does not silently substitute a different name, language or generic definition for a missing use. Only an audited match is saved under a separate typed field with its exact article title and URL. An unsupported or unrecordable result leaves the graph unchanged. The saved answer can be reused offline after restart.

## Documented alternate names

An exact, reviewed alternate name can reuse an existing local record, with its original fact source. For a basic Slovak definition, “chemická premena” can refer to an already stored “chemický dej”; English “ethanoic acid” can use the existing “acetic acid” record for definition or use. The source drawer lists the reference for the alternate name separately from the evidence behind the answer.

The mapping is language- and question-specific. It does not create graph nodes, infer equivalence from similar words or search results, replace a conflicting record, or follow chains. If the canonical entry is absent, use its exact name to request it. An unrelated “fázová premena” is not an alias.

## Asking SIRIUS about itself

SIRIUS answers supported questions about its identity, languages, abilities, rules and memory from a built-in description, in Slovak or English. Try “Aké sú tvoje lingvistické schopnosti?” or “What languages do you support?”. When SIRIUS asks you to clarify, “Áno, tvoje schopnosti” or “Yes, your abilities” selects the local explanation. It is not approval for Envoy or a terminal action.

## Direct questions about counts (source tree)

Supported Slovak and English questions can ask for the number of legs, wheels or seats of a named topic. The Inspector keeps the topic and property separate. The Auditor uses only a matching, explicitly stored integer count. If the count is missing or stored values conflict, no number is asserted and no malformed topic is forwarded to Envoy. The local periodic-table path for proton counts is unchanged.

This changes question handling, not the contents of either knowledge graph. It does not import animal facts or identify an animal from a description. Tests use disposable values to check attribution, missing data and contradictions without writing to a live graph.

## Audited offline explanations (source tree)

For supported Slovak and English questions, SIRIUS separates the definition, the mechanism, and the reason. The **Inspector General** keeps the topic across follow-ups. The **Analyst** proposes individual claims linked to local graph evidence; the **Auditor** checks the claims before the Inspector General returns the answer. If a claim cannot be supported, the system can try once more using only eligible direct facts. Otherwise it reports the gap or conflict.

Try these questions one at a time in the same panel and language:

| English (EN) | Slovak (SK) |
| --- | --- |
| What is a centrifugal pump? | Čo je fotosyntéza? |
| How does it work? | Ako to funguje? |
| Why? | A prečo? |
| Why this answer? | Prečo takto? |

The source question and the panel's **Show source** button reveal the supporting evidence for the displayed answer. New user-approved Wikipedia definitions record the resolved article title and URL so they can be shown after an offline restart. Older records without an article link are not backfilled. If Wikipedia returns a disambiguation list or no complete excerpt, SIRIUS asks for a more specific sense or reports the gap without saving it as a definition. The auditor checks that claims follow from the stored evidence; it does not prove that the sources themselves are true. This covers the supported grounded explanation path, not every legacy answer or action. The checks run locally, without an external language model. Existing ENVOY and file-action permissions are unchanged. This source-tree change does not update the published Windows Source Preview ZIP.

[Technical notes and limitations (Slovak)](docs/BETA-AUDITOVANE-VYSVETLENIA-SK.md)

## Start from the current source tree

The `main` branch contains the runnable Windows source tree, including the v6.3.0 unified knowledge changes. Later commits may differ from the tagged release. Use the named release asset for reproducible installation.

```powershell
git clone https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA.git
Set-Location SIRIUS-LOCAL-AI-BETA
py -3 -m pip install -r requirements.txt
.\SPUSTIT-SIRIUS.cmd
```

Requires Python 3.10+ and Microsoft Edge WebView2 Runtime. The console entry is `SPUSTIT-INSPEKTOR.cmd`. Do not run two desktop copies on port 18787 at once. Pairing for GAMA is opt-in; no pairing secrets are included in the checkout.

See [source migration and verification](SOURCE_MIGRATION_20261128.md). The SHA-256 manifest specifies the application and public documentation included in the named ZIP; the repository website and video are separate. Historical source code is preserved on [the pre-migration archive branch](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/tree/archive/pre-source-migration-20261128).

## v6.3.0 Windows Source Preview ZIP

1. Download [SIRIUS-LOCAL-AI-BETA-v6.3.0-Windows-Source-Preview.zip](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/download/v6.3.0/SIRIUS-LOCAL-AI-BETA-v6.3.0-Windows-Source-Preview.zip) from the [v6.3.0 release](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.3.0). Choose the named release asset, not GitHub's automatically generated **Source code** archives.
2. Extract the entire ZIP into a new writable folder. Open the inner application folder containing `SPUSTIT-SIRIUS.cmd` and `PRECITAJ-MA.txt`.
3. Close other SIRIUS copies, then double-click **SPUSTIT-SIRIUS.cmd**.
4. Select **SK** or **EN** in the panel. Exit through **EXIT** and allow saving to finish.

This is a **Windows Source Preview**. Python and dependencies are **not bundled**, and there is no new standalone EXE in this release. Python **3.10+**, the packages in `requirements.txt`, and Microsoft Edge WebView2 Runtime are required. Windows source CI passed on Python 3.10 and 3.12. This does not establish a fresh installation on every physical PC.

The launcher checks for an existing local environment with the required imports. It does not install packages automatically. If none is available, open a terminal in the application folder and prepare an environment:

```cmd
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If the `py` launcher is unavailable, use a confirmed Python 3.10+ executable instead of `py -3`. Run `SPUSTIT-SIRIUS.cmd` again after installation. Package installation may require Internet access; local graph answers do not.

**Slovensky:** Stiahnite priložený ZIP vydania v6.3.0, celý ho rozbaľte a prečítajte `PRECITAJ-MA.txt`. Spustite `SPUSTIT-SIRIUS.cmd`. Balík vyžaduje Python a knižnice; nie je to samostatný EXE. Pred spustením ukončite inú kópiu SIRIUSU.

Verify the named ZIP using its separate SHA-256 checksum on the [release page](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.3.0).

## Earlier v6.2.0 changes (retained for context)

- Central normalization prevents repeat storage of the same relation after normalizing Unicode, letter case, whitespace and terminal punctuation. Different predicates are retained; this is not general semantic equivalence detection.
- SK/EN learning proposes new facts for confirmation. Exact known facts are refused; additional facts can show related existing knowledge before confirmation. A declined proposal is not stored.
- Gravitational and electromagnetic field entries include local explanations and examples in both languages, while retaining their category relationships.
- Professor filters incomplete topic names before scheduling, without deleting graph nodes. Structured facts or multiple incoming relationships can protect a topic from filtering.
- English comparison and graph deep-copy handling were corrected.
- The Windows launcher selects a Python environment with the required libraries, addressing the observed `No module named webview` startup failure.

## How the application fits together

```mermaid
flowchart TD
    Launcher["SPUSTIT-SIRIUS.cmd + launch_sirius.py"] --> Starter["start_updated_beta.py"]
    Starter --> Orchestrator["sirius_orchestrator.py"]
    Panel["Desktop panel: SK / EN"] <-->|"127.0.0.1:18787"| Orchestrator
    Orchestrator --> Runtime["Runtime 5.x"]
    Runtime <--> Graphs["Separate local SK and EN graphs"]
    Orchestrator --> Professor["Professor idle batches / TECHNIC support"]
    Professor <--> Graphs
    Runtime -->|"After user approval"| Envoy["ENVOY web retrieval"]
    Orchestrator --> Colnik["COLNÍK file proposal workflows"]
    Panel --> Demo["DELTA-MEDIC demo"]
```

Ordinary answers and TECHNIC diagnostics serve different purposes. Reading a stored text attribute is not the same as deriving a new relationship. Professor checks well-supported topics first during idle time, separately for Slovak and English. Lower-priority topics are still checked later in the scan. The rules for saving are unchanged: `saved=0` means that no new, supported explanation was written in that batch. A proposal log alone does not establish a graph write.

The Source Preview keeps the active graphs in the application folder as `autosave_kg.json` and `autosave_kg_en.json`. The starter selects the package-local `private-data` folder for operational IPC and file-workflow data. Back up your working graphs before replacing a distribution. Use [installation](INSTALLATION.md) for details.

## Verification and limits

The release preparation recorded **50 integration scenarios and 17 HTTP/IPC checks on an extracted package**. Scenarios included SK/EN queries, confirmation and rejection, repeated learning, save/reload, comparison, and controlled ENVOY responses. Separate live Wikipedia checks covered a confirmed SK and EN lookup followed by local retrieval.

After the launcher correction, the extracted application opened on the developer's Windows PC. The live panel answered **Čo je gravitačné pole?** in SK and **What is electromagnetic field?** in EN from the local graph, with HTTP 200 and `Skipping Envoy`. A subsequent start loaded **1944 SK / 1705 EN entities** and answered the SK question locally again. This confirms graphical launch, the normal loopback bridge on **127.0.0.1:18787**, and restart on that PC. It does not establish fresh installation on another PC or a new learning-persistence test in that manual restart sequence.

The 50/17 suite preceded the final launcher-only change; dependency selection was checked separately and the corrected launch was then tested manually. The release ZIP was checked for integrity, its file manifest, and absence of `__pycache__`, `.pyc`, `.pyo`, old backups, operational logs and quarantine records. Runtime use can create new operational files.

- Historical v6.2.0 limitation: Professor accepted some descriptive fragments. v6.3.0 improves evidence-backed discovery without claiming complete cleaning or measured speedup.
- The SK `formation_relation_proposed` example for dew remains a diagnostic proposal. It is not an automatically approved graph relation, nor proof of a general process extractor.
- Duplicate protection does not determine whether differently worded facts mean the same thing.
- Local knowledge coverage varies. Missing topics can require a user-approved ENVOY lookup; not every question is answerable offline.
- Installation on a clean PC remains unverified. The Source Preview is a BETA, not a bundled-runtime installer or a comprehensive security certification.

## GAMA–BETA bridge preview — verified 28 November 2026

A Windows GAMA test panel queried the maintainer's updated BETA source installation on the **same PC**. After separate approvals to send the query and to release the result, GAMA displayed the local answer for `slnko` with the source label `BETA local KG`.

The preview uses an authenticated loopback bridge, a server-side device policy and request-bound approvals with a maximum lifetime of 60 seconds. Requests are bound to the entity, action, target, device and session. The server rechecks permissions before releasing a one-time result. Pairing authenticates possession of a local secret; it does not authenticate the human user.

Validation: **35 protocol tests and 26 HTTP/UI checks** passed in isolated copies. UI automation used programmed Yes/No choices; the maintainer then manually confirmed the successful `slnko` path in the installed applications. Rejection, expiry and replay protection have automated coverage. This does **not** establish Android-to-PC connectivity, LAN encryption, PIN/biometric verification or complete claim-level provenance.

See [the Slovak setup and consent guide](GAMA-BETA-SUHLAS-SK.md). Pairing files and operational data must remain local and are not committed.

**Deployment scope:** the bridge is now wired into the current root orchestrator. The historical [installation patch](patches/SIRIUS-BETA-suhlas-most-20261128.patch) remains available for matching older working installations; do not reapply it to the migrated checkout. Local pairing is still required. The bridge tests cover same-PC Windows transport, not Android-to-PC operation. The historical v6.2.0 release asset remains unchanged.

## Documentation

- [Documentation index](DOCS.md)
- [Installation and troubleshooting](INSTALLATION.md)
- [Release notes](RELEASE_NOTES.md) and [changelog](CHANGELOG.md)
- [Testing scope](TESTING_GUIDE.md)
- [Architecture](ARCHITECTURE.md), [graph engine](KG_ENGINE.md) and [Professor](PROTOCOL_PROFESSOR_V1.md)
- [Roadmap](ROADMAP.md)

The named release asset is the tested distribution. Repository source snapshots and GitHub-generated tag archives are separate artifacts; the release tag alone does not establish that their contents match the uploaded ZIP. Older module documents retain historical designs under explicitly marked reference sections.

## License and author

[MIT License](LICENSE) for this repository's code. Third-party libraries and imported knowledge retain their own terms; this release does not relicense those materials.

Richard Pizem · Lead architect and solo maintainer · Banská Bystrica, Slovakia

### Topic questions vs. questions about SIRIUS (SK / EN)

- `Čo vieš o energii?` / `What do you know about energy?` requests a local knowledge-graph overview. SIRIUS can show definitions of explicitly linked types when the graph contains them; matching words alone do not link two topics.
- `Čo vieš o sebe?` / `What do you know about yourself?` requests the built-in profile. The source panel distinguishes that profile from graph evidence. Topic overviews do not start an Envoy lookup.
- A topic overview combines the graph’s existing summary with supported aspects and explicit relationships. The bundled SK/EN notes for energy, time and physical laws supplement sparse graphs with cited OpenStax/NIST material. Specific URLs remain in **Show source**; the runtime does not make live requests or alter the saved graphs.
- For a causal question such as `Prečo je čas relatívny?` / `Why is time relative?`, SIRIUS separates the named topic from the condition it must explain. Only matching local causal evidence is used. A missing explanation is not proof of the premise. The existing diagnostic command remains separate. English present-tense questions with `do` or `does` also match a stored inflected verb (e.g. `depend` / `depends`) without dropping any qualifier or changing the stored evidence.
- For air and Earth’s atmosphere, the SK/EN local pack keeps the definition, present-day composition, and formation history separate. A formation question cites both early volcanic gases and later atmospheric oxygenation; it does not reuse an Envoy definition or modify the saved graph.

### Checking a claim (SK/EN)

“Je pravda, že nožnice používajú páku?” / “Is it true that scissors use a lever?” checks a stored directed relationship. Supported checks also include periodic-table symbols and proton counts, and the supported dry-air composition claims by volume. The result distinguishes local support, contradiction, conflicting evidence, and missing evidence. Approximate measurements do not certify an exact percentage. This path does not learn facts or call Envoy. “Show source” identifies the stored or reference evidence; support is not independent verification.

After an unsupported claim, “Tak použi Envoy” / “Then use Envoy” refers to that claim in the same conversation and language. The panel shows the exact query and waits for YES/NO before sending it to Wikipedia. The results are candidate articles, not a fact-check verdict, and do not write to the graph. Without a current claim or a pending scoped Envoy offer, the panel asks for the full question.

### Learning from a statement (SK/EN)

“Nožnice používajú páku.” / “Scissors use a lever.” can propose a directed relation when the target is unambiguously present in the selected graph. The named subject may already be present or be a new single-word name. The panel shows both names and the proposed relation before any write. After confirming, “Ktoré stroje používajú páku?” / “Which machines use a lever?” can retrieve the saved example offline. A missing or ambiguous target is not sent to Envoy by this learning flow.

A fact proposal never follows an unsupported alias or changes the declared subject.
SIRIUS checks the subject before showing the proposal and checks it again before
writing the confirmed fact. For example, a definition of *kvetináč* (flowerpot)
must not be attached to *Kvetnica (Poprad)*. A clarification such as “Myslím
kvetináč, nádobu na pestovanie rastlín” or “I mean flowerpot, a container for
plants” is read-only: it does not save the supplied description or send it to Envoy.

On startup, BETA repairs the exact historical SK flowerpot-to-Kvetnica alias if present. It preserves unrelated knowledge and keeps a local copy of the original graph. Clean SK graphs and EN data are unchanged.

For names disambiguated by parentheses in SK/EN, BETA preserves the full title. It can restore a single missing closing parenthesis for an exact local name; an ambiguous stem or malformed unknown title requires clarification rather than an Envoy lookup.

BETA distinguishes a tool's purpose from recorded users of the tool and a question about a specific use link. It can reuse a complete, explicitly topic-bound use sentence from a stored summary with an exact article source. Unverified Envoy suggestions are not facts or aliases.
