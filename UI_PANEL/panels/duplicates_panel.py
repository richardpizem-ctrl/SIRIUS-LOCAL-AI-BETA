import json
import os
import time

# Cesty k IPC dátam
from sirius_paths import IPC_DIR as CENTRAL_IPC_DIR, COLNIK_IPC_DIR as CENTRAL_COLNIK_IPC_DIR
IPC_DIR = str(CENTRAL_IPC_DIR)
IPC_COLNIK_DIR = str(CENTRAL_COLNIK_IPC_DIR)
PROPOSALS_FILE = os.path.join(IPC_COLNIK_DIR, "proposals.json")
ALT_PROPOSALS_FILE = os.path.join(IPC_DIR, "proposals.json")
COLNIK_RESPONSES = os.path.join(IPC_COLNIK_DIR, "responses.json")


class DuplicatesPanel:
  """UI PANEL – DUPLICATES PANEL.

  Spracováva rozhodnutia majiteľa (APPROVE / REJECT) a okamžite čistí
  aktívne fronty návrhov s bilingválnym výstupom EN / SK.
  """

  def __init__(self):
    pass

  def handle(self, req: dict, language_or_none=None) -> dict:
    rid = req.get("request_id") or req.get("proposal_id") or "UNKNOWN_ID"
    decision = req.get("decision", "UNKNOWN_DECISION")

    # Rozpoznanie jazyka priamo z payloadu alebo z parametra
    raw_lang = req.get("language") or language_or_none or "SK"
    language = str(raw_lang).upper()
    is_en = language.startswith("EN")

    print(f"[DUPLICATES_PANEL] Spracovávam duplicitu: {rid}")
    print(f"  Rozhodnutie OWNERA: {decision} | Jazyk: {language}")

    time.sleep(0.1)

    # 1. ZÁPIS ROZHODNUTIA PRE ORCHESTRÁTOR (RESPONSES.JSON)
    response_entry = {
        "request_id": rid,
        "status": "RESOLVED",
        "decision": decision,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    try:
      responses = []
      if os.path.exists(COLNIK_RESPONSES):
        with open(COLNIK_RESPONSES, "r", encoding="utf-8") as f:
          content = f.read().strip()
          if content:
            data = json.loads(content)
            responses = (
                data.get("responses", [])
                if isinstance(data, dict)
                else data
                if isinstance(data, list)
                else []
            )

      responses.append(response_entry)

      with open(COLNIK_RESPONSES, "w", encoding="utf-8") as f:
        json.dump({"responses": responses}, f, indent=2, ensure_ascii=False)
      print(
          f"[DUPLICATES_PANEL] Rozhodnutie '{decision}' úspešne zapísané pre"
          " Orchestrátor."
      )
    except Exception as e:
      print(f"[DUPLICATES_PANEL] Chyba pri zápise do responses.json: {e}")

    # 2. ODSTRÁNENIE VYRIEŠENÉHO NÁVRHU Z PROPOSALS.JSON (ČISTENIE UI)
    try:
      target_file = (
          ALT_PROPOSALS_FILE
          if os.path.exists(ALT_PROPOSALS_FILE)
          else PROPOSALS_FILE
          if os.path.exists(PROPOSALS_FILE)
          else None
      )

      if target_file and os.path.exists(target_file):
        with open(target_file, "r", encoding="utf-8") as f:
          prop_data = json.load(f)

        proposals_list = (
            prop_data.get("proposals", [])
            if isinstance(prop_data, dict)
            else prop_data
            if isinstance(prop_data, list)
            else []
        )

        new_proposals = [
            p
            for p in proposals_list
            if p.get("request_id") != rid and p.get("proposal_id") != rid
        ]

        if isinstance(prop_data, dict) and "proposals" in prop_data:
          prop_data["proposals"] = new_proposals
        else:
          prop_data = new_proposals

        with open(target_file, "w", encoding="utf-8") as f:
          json.dump(prop_data, f, indent=2, ensure_ascii=False)
        print(
            f"[DUPLICATES_PANEL] Návrh {rid} bol odstránený z aktívnych"
            " proposals.json."
        )
    except Exception as e:
      print(f"[DUPLICATES_PANEL] Chyba pri čistení proposals.json: {e}")

    # Bilingválne textové hlásenie pre UI
    if is_en:
      msg = f"Proposal '{rid}' resolved with decision: '{decision}'."
    else:
      msg = f"Návrh '{rid}' bol úspešne vybavený rozhodnutím: '{decision}'."

    return {
        "request_id": rid,
        "success": True,
        "module": "duplicates",
        "action": "resolve",
        "target": decision,
        "language": language,
        "message": msg,
        "output": msg,
    }