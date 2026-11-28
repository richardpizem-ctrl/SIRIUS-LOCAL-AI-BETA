import json
import os
import shutil
import time

# IPC komunikačné cesty
from sirius_paths import IPC_DIR as CENTRAL_IPC_DIR, COLNIK_IPC_DIR as CENTRAL_COLNIK_IPC_DIR
IPC_DIR = str(CENTRAL_IPC_DIR)
IPC_COLNIK_DIR = str(CENTRAL_COLNIK_IPC_DIR)
PROPOSALS_FILE = os.path.join(IPC_COLNIK_DIR, "proposals.json")
ALT_PROPOSALS_FILE = os.path.join(IPC_DIR, "proposals.json")
COLNIK_RESPONSES = os.path.join(IPC_COLNIK_DIR, "responses.json")


class TriagePanel:
  """UI PANEL – TRIAGE PANEL (Reálne spracovanie triáže, presunov a rozhodnutí majiteľa)

  Podporuje bilingválny výstup EN / SK.
  """

  def __init__(self):
    pass

  def handle(self, req: dict, language_or_none=None) -> dict:
    rid = req.get("request_id") or req.get("proposal_id") or "UNKNOWN_ID"
    action = req.get("action", "resolve")
    decision = req.get("decision", "APPROVE")
    target = req.get("target", "")
    payload = req.get("payload", {})

    # Rozpoznanie jazyka
    raw_lang = req.get("language") or language_or_none or "SK"
    language = str(raw_lang).upper()
    is_en = language.startswith("EN")

    print(f"[TRIAGE_PANEL] Spracovávam triage požiadavku: {rid}")
    print(f"  Akcia: {action} | Rozhodnutie: {decision} | Jazyk: {language}")

    output_msg = ""
    success = True

    # 1. AK IDE O REÁLNY POHYB / PRESUN SÚBORU ALEBO ZLOŽKY (move_folder, triage_folder, quarantine)
    if action in ["move_folder", "triage_folder", "quarantine"]:
      source = payload.get("source") or target
      destination = payload.get("destination") or payload.get("target_dir")

      if source and destination:
        if os.path.exists(source):
          try:
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            shutil.move(source, destination)
            if is_en:
              output_msg = (
                  f"SUCCESS: Item '{source}' was moved to '{destination}'."
              )
            else:
              output_msg = (
                  f"ÚSPECH: Položka '{source}' bola presunutá do"
                  f" '{destination}'."
              )
            print(f"[TRIAGE_PANEL] {output_msg}")
          except Exception as e:
            success = False
            if is_en:
              output_msg = f"ERROR during move: {e}"
            else:
              output_msg = f"CHYBA pri presune: {e}"
            print(f"[TRIAGE_PANEL] {output_msg}")
        else:
          success = False
          if is_en:
            output_msg = f"ERROR: Source path does not exist ({source})."
          else:
            output_msg = f"CHYBA: Zdrojová cesta neexistuje ({source})."
      else:
        if is_en:
          output_msg = "ERROR: Missing source or destination path parameter."
        else:
          output_msg = "CHYBA: Chýba zdrojová alebo cieľová cesta v parametri."

    # 2. ZÁPIS ROZHODNUTIA PRE ORCHESTRÁTOR (RESPONSES.JSON)
    response_entry = {
        "request_id": rid,
        "status": "RESOLVED",
        "action": action,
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
      print(f"[TRIAGE_PANEL] Zápis do responses.json pre Orchestrátor hotový.")
    except Exception as e:
      print(f"[TRIAGE_PANEL] Chyba pri zápise do responses.json: {e}")

    # 3. ODSTRÁNENIE VYRIEŠENÉHO NÁVRHU Z PROPOSALS.JSON (VYČISTENIE Z OBRAZOVKY UI)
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
        print(f"[TRIAGE_PANEL] Návrh {rid} vymazaný z aktívnych proposals.json.")
    except Exception as e:
      print(f"[TRIAGE_PANEL] Chyba pri čistení proposals.json: {e}")

    # Predvolená úspešná hláška podľa zvoleného jazyka
    default_msg = (
        f"Triage proposal '{rid}' resolved successfully ({decision})."
        if is_en
        else f"Triage {rid} úspešne vyriešený ({decision})."
    )

    final_msg = output_msg or default_msg

    return {
        "request_id": rid,
        "success": success,
        "module": "triage",
        "action": action,
        "target": target,
        "language": language,
        "message": final_msg,
        "output": final_msg,
    }