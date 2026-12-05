# SIRIUS LOCAL AI BETA: Rozcestník

## Ďalšia priorita: dohľadateľný pôvod poznatkov z Envoya

**Stav: naplánované.** [Tlačidlo „Zobraziť zdroj“](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/45) už sprístupňuje uložený podklad pod odpoveďou. Ďalší krok je uchovať aj identitu článku, z ktorého ten podklad prišiel.

- Pri novom poznatku uložiť typ alebo poskytovateľa zdroja, názov článku a presnú URL článku, ktorý Envoy skutočne použil. Čas uloženia je voliteľný.
- V detaile zdroja zobraziť tvrdenie (C1), jeho podklad (E1) a zaznamenaný článok. Otvorenie detailu nesmie vyvolať sieťové vyhľadávanie.
- Staré záznamy bez odkazu ponechať s označením „Uložené cez Envoy (článok nezaznamenaný)“. Žiadna spätná rekonštrukcia.
- Pôvod a stav overenia viesť oddelene. Audit opory v uloženom podklade ani samotná URL neznamenajú nezávislé potvrdenie.

### Rozdelenie úloh

Professor navrhuje vzťahy, TECHNIC odvodzuje, Audítor kontroluje oporu tvrdenia a Inšpektor rozpoznáva požiadavku na pôvod. Envoy zaznamenáva pôvod pri získaní podkladu; existujúci súhlas na vyhľadávanie a zápis sa nemení.

### Ako to overiť

V oddelenej testovacej kópii v SK aj EN overiť, že potvrdený nový poznatok po reštarte zobrazí ten istý názov a odkaz aj offline, vrátane prípadu presmerovania na skutočne použitý článok. Overiť tiež pôvodnú hlášku pri starých záznamoch a že bez potvrdenia sa nič nevyhľadá ani nezapíše. Kód a nasadenie na plochu nie sú súčasťou tohto zápisu.

#### Regresná skúška: „Čo je sneh?“ (SK)

Pozorované 5. decembra 2026: SIRIUS nemal lokálnu odpoveď. Po potvrdení „ÁNO“ Envoy načítal článok „Sneh“ zo slovenskej Wikipédie a uložil zhrnutie. Pri ďalšej otázke už odpovedal z grafu, ale detail uviedol „článok nezaznamenaný“.

- V čistej testovacej kópii bez záznamu o snehu potvrdiť vyhľadanie a overiť, že sa so zhrnutím uloží názov aj URL skutočne použitého článku.
- Reštartovať aplikáciu bez prístupu na internet, zopakovať otázku a otvoriť „Zobraziť zdroj“. Podklad E1 má obsahovať rovnaký názov a URL bez nového vyhľadávania.
- Existujúci záznam zo skúšky spätne neupravovať. Rovnakú kontrolu zopakovať aj pre anglický článok.

#### Regresná skúška: „Čo je komunita?“ (SK)

Pozorované 5. decembra 2026: Envoy uložil zhrnutie končiace skratkou „resp.“ uprostred vety. Panel verne zobrazil uložený text v odpovedi aj v podklade E1. Samotná zhoda odpovede s podkladom nepotvrdzuje, že podklad je úplný.

- V testovacej kópii reprodukovať neúplný koniec a overiť, že ho systém neuloží ani neprezentuje ako hotovú definíciu. Ak má použiteľnú úplnú časť, môže použiť len tú; inak prizná neúplný podklad. Chýbajúci text nedopĺňa odhadom.
- Overiť aj úplné vety so skratkami v SK a EN, aby sa nestrácali platné podklady.
- Zachovanie názvu a URL overovať samostatne podľa skúšky „Sneh“. Existujúci záznam o komunite pri skúške neprepisovať.

[Predchádzajúce kroky a testy BETY a GAMY](WORK-CHECKPOINT-20261201.md)
