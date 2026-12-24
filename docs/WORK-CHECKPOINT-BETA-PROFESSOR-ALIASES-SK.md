# Professor – bezpečné priradenie názvov (24. 12. 2026)

- Živá skúška PR #104: doložený vzťah pivo → voda vznikol; pri ďalšom
  schválenom vyhľadaní chmeľu Envoy vytvoril alias na chmeľ obyčajný.
  Audit predtým zámerne odmietal aj správne aliasy a návrh zostal vo fronte.
- Jednohopový alias je stále len kandidát. Vyžaduje sa nezávisle doložené
  explicitné alternatívne pomenovanie v úplnej uloženej definícii alebo
  presne vymedzený, preskúmaný zdroj pre daný subjekt a reláciu.
- Pre historický prípad chmeľu chýbal dôkaz aliasu v uloženom úryvku.
  Do dátového balíka (nie algoritmu) bol doplnený kontextový podklad
  [Plzeňský Prazdroj Slovensko, 20. 4. 2022](https://www.prazdroj.sk/media/tuzba-po-horkosti-na-slovensku-rastie):
  na výrobu piva sa používajú šištice chmeľu obyčajného.
  Nejde o tvrdenie, že všetky významy slova chmeľ sú synonymom druhu.
- Všeobecná metóda funguje aj pre nové SK/EN entity bez vkladania nových
  párov do kódu. Pri zhodnom explicitnom alternatívnom názve sa po
  schválenom Envoy vyhľadaní starší návrh prepojí automaticky offline.
  Nedoložené, viacznačné, reťazené alebo zamietnuté aliasy zostávajú v návrhoch.
- Fronta uprednostní čakajúci návrh, keď už existuje jeho názov; zmena
  cieľového zdrojového textu tiež obnoví audit. Bez nových sieťových volaní.
- Zdrojový panel ukazuje pôvodnú vetu aj podklad priradenia názvu s URL.
  Tvrdenie o materiáli je čiastočné, pokiaľ chýbajú ďalšie položky zdroja.
- Na kópii živého grafu (2022 SK entít) po jednom cykle a po reštarte
  vrátil SIRIUS vodu aj chmeľ obyčajný; počet entít sa nezmenil, sieť 0.
  Súkromný graf a fronta sa nezverejňujú. Oprava nemení živú inštaláciu.
