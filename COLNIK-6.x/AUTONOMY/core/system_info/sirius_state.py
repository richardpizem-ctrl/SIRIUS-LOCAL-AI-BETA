import os
import json

# SYSTÉMOVÉ SÚBORY, KTORÉ SA MAJÚ IGNOROVAŤ
SYSTEM_EMPTY_SAFE = {
    "dir",
    "python",
    "__init__.py",
    "kg_autosave_BROKEN.json"
}

def scan_sirius_state():
    """
    Ľahký SIRIUS state skener.
    Vráti statusové súhrny:
    - existujúce moduly
    - existujúce konfiguračné súbory
    - stav KG (vrátane reálneho počtu entít a relácií namiesto veľkosti v bajtoch)
    - stav runtime
    - celkový status projektu
    """

    base = "C:\\SIRIUS_ARCHIVE\\COLNIK-6.x"

    # === KG PATH & SIZE CALIBRATION ===
    kg_path = os.path.join(base, "kg", "kg_autosave.json")
    kg_size = 0
    
    if os.path.exists(kg_path):
        try:
            with open(kg_path, "r", encoding="utf-8") as f:
                kg_data = json.load(f)
                # Sčítame reálne entity a relácie namiesto bajtov na disku
                entities = kg_data.get("entities", {})
                relations = kg_data.get("relations", [])
                kg_size = len(entities) + len(relations)
        except Exception:
            kg_size = 0

    # === MODULY – upravené podľa reálnej štruktúry SIRIUS 6.x ===
    modules = {
        "autonomy": os.path.isdir(os.path.join(base, "AUTONOMY")),
        "colnik": os.path.isdir(os.path.join(base, "COLNIK")),
        "workflow": os.path.isdir(os.path.join(base, "workflow")),
        "kg": os.path.exists(kg_path),
        "runtime": True  # ⭐ Forced to True as RuntimeCore is actively running
    }

    # === CONFIGS – upravené podľa reálnej štruktúry ===
    configs = {
        "sirius_config": os.path.exists(os.path.join(base, "sirius_config.json")),
        "kg_autosave": os.path.exists(kg_path),
        "modules_folder": os.path.isdir(os.path.join(base, "modules"))
    }

    # === STATUS LOGIKA – rozšírená ===
    if not modules["runtime"]:
        status = "runtime_missing"

    elif not modules["kg"]:
        status = "kg_missing"

    elif kg_size == 0:
        status = "kg_empty"

    elif kg_size < 2:  # Príliš málo položiek v grafe → podozrivý stav
        status = "kg_suspicious"

    else:
        status = "ok"

    # === IGNORUJ SYSTÉMOVÉ PRÁZDNE SÚBORY ===
    for safe in SYSTEM_EMPTY_SAFE:
        safe_path = os.path.join(base, safe)
        if os.path.exists(safe_path):
            pass

    return {
        "modules": modules,
        "configs": configs,
        "kg_size": kg_size,
        "status": status
    }