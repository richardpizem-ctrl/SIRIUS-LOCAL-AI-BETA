# SIRIUS BETA ↔ GAMA — stav k 1. decembru 2026

## Hotové a overené

- Spoločný výmenný formát v oboch repozitároch: stabilné ID, jazyk a identita grafu, presné názvy vzťahov, metadáta, zdroje a kontrolný súčet. Lokálne adaptéry podporujú oba smery; nejde o automatickú sieťovú synchronizáciu.
- BETA: náhľad a výslovne potvrdený export vybraného pojmu do samostatného súboru. Existujúci graf sa nemení. Prídavný import do grafu kontroluje súhlas, checksum, identitu a konflikty.
- Windows GAMA: náhľad → schválenie → trvalé lokálne uloženie. Odpoveď z importovaného balíka bola overená aj po opätovnom spustení.
- Android 0.1.5: výber lokálneho JSON, náhľad, schválenie a uloženie do súkromného priestoru aplikácie. Opravené nesprávne názvy initializerov Vision/Sandbox a import normalizéra Schoolwork.
- Zostavený ARM64 debug APK `SIRIUS-GAMA-0.1.5-initfix-20261201-test.apk`: SHA-256 `6e4769b8fee9410c2e89389dabef4aa0371b8a597bcf4cf0046fad5a60556181`. Skontrolovaná identita `org.siriuslocalai.siriusgama`, versionCode 1024105, rovnaký podpis ako predchádzajúci APK v build cache a obsah APK. Toto nie je nové verejné stabilné vydanie.
- Richard na Redmi 13C aktualizoval aplikáciu, ukázal funkčné rozhranie a odpoveď o fotosyntéze, importoval malý SK balík (3 entity, 2 vzťahy) a získal odpoveď o Slnku. Následná snímka ukazuje rovnaký poznatok v režime lietadlo. Nejde o dôkaz spoľahlivosti všetkých Android zariadení alebo sieťového prenosu.
- Spojené zdroje pred publikovaním: **112 testovacích metód, 1 697 podprípadov, 0 zlyhaní**. Úplný lokálny roundtrip zahŕňal 820 SK a 840 EN vzťahov overovanej snímky. Súkromné grafy a pracovné súbory nie sú súčasťou tejto zmeny. JNI/Kivy hranice boli v automatických testoch simulované; fyzická skúška je uvedená osobitne.

## Nasledujúci bod — jednoduché prevzatie poznatkov

**„Prevziať poznatky z BETY“ → náhľad → potvrdenie.** Používateľ nemá ručne kopírovať, premenovávať ani hľadať JSON v priečinkoch. Dnešný ručný import je technicky overený medzikrok. Tento jednoduchší postup ešte nie je implementovaný. Najprv pripraviť v testovacej kópii, zachovať náhľad a súhlas viazaný na konkrétny obsah.

## Otvorené body a hranice

- Opraviť kvalitu uložených viet o Slnku v zdrojovom grafe. Prenos zachováva aj neúplný pôvodný text; nič si nedopĺňa.
- Navrhnúť a overiť autentifikovaný, šifrovaný mobil-PC transport. Existujúci loopback HTTP most neotvárať do LAN. Checksum nie je podpis vydavateľa.
- Rozšíriť bežné otázky v Android paneli o EN a preveriť väčšie balíky na telefóne. Formát má lokálne testy SK aj EN, panel zatiaľ používa slovenský graf.
- Zrušenie importu, expirácie, poškodené súbory a neskoré callbacky majú automatické testy; ich úplná fyzická Android matica ešte nebola doložená.
- Žiadny cudzí LLM ani LM Studio sa nepridával. Prenos uložených poznatkov nie je všeobecné porozumenie. MIDI zostáva mimo tejto zmeny.

## BETA: otázky podľa témy a požadovaného údaja (2026-12-05)

- Rozlíšiť pojem, druh otázky a smer vzťahu. Pre definíciu, použitie, materiál, zloženie a fungovanie použiť iba podklad zodpovedajúceho typu. Protónové číslo a značka idú priamo do lokálnej periodickej tabuľky.
- Regresné otázky: „Protonove cislo kyslik“, „Čo sú husle?“, „Z čoho sú vyrobené husle?“, „Čo sa vyrába z dreva?“, „Z akého mlieka sa vyrába syr?“ a nadväzujúce „Čo sa z nich vyrába?“. Zachovať smer výrobok → materiál vs. materiál → výrobky. Pri nejasnom zámene vypýtať spresnenie.
- Ak údaj chýba, nepoužiť definíciu či kategóriu ako náhradnú odpoveď ani neposielať útržok vety do Envoyu. Pri novom neznámom pojme zostáva existujúci súhlas s overením.
- Overenie: najmenej 100 skutočných pojmov z distribuovaných SK a EN grafov. Testy rozlišujú pozitívne podklady, chýbajúce údaje, nejednoznačné názvy, smer a nadväzovanie. Pokrytie neznamená, že graf pozná každú vlastnosť.

## BETA: kvalita tém Professora (2026-12-05)

- V distribuovaných grafoch sa návody nachádzajú aj ako uzly, nielen ako text v atribúte `kroky`. Pasáže pri Mesiaci, Marse a metáne sú ciele definičných vzťahov, nie samostatne opísané pojmy.
- Nečinný Professor preskakuje viacbodové postupy a nepoužíva ich ako fakty pri tvorbe nových vysvetlení. Pri definičných pasážach rozhoduje aj použitie uzla v grafe: text, ktorý je len koncom definície jedného pojmu, bez vlastných znalostí, nie je samostatná téma. Samotná definícia zostáva dostupná pri pôvodnom pojme. Samostatne používané alebo chránené pojmy sa týmto pravidlom nevyradia.
- Iba čítanie a výber tém: bez migrácie, prepisu existujúcich vysvetlení, odstraňovania uzlov, zmeny bežných otázok alebo nového zápisu relácie pre rosu. Ani označenie `definition_only` nepotvrdzuje vecnú správnosť pôvodného textu.
- Porovnanie na distribuovanej snímke: SK 1 222 → 995 tém vo fronte, EN 901 → 698. Mimo fronty navyše 224 SK a 203 EN definičných pasáží a 3 SK záznamy postupov. Ďalšie nájdené záznamy už odfiltrovali staršie pravidlá alebo nemali podklad.
- Otvorené: preskúmať existujúce uložené vysvetlenia s nekvalitnými podkladmi a pripraviť bezpečnú migráciu existujúcich návodov do dokumentov s náhľadom zmien.

## Testy priamo z repozitára

Z koreňa repozitára: `python -B -m unittest discover -s tests -p "test_knowledge_exchange.py" -v`.
GAMA navyše: `python -B -m unittest discover -s tests -p "test_android_documents.py" -v` a `python -B -m unittest discover -s tests -p "test_package_initializers.py" -v`.
Tieto testy používajú syntetické dáta a dočasné úložiská, nepotrebujú osobné grafy ani druhý repozitár. Sú menším opakovateľným podmnožinovým testom vyššie uvedenej integračnej skúšky.
