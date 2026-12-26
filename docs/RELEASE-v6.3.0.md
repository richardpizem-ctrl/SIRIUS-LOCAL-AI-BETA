# SIRIUS LOCAL AI BETA v6.3.0 — Unified Knowledge & Reasoning

**Windows Source Preview · 25 December 2026 · SK / EN**

This version packages the current source tree with the five unified-knowledge changes ([#115](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/115)–[#119](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/119)), plus the intervening improvements since v6.2.0. It is an offline-first symbolic system, not an AGI claim or a new standalone EXE.

## Public access / Verejný prístup

**Public download:** SIRIUS LOCAL AI BETA is publicly available on GitHub. No registration, account, invitation, beta access code, activation key or e-mail address is required to download or run the Windows Source Preview.

**Verejné stiahnutie:** SIRIUS LOCAL AI BETA je verejne dostupný na GitHube. Na stiahnutie ani spustenie ukážky pre Windows netreba registráciu, účet, pozvánku, beta kód, aktivačný kľúč ani e-mailovú adresu.

IPC means local inter-process or module communication; it is not an e-mail inbox or a beta access system. Optional ENVOY online retrieval still requires explicit user approval.

IPC označuje lokálnu komunikáciu procesov alebo modulov, nie e-mailovú schránku ani systém prístupu. Voliteľné online vyhľadávanie ENVOY naďalej vyžaduje výslovný súhlas.

## EN — What's new

1. **Unified knowledge index:** read-only access to separate SK/EN graphs and curated local knowledge packs; evidence retains its original source. No automatic cross-language merging.
2. **Professor:** finds candidate relationships from stored, sourced passages and reviewed reference identities. Ambiguous or ungrounded links remain proposals. Eligible links and reference endpoints can be saved atomically after independent auditing.
3. **TECHNIC:** bounded, typed reasoning across supported relations, including membership, composition, inverse containment, mixture presence, phase and shape. A missing edge is not negative evidence; arbitrary reversal and word similarity do not prove identity.
4. **Auditor:** independently checks the proof premises, scope and conflicts before an answer or eligible save. Claim/evidence IDs and source URLs allow the user to inspect why a conclusion follows. Support in stored evidence is not independent verification of its truth.
5. **Envoy + COLNÍK:** a missing public factual answer may offer targeted search. The exact query needs separate, session- and language-bound, single-use approval (120-second expiry); candidate articles are not automatically facts. Module permissions and executor single-use authorization remain enforced.

Also included: safer application launch and file-action approval, source-backed bilingual comparison and counts, geometry/chemistry references and formulas, emergency guidance improvements (not medical advice), private offline cookbook with separate save consent, panel date/time, text zoom, wrapping and clipboard support, and Professor proposal review.

## SK — Čo je nové

1. **Spoločný znalostný index:** číta oddelené SK/EN grafy a lokálne znalostné balíky. Uchováva pôvod dôkazov, nezlučuje automaticky jazyky.
2. **Professor:** hľadá doložené súvislosti z uložených textov a overených referenčných identít. Nejednoznačné návrhy zostanú vo fronte. Oprávnené väzby a referenčné entity sa môžu bezpečne uložiť až po nezávislej kontrole.
3. **TECHNIC:** používa všeobecné, typované pravidlá na zaradenie, skladbu, príslušnosť, zmesi, skupenstvo a tvar. Chýbajúca väzba neznamená nepravdu; podobnosť slov sama osebe nič nedokazuje.
4. **Audítor:** nezávisle kontroluje predpoklady, rozsah a rozpory. Používateľ vidí tvrdenia C a podklady E vrátane zdrojov. Opora v uloženom podklade nie je nezávislé overenie pravdivosti.
5. **Envoy + COLNÍK:** pri medzere môže ponúknuť verejné vyhľadávanie. Presný dotaz vyžaduje samostatný jednorazový súhlas v danej relácii a jazyku (120 sekúnd); kandidátsky článok nie je automaticky fakt.

Ďalšie zmeny: bezpečnejšie oprávnenia a spúšťanie aplikácií, porovnávanie a počty v SK/EN, geometrické a chemické referencie, vzorce, úpravy prvej pomoci (nenahrádzajú zdravotníka), súkromná offline kuchárka s osobitným súhlasom na uloženie, dátum a čas, zväčšenie a zalamovanie textu, kopírovanie a fronta návrhov Professora.

## Verification / Overenie

- Final five-point development run: 565 regression methods (564 passed, one platform-specific skip), 11/11 acceptance checks; Windows source preview on Python 3.10 and 3.12 and Knowledge Exchange regression green on the merged functional baseline.
- Maintainer PC: 236/236 targeted Windows checks before deployment; 515/515 source hashes matched with the private graphs excluded, and private data preserved.
- On 28 original SK/EN field questions, 6 yielded supported or contradicted audited answers, 22 reported missing evidence and offered Envoy. That is a coverage limitation, not 28 correct factual answers.
- Reproducible source package: only the reviewed manifest and its tracked files, plus the manifest itself. No maintainer-private graph, recipe, queue, pairing, vault, operational history, or test data from a live install.
- See [test scope](../TESTING_GUIDE.md) and the [five work checkpoints](WORK-CHECKPOINT-BETA-UNIFIED-KNOWLEDGE.md). The published asset and its external SHA-256 checksum belong to this version's release page.

## Install / Inštalácia

Download the named Windows Source Preview ZIP and its checksum from the [release page](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/releases/tag/v6.3.0). Extract into a fresh writable folder, open the inner application folder, and start `SPUSTIT-SIRIUS.cmd`. Requires Python 3.10+, dependencies in `requirements.txt` and Microsoft Edge WebView2 Runtime. Internet may be needed for dependency installation; local questions remain offline. The launcher does not install dependencies automatically. Back up your SK/EN graphs and do not overwrite working graphs with release seed graphs.

Stiahnite pomenovaný ZIP a kontrolný súčet, rozbaľte ho do nového zapisovateľného priečinka a spustite `SPUSTIT-SIRIUS.cmd`. Potrebujete Python 3.10+, knižnice z `requirements.txt` a WebView2. Existujúce grafy zálohujte; neprepisujte ich predvolenými dátami vydania.

## Limitations / Obmedzenia

This is a BETA. The solver covers documented typed rules, not unrestricted language understanding or all topics. Local coverage varies; conflicts and missing evidence may require a clarification or approved lookup. Automated clean-source CI is not proof of installation on every physical PC or a security certification. GAMA mobile transport and comprehensive behavioral/family protection remain separate future work. The MIT code license does not relicense third-party knowledge.

Ide o BETA. Nie všetky otázky majú lokálnu oporu. Pri chýbajúcom dôkaze systém nemá hádať. Testy nie sú certifikácia bezpečnosti ani dôkaz univerzálneho porozumenia. Mobilná GAMA a komplexná behaviorálna ochrana zostávajú samostatnou úlohou.
