# Professor – návrhy nových vzťahov z uložených podkladov (SK/EN)

Základ: PR #103; 24.12.2026.

- Bez ďalšieho agenta, externého modelu alebo siete. Opatrná gramatika
  predkladá návrhy zo skutočných uložených viet, nie z podobnosti slov.
- Rozpoznáva typované vzťahy: explicitnú príslušnosť, obsah, materiál,
  použitie, tvorbu, požiadavky, výskyt a proces vzniku. Obyčajná kopula
  (je/is) sama osebe nedokazuje taxonómiu: zostáva návrhom na kontrolu.
- Pri explicitnom výrobnom zozname odlišuje suroviny od pomocného výrobného
  prostriedku, vrátane SK pádových tvarov. Podmienené, nejednoznačné, neúplné
  alebo sporné tvrdenia sa nezapisujú.
- Nezávislá kontrola v Audítorovi znovu číta pôvodnú vetu, presný názov a
  URL uloženého článku, predikát, smer, identitu oboch uzlov a možné rozpory.
  Anti-Graf, karanténa, cyklus príslušnosti, neplatná citácia alebo nejednoznačná
  identita majú prednosť. Uložený podklad nie je nezávislé overenie pravdivosti.
- Nový vzťah vzniká iba medzi bezpečne identifikovanými existujúcimi uzlami.
  Zachová sa pôvodný názov článku, URL, presná veta a stav overenia opory.
  Ak iný cieľ ešte neexistuje, zostáva v lokálnej fronte návrhov, nie vo
  faktickom grafe. Po samostatnom potvrdenom získaní cieľového pojmu sa
  čakajúci návrh prepočíta, bez ručného učenia vzťahu. Cudzí graf sa nepreberá.
- Ohraničená idle dávka 16 zdrojových tém, najprv nové alebo zmenené podklady.
  Pri živej otázke sa zápis preruší alebo vráti späť; úspešný export je atomický.
  Existujúce dáta, cache vysvetlení a zdroje zostávajú zachované.
- Lokálny zoznam „Návrhy Professora“ / „Show professor proposals“ zobrazí
  zatiaľ nezapísané kandidáty s podkladom, bez Envoy a bez automatického
  potvrdenia. Zoznam má vlastnú ohraničenú privátnu dátovú cestu.
- Ak zdroj uvádza viaceré suroviny, ale graf zatiaľ podporuje len niektoré
  väzby, odpoveď je čiastočná; presný zdroj zostáva viditeľný v audite.

## Skúšky

- tests/professor_relationship_cases.py je súčasť existujúcej
  test_professor_idle_priority.py kontroly. 200 názvovo odlišných
  syntetických SK/EN entít, skutočný idle vstup, reštart, zdroj, zápor,
  podmienky, morfológia, zoznam, chýbajúci cieľ, alias, Anti-Graf,
  karanténa, rollback pri požiadavke a chybe zápisu. Žiadny fiktívny fakt
  sa nevkladá do produkčného grafu.
- Verejné testovacie dáta a skutočný HTTP panel v izolovanej kópii; osobitné
  testy s lokálnou snímkou grafu Richarda, nikdy so živými dátami.
- Ide o ohraničenú deterministickú extrakciu, nie schopnosť vyložiť ľubovoľný
  text alebo vyhľadať nové zdroje bez súhlasu.
