# BETA: otvorené opravy z pracovného rozcestníka

Základ je Windows BETA po PR #82. Táto vetva nemení uložené grafy používateľa ani nevykonáva synchronizáciu na plochu.

| Oblasť | Čo sa overuje v SK a EN |
| --- | --- |
| Sklo | Definícia, vstupné suroviny bežného sodnovápenatého skla a oxidy v hotovom plavenom skle sú rôzne otázky. Bez podkladu o surovinách odpoveď nepoužije oxidy ako náhradu. |
| Identita | Meno SIRIUS-u patrí do vlastného profilu, nie do technologického postupu. Otázka na inú osobu či vec sa nepresmeruje na profil. |
| Porovnanie | Magnetizmus a elektromagnetizmus sa porovnajú s doloženým vzťahom rozsahu. Samotné dve definície nestačia na doloženie rozdielu. Pri chémii a fyzike sa porovná predmet skúmania; diakritické varianty sa zjednotia iba pri doloženej totožnosti. |
| Krokodíl | Všeobecná otázka nepoužije záznam o morskom druhu ako náhradu. Používateľ môže vybrať presný význam. |
| Kuchyňa a recept | Lokálne uložená explicitná veta s presným zdrojom môže doložiť zaradenie halušiek. Recept vyžaduje samostatný podklad; nadviazanie na šalát len určí, o ktorý recept ide. |
| Krátke nadviazanie po Envoy | Po overenom počte kolies sa prenesie iba otázka na počet kolies. Nová entita dostane vlastný údaj a zdroj, nie starý počet ani súhlas. |

Pred nasadením: schváliť PR, potom aktualizovať plochu osobitne a ručne overiť nový výstup v paneli. Lokálna slučka HTTP testuje doručenie nového obsahu a zdroja, nie natívne vykreslenie Windows okna ani zotavenie po jeho časovom limite.

Doplnenie po skúške na ploche: „Ako ho pripraviť?“ zachová pojem z predchádzajúcej definície aj vtedy, keď formulácia definície nezodpovedá kuchárskemu slovníku. Otázka bez predchádzajúcej témy vyžiada spresnenie. Všeobecná príprava nepoužíva vetvu receptov; bez doloženého postupu systém nepoužije definíciu ani neodošle zámennú otázku do Envoy.

Envoy pre recept: pri známom jedle a chýbajúcich krokoch ponúkne kontrolu presného článku na Wikipédii. Až po ÁNO tej istej relácie načíta článok. Definícia, neúplné kroky a iný článok nie sú recept. Podložený recept zobrazí so zdrojom bez automatického uloženia. Ak Wikipédia recept nemá, výsledok zostane otvorene nedoložený.
