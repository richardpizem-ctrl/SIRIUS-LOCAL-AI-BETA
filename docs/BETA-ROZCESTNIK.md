# SIRIUS LOCAL AI BETA: Rozcestník

## Míľnik BETY — otvorené a hotové k 7. decembru 2026

**Cieľ:** SIRIUS odpovedá na prirodzene formulované otázky v SK aj EN. Najprv využije správny lokálny podklad pre pojem a požadovaný údaj. Ak podklad chýba, ponúkne ďalší krok bez hádania a bez automatického prístupu na web.

### Hotové a overené

- [#42](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/42), [#44](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/44), [#47](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/47): základ spracovania otázok podľa pojmu a požadovaného údaja, ochrana pred chybnými aliasmi a lokálne vyhľadanie latinských názvov prvkov. Neznamená to pokrytie každej parafrázy ani každého údaja v grafe.
- [#43](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/43): Professor pri práci na pozadí odfiltruje časť návodov a definičných útržkov. Priorita konkrétnej otázky a odovzdanie chýbajúceho údaja na spracovanie sú samostatné otvorené body.
- [#45](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/45), [#48](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/48): panel sprístupní podklad; pri novom poznatku z Envoya sa zaznamená skutočný článok a URL, ak boli zistené. Staré záznamy sa spätne nedohadujú. Dohľadateľný pôvod nie je nezávislé overenie.
- [#49](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/49) až [#53](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/53): lokálny opis SIRIUS-u, odlíšenie otázky o SIRIUS-e od otázky na tému, tematické prehľady a príčinné vysvetlenia vrátane anglických tvarov slovies bez straty podmienok.
- [#54](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/54): v SK/EN oddelená definícia vzduchu, zloženie a vznik zemskej atmosféry. Základ na ploche: [`1a4dbae`](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/commit/1a4dbae09bf43e2921590cc08c4f9e9ba42ae67f). Pri tejto synchronizácii prešlo 195 Windows testov a korpus 106 pôvodných entít (74 SK, 32 EN); oba grafy a ikona zostali zachované.

### Otvorené — poradie najbližšej práce

1. **Živá otázka má prednosť pred Professorom na pozadí.** **PR [#55](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/55) otvorený:** 197 automatických testov v izolovanej kópii (Linux), korpus 106 entít, SK/EN panel a prednosť pri príprave aj exporte. Zlúčené a nasadené na ploche z `f75e909`. Prešli 4/4 GitHub kontroly pred aj po zlúčení a 197 testov v oddelenej Windows kópii. Ikona aj oba grafy zostali nezmenené. Pri použití gyroskopu v aktuálnom lokálnom grafe stále chýba podklad; ponuka cieleného Envoya patrí do bodu 2. Pri známej téme bez odpovede najprv cielene a časovo ohraničene preveriť lokálny graf a súvisiace podklady pre konkrétny údaj. Skúška: počas práce na pozadí položiť otázku na použitie gyroskopu; lokálny podklad má mať prednosť a použitie sa nesmie zameniť za fungovanie alebo definíciu. Medzeru neprechádzať opakovane bez nového podkladu.
2. **Cielený Envoy pri chýbajúcom údaji.** **PR [#56](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/56) otvorený:** 204 testov v izolovanej kópii (Linux), korpus 106 entít, SK/EN panel a offline odpoveď po reštarte. Skutočné verejné články o gyroskope poskytli podklad na použitie v oboch jazykoch. GitHub: všetky štyri kontroly prešli (Windows source preview a výmena znalostí na Python 3.10 aj 3.12); zlúčené a nasadené na ploche z `6088753`. Po zlúčení prešli 4/4 kontroly aj 204 testov v oddelenej Windows kópii. Na čítanej kópii živého grafu sa pri gyroskope zobrazila cielená ponuka a NIE ju zrušilo bez webu. Ikona aj oba grafy zostali nezmenené. Ak je téma jednoznačná a chýba práve žiadaný podklad, ponúknuť hľadanie podľa témy aj typu otázky. Nie pri nejednoznačnosti, chybe načítania či zamietnutí Audítorom. Skúšky SK/EN: lokálny výsledok bez ponuky; NIE a ďalšia otázka rušia čakajúci súhlas; ÁNO spustí iba dané vyhľadanie. Overiť presný zdroj a opätovnú odpoveď inou formuláciou offline po reštarte; bez výsledku nepridávať nepodložené tvrdenie. Na ploche po reštarte otázka „Na čo slúži gyroskop?“ použila uložený podklad bez ďalšej výzvy na Envoy; panel zobrazil C1, E1 aj presnú URL článku.
3. **Doložené alternatívne názvy.** **PR [#57](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/57) otvorený:** 209 testov v izolovanej kópii (Linux), korpus 106 entít, SK/EN panel a použitie pôvodného zdroja pod iným názvom po reštarte. Fázová premena, chybný alias a konkurenčný záznam sa odmietajú. GitHub: všetky štyri kontroly prešli (Windows source preview a výmena znalostí na Python 3.10 aj 3.12); zlúčené a nasadené na ploche z `d33fd76`. Po zlúčení prešli 4/4 kontroly aj 209 testov v oddelenej Windows kópii. Na čítanej kópii živého grafu obidva slovenské názvy použili ten istý podklad bez webu, poznatok o gyroskope zostal dostupný; EN osobný graf ešte nemá heslo acetic acid. Ikona aj oba grafy zostali nezmenené. Najprv po offline reštarte overiť, či sa odpoveď na „Čo je chemický dej?“ skutočne uložila. Až potom skúsiť získaný podklad pod doloženým alternatívnym názvom „chemická premena“, pri bežnej definícii aj pri otázke kontrolovanej Audítorom. Samotný výsledok vyhľadávania nie je dôkaz totožnosti; negatívne skúšky: „fázová premena“ a „kvetináč“ vs. „Kvetnica“. V živom Windows paneli potvrdené: otázka „Čo je chemická premena?“ použila uložený podklad pre „chemický dej“ bez novej výzvy na Envoy a v detaile oddelila školský zdroj pomenovania od článku pod C1/E1. Protiskúška na čítanej kópii živého SK grafu: Audítor zamietol kvetináč → Kvetnica (Poprad) s dôvodom `alias_topic_mismatch`; nevydal žiadne tvrdenie a nevolal Envoy. Chemickú premenu zároveň schválil z uloženého podkladu pre chemický dej.
   - **Doplnenie po skúške na ploche:** Otázka alias odmietla, no učenie navrhlo definíciu kvetináča pod Kvetnica (Poprad). Spresnenie „Myslím kvetináč, nádobu na pestovanie rastlín“ nesprávne smerovalo do Envoya. [PR #58](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/58) kontroluje identitu pred návrhom aj pred zápisom po súhlase; spresnenie zostáva bez zápisu a bez siete. Prešlo 215 automatických skúšok v kópii (panel SK/EN, 106 existujúcich entít). Zlúčené do `53d800f`; všetky štyri kontroly po zlúčení zelené. Nasadené na ploche po 215 testoch vo Windows. Ikona a oba grafy zostali nezmenené; existujúci chybný alias sa neodstraňoval.
   - **Oprava historickej väzby:** [PR #59](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/59) opravuje pri štarte iba presnú chybnú väzbu `kvetináč → Kvetnica (Poprad)`, zálohuje pôvodný SK graf a v prípade chýbajúceho záznamu pridá používateľovu definíciu. Na kópii živého grafu dva offline štarty vrátili správnu definíciu; ostatné záznamy aj EN graf zostali nezmenené. 220 testov vo Windows, 106 entít, štyri kontroly PR zelené. Zlúčené a nasadené na ploche ako `eb40463`; po reštarte overené na ploche: SIRIUS odpovedal správnou definíciou z lokálneho grafu, bez ponuky Envoy, a v zdroji C1/E1 označil podklad ako `[používateľ]`.
   - **Názvy so zátvorkami:** [PR #60](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/60) zachová celý kvalifikovaný názov v SK/EN. Jednu chýbajúcu koncovú zátvorku doplní iba pri jednoznačnom presnom miestnom kľúči bez aliasu. Holý názov s miestnymi kandidátmi vyžiada spresnenie; skomolený neznámy názov sa neposiela do Envoya. 225 Windows testov a 106 entít; čítanie živého SK grafu potvrdilo správne oddelenie Kvetnice a kvetináča. Zlúčené do `ead3b02`, po zlúčení všetky štyri kontroly zelené. Nasadené na existujúcu ikonu; oba živé grafy a ikona sa nezmenili. Po reštarte overené na ploche: `Kvetnica (Poprad)` odpovedá z existujúceho SK záznamu, bez novej ponuky Envoy. Starý záznam korektne uvádza „článok nezaznamenaný“.
   - **Použitie a nájdené články:** [PR #61](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/61) odlišuje účel od opačného smeru vzťahu a od otázky na konkrétnu dvojicu. Pri páke použije doloženú vetu o účele z miestneho grafu; pri chýbajúcom vzťahu neprisudzuje nepravdivosť ani neposiela vetu do Envoya. Pri `mechanický stroj` zobrazí výsledky bez potvrdenej zhody ako samostatné neoverené návrhy, bez zápisu či premenovania. 229 Windows testov, 106 existujúcich entít, živý SK graf iba čítaný. Zlúčené do `1b4f2dd`, po zlúčení všetky štyri kontroly zelené. Nasadené na existujúcu ikonu; oba živé grafy a ikona sa nezmenili. Po reštarte overené na ploche: účel páky odpovedá z uloženého podkladu s presnou URL a opačná otázka priznala chýbajúci vzťah bez Envoya. Slovenské hlášky: [PR #62](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/62) odstraňuje doslovné kódy znakov z oboch dotknutých hlášok a zrozumiteľne rozlišuje nejasnú dvojicu, chýbajúci vzťah medzi známymi pojmami a chýbajúci údaj pri opačnom dopyte. Regresné skúšky overujú diakritiku v odpovedi aj v detaile zdroja. 230 Windows testov a 106 entít; čítanie živého SK grafu potvrdilo správne hlášky aj zachovanie zdroja pri účele páky. Zlúčené do `992ec91`; všetky štyri kontroly po zlúčení zelené. Nasadené na existujúcu ikonu; oba živé grafy a ikona sa nezmenili. Reštart a skúška v živom paneli ešte neoverené.
4. **Overovanie tvrdení.** „Je pravda, že…?“ / „Is it true that…?“ nesmie zmeniť formuláciu na pojem „pravda“. V SK/EN potvrdiť približne 78 % dusíka v suchom vzduchu, opraviť tvrdenie o 78 % kyslíka a pri chýbajúcom dôkaze priznať, že sa tvrdenie nedá overiť. Zopakovať s inými entitami, nie len so vzduchom.

### Podmienky dokončenia

- Skúšať v oddelenej kópii, s novými formuláciami v SK aj EN, aspoň 100 existujúcimi entitami a negatívnymi prípadmi. Nevkladať do grafu každú variantu otázky.
- Pri každej oprave uviesť reprodukciu, konkrétnu zmenu, výsledky a limity overenia. Po najmenej 50 úspešných automatických testoch otvoriť PR s aktualizáciou tohto stavu. Zlúčenie samostatne; plochu aktualizovať až po zlúčení a kontrole, bez prepisu ikonky či lokálnych grafov.
- E-mail je budúci smer BETY, nie súčasť míľnika. GAMA je mimo rozsahu.


## Dokončené: dohľadateľný pôvod poznatkov z Envoya

**Stav: hotové v [PR #48](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/48).** [Tlačidlo „Zobraziť zdroj“](https://github.com/richardpizem-ctrl/SIRIUS-LOCAL-AI-BETA/pull/45) už sprístupňuje uložený podklad pod odpoveďou. PR #48 doplnil aj identitu článku, z ktorého ten podklad prišiel.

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
