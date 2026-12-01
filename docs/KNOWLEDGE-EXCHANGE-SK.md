# Spoločný formát BETA ↔ GAMA, verzia 1

Spoločný formát a lokálne adaptéry sú zavedené. Windows aj Android 0.1.5 majú import s náhľadom, súhlasom a trvalým uložením. Skúška malého balíka a offline odpovede na Redmi 13C prešla. [Aktuálny stav a ďalší bod](WORK-CHECKPOINT-20261201.md). Mobilná sieť, vzdialené párovanie a jednoduché automatické prevzatie ešte nie sú implementované.

Obe strany používajú obsahovo totožný `sirius_knowledge_exchange.py`. Existujúci graf BETY a školský/vodný formát GAMY zostávajú podporované cez adaptéry; pracovné grafy sa neprepisujú do nového interného formátu.

## Kontrakt

| Pole | Význam |
| --- | --- |
| `format` | Presne `sirius-knowledge-exchange`. |
| `schema_version` | Celé číslo `1`; nie verzia APK ani vydania balíka. |
| `graph_id`, `language` | Identita grafu a jazyk `sk` alebo `en`. Sú súčasťou ID aj kontrolného súčtu. |
| `entities` | Mapa stabilného ID na kanonický názov a pôvodné JSON atribúty. |
| `relation_types` | Mapa stabilného ID na presný názov vzťahu. `ma` a `má` sú oddelené hodnoty. |
| `edges` | Odkazy `source`, `relation`, `target`, pôvodné texty `source_name`, `target_name` a pôvodné `metadata`. |
| `checksum` | SHA-256 kanonického obsahu bez poľa checksum. Kontrola konzistencie, nie podpis vydavateľa. |

ID sú desiatkové reťazce odvodené z identity grafu, jazyka, typu a názvu, číselne v rozsahu presnom aj pre JavaScript. Poradie vstupov ID nemení. Prípadná kolízia spôsobí odmietnutie, nie zlúčenie údajov. Zmena názvu vytvára inú identitu; premenovanie a mazanie tento krok nesynchronizuje.

Text hrany sa uchováva oddelene od kanonického kľúča entity. Zápis ako `30 mA` sa pri prenose nemení na `30 ma`. Hodnoty atribútov ostávajú v pôvodnom JSON type. Chýbajúci zdroj sa označí ako chýbajúci; názov projektu sa nevydáva za pôvodný zdroj faktu.

Export pôvodných balíkov GAMY zachováva natívne ID, zobrazovaný názov a aliasy v atribúte `sirius_gama`, údaje o zdroji a natívnom vzťahu v metadátach hrany. Tieto údaje zostanú zachované aj pri prechode BETOU.

## BETA – lokálne API

Existujúci `KGExportImport5` má nové metódy:

```python
package = adapter.export_exchange(language="sk", graph_id="sirius_beta")
preview = adapter.preview_exchange(package, language="sk", graph_id="sirius_beta")
result = adapter.import_exchange(
    package, language="sk", graph_id="sirius_beta",
    approved=True, expected_checksum=preview["checksum"],
)
```

Import je **pridávací**: nemaže ostatné fakty a neprepisuje konfliktnú hodnotu. Pri konflikte atribútu, metadát alebo normalizácie vzťahu odmietne celý import. Najprv pripraví kandidáta a preverí existujúce pravidlá jadra, potom pod zámkom vymení dátové štruktúry. Import mení graf v pamäti; uloženie na disk je osobitný explicitný krok cez existujúci exporter. Výmena rešpektuje zámok jadra; tento krok nepreukazuje bezpečnosť každého starého čitateľa grafu počas súbehu v produkčnom orchestrátore.

Volajúci naďalej zodpovedá za oprávnenia a príslušné UI/potvrdenia. Nové API nie je samo pripojené na panel, COLNÍKA ani ENVOY a nič nespúšťa na diaľku.

## GAMA – lokálne API

Verejná importná cesta `runtime_mobile.knowledge_packs.pack_manager.pack_manager.PackManager` zostáva zachovaná; deleguje na jedinú novú aktívnu implementáciu úložiska.

```python
preview = manager.preview_exchange(package)
result = manager.import_exchange(
    package, approved=True, expected_checksum=preview["checksum"],
    expected_previous_checksum=preview["previous_checksum"],
)
returned = manager.export_exchange("sk")
answer = manager.query_knowledge("slnko", "je", language="sk")
```

Jedna spravovaná výmenná snímka na jazyk má samostatný názov `sirius_exchange_sk` alebo `sirius_exchange_en`, mimo dodaných školských/vodných súborov. Iná identita grafu nesmie túto snímku potichu nahradiť. Staršia náhľadová verzia nesmie prepísať novšiu snímku. Opakované vloženie rovnakého obsahu je bez novej zmeny.

Prvý a každý nový obsah vyžaduje výslovný súhlas viazaný na kontrolný súčet. Pred aktualizáciou sa uchová predchádzajúci platný balík; aktívny súbor sa vymieňa atomicky. `restore_previous` tiež vyžaduje schválený obsah a očakávanú aktuálnu verziu. Zámok serializuje operácie jednej inštancie; viac nezávislých zapisujúcich procesov nie je podporovaný režim.

Natívny export GAMY:

```python
package = manager.export_bundled_exchange(
    "gama_school_kg", "kg.school.sk", graph_id="gama_school"
)
```

Priamy dotaz podporuje SK aj EN výmenný graf. Existujúci mobilný prirodzený router stále spracúva podporované slovenské formulácie; plný anglický router nebol pridaný. Prenesený slovenský graf sa používa v tej istej otázkovej ceste pred dodaným školským balíkom, ak nájde odpoveď alebo nejednoznačnosť. Chýbajúca odpoveď dovolí pôvodný fallback.

## Validácia a hranice

Odmietajú sa chybné ID/referencie, duplicitné hrany a JSON kľúče, nepodporovaná schéma, nesprávny checksum, nečíselná priorita, neplatné metadáta, NaN/Infinity, únik cesty a neplatné školské grafy. Limity: 16 MiB, 50 000 entít, 100 000 hrán a hĺbka JSON 24. Chýbajúci checksum starých dodaných balíkov sa môže dopočítať pre spätnú kompatibilitu; nový výmenný kontrakt ho vyžaduje.

Žiadny checksum nedokazuje dôveryhodnosť pôvodu. Pri budúcom importe zo siete treba overiť zariadenie/vydavateľa a existujúce oprávnenia a súhlasy, pridať bezpečný transport a UI. Tento testovací krok tiež nevytvára filter osobných údajov pre verejný hromadný export. Skutočné grafy sa nesmú automaticky publikovať.

Lokálna kompatibilita, Android úložisko a základný import boli overené. Rozšírené fyzické negatívne testy a bezpečný sieťový prenos zostávajú otvorené. Toto nie je hotová mobilná synchronizácia.
