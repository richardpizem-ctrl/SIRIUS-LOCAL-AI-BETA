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

[Predchádzajúce kroky a testy BETY a GAMY](WORK-CHECKPOINT-20261201.md)
