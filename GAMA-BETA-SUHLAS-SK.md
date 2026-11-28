> **Cieľ nasadenia:** patch v `patches/` je overený proti aktualizovanej pracovnej
> inštalácii BETY s INŠPEKTOROM GENERÁLOM. Koreňový orchestrátor tohto GitHub
> repozitára je historická verzia. Nenahrádzajte ho celým lokálnym orchestrátorom.
> Pred aplikovaním na inú inštaláciu použite `git apply --check`.
> Samotné pridanie modulov do tohto stromu most nespúšťa; nasadená pracovná
> inštalácia používa zapojenie a ukončenie mosta z priloženého patchu.

# GAMA – BETA: súhlas na jeden dotaz (Windows preview)

Táto zmena prepája desktopový testovací panel GAMA s lokálnou BETOU na tom istom PC.
Android rozhranie ani spojenie cez LAN táto zmena nepridáva. Zdieľané tajomstvo
overuje spárovaného klienta, nie totožnosť človeka. PIN a biometria nie sú implementované.
Používateľ s prístupom k párovacím súborom má prístup aj k povereniu klienta.

## Správanie

1. Tlačidlo **Čítať z BETA** skontroluje aktuálny profil a obmedzený režim GAMA.
2. Prvý dialóg ukáže pojem, akciu, cieľ a platnosť najviac 60 sekúnd.
   Odmietnutie nič neodošle. Nové zadanie zneplatní staré miestne potvrdenie.
3. BETA overí podpis, spárované zariadenie a vlastnú politiku oprávnení.
   Podporovaná je iba akcia `kg.read.sk` nad slovenským lokálnym grafom.
4. BETA pripraví výsledok v pamäti. Prvá odpoveď obsahuje iba pripravenosť,
   identifikátor a jednorazové poverenie na výsledok, nie samotný výsledok.
5. Druhý dialóg v GAME žiada súhlas na načítanie a zobrazenie výsledku.
   Odmietnutie výsledok zneplatní. BETA pred vydaním znovu preverí oprávnenia.

Požiadavka je viazaná na zariadenie, reláciu, pojem, akciu, cieľ a identifikátor.
Staré potvrdenie, zmenená požiadavka, opakovaná správa a spotrebované poverenie
sa odmietnu. Reštart BETY zneplatní rozpracované sieťové súhlasy; GAMA ich neukladá.
Podpisy chránia aj odpovede a ich priradenie ku konkrétnej správe.

Most počúva iba na `127.0.0.1:8766`. Staré rozhranie `/v1/kg/entity` nie je dostupné.
Bez párovacieho súboru sa most BETY neotvorí. Profil v konfigurácii BETY je jej
vlastné rozhodnutie: hodnota poslaná klientom ho nemôže nahradiť.

## Jednorazové spárovanie originálov

Najprv aplikujte oba patche a ukončite obe aplikácie. Nasledujúci blok patrí
do PowerShellu. Nič nevypíše z tajného kľúča a odmietne prepísať existujúce spárovanie.
Vyberá sa profil OWNER iba pre jeden spárovaný lokálny klient s oprávnením čítania grafu.

```powershell
$gamaFile = 'C:\SIRIUS_GAMA\private-data\beta-bridge.json'
$betaFile = 'C:\SIRIUS_BETA_TESTS\beta-python-fa7e70e2cd724c0eb7078d8b9c80f94c\private-data\gama-bridge.json'
if ((Test-Path -LiteralPath $gamaFile) -or (Test-Path -LiteralPath $betaFile)) { throw 'Sparovanie uz existuje. Nic neprepisujem.' }
$keyBytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($keyBytes)
$rng.Dispose()
$pairKey = -join ($keyBytes | ForEach-Object { $_.ToString('x2') })
$deviceId = [guid]::NewGuid().ToString()
$devices = @{}
$devices[$deviceId] = @{ key=$pairKey; profile='OWNER'; restricted=$false; permissions=@('kg.read.sk') }
New-Item -ItemType Directory -Force -Path (Split-Path $gamaFile),(Split-Path $betaFile) | Out-Null
@{ device_id=$deviceId; key=$pairKey } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $gamaFile -Encoding UTF8
@{ enabled=$true; devices=$devices } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $betaFile -Encoding UTF8
Remove-Variable pairKey,keyBytes,devices
```

Párovacie súbory neposielajte na GitHub ani do chatu. Priečinok `private-data`
je v oboch projektoch ignorovaný Gitom. Pri archíve aplikácie ho vynechajte.
Most používa existujúce spustenie BETY ikonou SIRIUS. Panel GAMA spustite
z koreňa `C:\SIRIUS_GAMA` príkazom `python -B -X utf8 gama_dev_panel.py`.
Pre ľubovoľné iné pracovné kópie možno cesty nastaviť premennými
`SIRIUS_GAMA_PAIRING_FILE` a `SIRIUS_BETA_PAIRING_FILE` v ich spúšťacej relácii.

## Audit a hranice skúšky

BETA zapisuje do `private-data/gama-bridge-audit.jsonl` identifikátor zariadenia,
identifikátor požiadavky a rozhodnutie. Názov pojmu, výsledok, kľúč ani poverenie
výsledku do auditu nepatria. Prenos je lokálny HTTP s podpisom, nie šifrované
spojenie pre sieť. Most vykonáva iba čítanie; internetové vyhľadávanie a učenie
nie sú súčasťou tohto protokolu. Označenie zdroja `BETA local KG` nie je úplná
proveniencia jednotlivých tvrdení.

Automatické testy preverujú protokol, HTTP, jadro BETY a skutočné callbacky
desktopového panela s programovo zvoleným ÁNO/NIE. Manuálny test používateľa
a Android zostávajú samostatnými krokmi pred tvrdením o plnom nasadení.
