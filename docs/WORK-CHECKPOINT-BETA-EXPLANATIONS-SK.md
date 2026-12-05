# BETA: offline vysvetlenia aj mimo vzniku sopiek

## Základ

PR #39 zachoval rozdiel medzi definíciou, príčinou a priebehom vzniku
pri sopkách v SK/EN. Podľa dohodnutého postupu rozširuje tento krok rovnakú
odpoveď podľa typu otázky na ďalšie témy. Nejde o nový LLM, automatické
učenie ani o pochopenie ľubovoľnej formulácie.

## Register zmien v testovacej kópii

| Súbor | Problém | Zmena a overenie |
| --- | --- | --- |
| `inspektor_general/question_answering.py` | „Ako funguje…?“ nebolo pokryté; anglické „Why does … work?“ považovalo celú vetu za pojem. | Pravidlá aj pre fungovanie a jeho príčinu, pomenované aj nadväzujúce otázky. Podklady o vzniku, definícii či obyčajnej súvislosti sa nepoužijú ako náhrada. Bez príslušného podkladu sa medzera prizná. |
| `knowledge_packs/question_aspects_v1.json` | V doplnku boli len sopky; na ďalších témach nebolo čím ukázať rozdiel odpovedí. | Doplnená fotosyntéza a odstredivé čerpadlo v SK aj EN, s URL pri každom podklade. Rozšírenie nemení uložené grafy a nezapína ENVOY. Ak už graf obsahuje rovnaké pole, zostáva prednostné. |
| `tests/test_operation_questions.py`, `tests/test_grounded_questions.py` | Chýbali skúšky nových formulácií mimo sopky. | Priame a nadväzujúce otázky v SK/EN, tvorba produktov, nejednoznačnosť, izolácia relácií, chýbajúci podklad, pôvod a nemennosť grafov. Overená aj cesta cez skutočný `RuntimeCore` v dočasnej kópii. |

### Skúška

- SK: „Čo je fotosyntéza?“ → „A ako to funguje?“ → „A prečo?“
- EN: “What is a centrifugal pump?” → “How does it work?” → “Why?”
- Overenie medzery: vznik čerpadla nemá prevziať podklad o jeho fungovaní.
- Automatické skúšky: `python -B -m unittest discover -s tests -q`.

Neoverené v tomto kroku: živý panel WebView2 na Windows, iné voľné
formulácie a pokrytie tém bez doložených podkladov. Tento krok zatiaľ
nepresúva zmenu do GAMY a nemení vydanú distribúciu.

Zdroje nových podkladov: [Monash University: Photosynthesis](https://www.monash.edu/student-academic-success/biology/photosynthesis)
a [DOE Fundamentals Handbook: Centrifugal Pumps](https://www.energy.gov/sites/default/files/2026-04/DOE-HDBK-1018-93_VOL1.pdf#page=95).

## Regresia zo živého testu: úvodzovka a preklep

- **Pozorovanie:** Slovenská fotosyntéza aj anglické čerpadlo dali v oddelenej
  Windows kópii po tri rôzne odpovede so zdrojom. Vstup s osamotenou úvodnou
  úvodzovkou `„A prečo?` prešiel do ponuky ENVOY; používateľ ju zamietol.
- **Oprava:** `question_answering.py` a `controller.py` skúsia čítať vonkajšiu
  úvodzovku ako obal otázky. Pri otázke s otáznikom možno opraviť najviac jednu
  malú zmenu v podporovanom otázkovom slove alebo slovese. Po presnom vyhľadaní
  možno rozpoznať aj jednu malú zmenu v názve pojmu. Rozpoznaný názov sa zobrazí;
  pri viacerých rovnako blízkych pojmoch BETA žiada spresnenie.
- **Hranice:** Nie je to automatický tréning ani voľné hádanie. Surový text
  príkazov, súborových ciest a potvrdení sa nemení. Opravená alebo citovaná
  neznáma definícia sa neodovzdá ENVOY; pôvodné správanie čistej otázky zostáva.
- **Dôkaz:** `tests/test_question_typos.py` drží tento prípad ako regresný test
  pre SK/EN, vrátane úvodzoviek, preklepov, nejednoznačnosti a ochrany potvrdení.
  `test_grounded_questions.py` pridáva aj skúšku cez skutočné jadro. Živé skúšky
  uvedené vyššie boli pred touto opravou, preto novú vetvu v paneli overiť osobitne.
