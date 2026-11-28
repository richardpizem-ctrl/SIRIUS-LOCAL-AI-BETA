from datetime import datetime
import json
import os

KG_FILE = "autosave_kg.json"
QUARANTINE_FILE = "COLNIK-6.x/envoy/quarantine/professor_staging.json"

print("=" * 65)
print(
    "       HLASENIE PROFESORA PRE VELITELA STANICE SIRIUS"
)
print(f"       Vygenerovane: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}")
print("=" * 65)

# 1. Kontrola hlavneho vedomostneho grafu
if os.path.exists(KG_FILE):
  try:
    with open(KG_FILE, "r", encoding="utf-8") as f:
      kg = json.load(f)
    kg_ver = kg.get("kg_version", "N/A")
    all_ents = kg.get("entities", {})
    all_rels = kg.get("relations", [])

    prof_ents = {
        k: v.get("attributes", {}).get("nazov", k)
        for k, v in all_ents.items()
        if v.get("attributes", {}).get("stav") == "obohatené_cez_profesor"
    }

    prof_rels = [
        r
        for r in all_rels
        if r.get("source") in prof_ents or r.get("target") in prof_ents
    ]

    print(f"\n[STAV VEDOMOSTI V AUTOSAVE_KG]")
    print(f"  * Aktualna verzia grafu: {kg_ver}")
    print(f"  * Celkovy pocet entit:    {len(all_ents)}")
    print(f"  * Celkovy pocet relacii:  {len(all_rels)}")
    print(
        f"  * Schvalenych faktov od Profesora: {len(prof_rels)} (v {len(prof_ents)} entitach)"
    )

    if prof_rels:
      print("\n[POSLEDNE NAUCENE FAKTY V GRAFE]:")
      for r in prof_rels[-10:]:
        print(f"   [+] {r['source']} -> {r['relation']} -> {r['target']}")
    else:
      print("\n[INFO] Zatial ziadne fakty nepresli plnou 3-cyklovou previerkou.")
  except Exception as e:
    print(f"[CHYBA PRI CITANI KG]: {e}")
else:
  print(f"[VAROVANIE] Subor {KG_FILE} nebol najdeny.")

# 2. Kontrola karanteny (co caka na schvalenie)
print("\n" + "-" * 65)
if os.path.exists(QUARANTINE_FILE):
  try:
    with open(QUARANTINE_FILE, "r", encoding="utf-8") as f:
      quarantine = json.load(f)
    items = quarantine.get("items", {})
    print(f"[STAV KARANTENY (CAKAJUCE ULOVKY)]: {len(items)} poloziek")
    if items:
      print("   Ukazka kandidatov (overovacie cykly):")
      for k, v in list(items.items())[:8]:
        print(
            f"   - [{v.get('cycles', 0)}/3 cyklov] {v.get('source')} ->"
            f" {v.get('relation')} -> {v.get('target')} ({v.get('status')})"
        )
  except Exception as e:
    print(f"[CHYBA PRI CITANI KARANTENY]: {e}")
else:
  print("[INFO] Karantena je zatial prazdna.")

print("=" * 65)
print("Koniec hlasenia.\n")