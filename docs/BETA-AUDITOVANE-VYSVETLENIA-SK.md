# SIRIUS BETA: Analytik a Audítor

## Kam patrí ktorý krok

**Panel → Inšpektor Generál → Analytik → Audítor → Generál → Panel**

- `inspektor_general/controller.py`: existujúci Inšpektor Generál. Drží reláciu,
  kontext a jazyk, rozoznáva typ vstupu a odovzdáva výsledok. Nepribudol druhý
  router. Opravu preklepov používa len pri rozpoznávaní otázok.
- `question_answering.py`: vyberá výhradne príslušný graf a druh podkladu.
  Zo záznamov pripravuje kópiu označených podkladov, nie nové fakty.
- `analyst.py`: navrhuje štruktúrované tvrdenia. Každé má konkrétny pojem,
  vzťah alebo typ atribútu, hodnotu, pravidlo a ID použitých podkladov.
- `auditor.py`: nezávisle porovná tvrdenia s pôvodnými podkladmi. Kontroluje
  jazykovú vetvu, typ otázky, chýbajúce premisy, zmenený záver, výslovný rozpor
  a zamietnutie. Neoveruje pravdivosť externého zdroja a neanalyzuje ľubovoľný
  voľný text. Uložený podklad bez známeho zdroja sa neoznačí za externe overený.
- `general.py`: vnútorná časť riadenia vysvetlenia. Text vzniká až zo
  schválených tvrdení. Pri odmietnutí má Analytik najviac jednu možnosť
  vrátiť iba neblokované priame podklady. Ak to nestačí, Generál prizná
  medzeru alebo rozpor. Nie je tu zápis do grafu ani sieťový mechanizmus.
- **COLNÍK, ENVOY, oprávnenia**: ich existujúce cesty sa nemenia. Audítor
  neudeľuje oprávnenia ani nenahrádza potvrdenia. Existujúci samostatný
  pracovný postup pre úplne neznámu jednoduchú definíciu zostal nezmenený.
  Zamietnutie na auditovanej ceste do ENVOY neprechádza.

## Podklady a úsudok

Kontrakt vracia `claims`, `evidence`, `rules_applied`, `gaps`, jazyk a verdikt.
`Prečo takto?` / `Why this answer?` ukáže podklady **poslednej auditovanej
odpovede v tej istej relácii**, nie dodatočne vymyslené odôvodnenie.

Okrem priamych uložených podkladov je podporovaná otázka na kategóriu
(`Do akej kategórie patrí …?`), s jedným pravidlom na dve výslovné
taxonomické väzby typu „je druh“, využívajúcim rozpoznanie členstva TECHNIC.
Obe premisy musia byť v tom istom jazykovom grafe. Obyčajné „patrí k“,
vlastníctvo, súvislosť ani iný vzťah nie sú taxonomický dôkaz.
Nie je to audit všetkých výstupov TECHNIC-u ani celej historickej vetvy Runtime.

## Anti-Graf: súkromné zamietnutia

Ak existuje `anti_graph.json` v dátovom priečinku danej kópie, Audítor
ho iba číta. Nie je potreba ho vytvárať pre bežné používanie. Príklad
schémy určený pre testovacie dáta:

```json
{"schema":"sirius.answer-denials.v1","denied":[
  {"language":"SK","subject":"ukážkový pojem","predicate":"je druh","value":"ukážková kategória"}
]}
```

Zamietnutie je pre konkrétne tvrdenie, nie pre celý uzol alebo človeka.
Poškodený alebo nadmerný register zastaví auditovanú odpoveď; nedá sa
obísť vypnutím kontroly pri opakovaní. Nepoužíva sa ako tréning, nič
sa automaticky nepremiestňuje zo znalostného grafu. Ručný editor a
pracovný postup schvaľovania zmien registra nie sú súčasťou tejto verzie.

## Register zmien a overenie

- Doterajšia cesta odpovedala po výbere dôkazov bez samostatnej kontroly
  a `Prečo takto?` pri nej len označilo modul. Teraz odovzdáva overený
  kontrakt a nasledujúca diagnostika ukáže skutočne použité podklady.
- `tests/test_audited_explanations.py`: pozmenený text, cudzí jazyk alebo
  téma, chýbajúca premisa, zlý smer, neschválený záznam, výslovný rozpor,
  súkromné zamietnutie, poškodený register, ohraničená oprava, ochrana
  relácie a offline nemennosť grafov.
- `tests/test_grounded_questions.py`: skúška cez skutočný RuntimeCore
  v dočasnej zdrojovej kópii. Windows panel a súkromné grafy mimo tejto
  kópie nie sú súčasťou automatickej skúšky.
