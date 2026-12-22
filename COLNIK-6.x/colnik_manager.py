import os
import sys
import json
import time
from pathlib import Path

# Pridáme priečinok EXECUTE do sys.path, aby Python našiel executor (pre prípadnú budúcu alebo manuálnu správu)
sys.path.append(os.path.join(os.path.dirname(__file__), "EXECUTE"))

from validator import validate_request
from decision_engine import decide
from executor import Executor
from sirius_paths import IPC_RESPONSES

RESPONSES_PATH = str(IPC_RESPONSES)


class Colnik:
    """
    COLNÍK 6.x – bezpečnostná brána.
    Autonómia návrhy generuje, Colník ich schvaľuje/posudzuje, ale reálnu exekúciu 
    nevykonáva automaticky – prenecháva ju Workflow a UI panelu na potvrdenie používateľom.
    """

    def __init__(self, responses_path: str = RESPONSES_PATH):
        self.responses_path = responses_path
        self.executor = Executor(claims_dir=Path(responses_path).parent / "executor_claims")
        # Zaistenie existencie priečinka pre IPC
        os.makedirs(os.path.dirname(self.responses_path), exist_ok=True)
        print(f"[COLNÍK] Initialized (6.x, IPC mode target={self.responses_path})")

    def _write_responses_to_ipc(self, responses: list):
        """Deterministicky zapíše výsledky do responses.json pre Autonómiu a Workflow."""
        try:
            payload = {"RESPONSES": responses}
            with open(self.responses_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
            print(f"[COLNÍK] IPC: Zapísaných {len(responses)} odpovedí do responses.json")
        except Exception as e:
            print(f"[COLNÍK] IPC ERROR pri zápise do responses.json: {e}")

    def process(self, proposal: dict) -> dict:
        """
        Spracuje jeden návrh z AUTONOMY alebo USER JSON request.
        """
        if not isinstance(proposal, dict):
            return {
                "request_id": None,
                "status": "DENY",
                "reason": "Invalid proposal format",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
            }

        # 1. Validácia návrhu
        errors = validate_request(proposal)
        if errors:
            return dict(request_id=proposal.get('request_id'), status='DENIED', reason=str(errors))

        # 2. Rozhodnutie
        decision = decide(proposal)
        decision_type = decision.get("decision")

        action = proposal.get("action")
        params = proposal.get("payload", {}).copy()
        if action == 'MOVE' and params.get('files') is None:
            params['files'] = [params['source_file']]

        if "target" in proposal:
            params["target"] = proposal["target"]

        # 3. DENY
        if decision_type == "DENY":
            return {
                "request_id": proposal.get("request_id"),
                "status": "DENIED",
                "reason": decision.get("reason"),
                "action": action,
                "params": params,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
            }

        # 4. REQUIRE_CONFIRMATION / ALLOW -> Všetko ide cez UI panel a Workflow pod dohľadom používateľa
        return {
            "request_id": proposal.get("request_id"),
            "status": "WAITING_CONFIRMATION",
            "reason": decision.get("reason", "Colník povolil – vyžaduje sa potvrdenie používateľom v UI paneli."),
            "action": action,
            "params": params,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
        }

    def cycle(self, proposals: list) -> list:
        """
        Spracuje návrhy naraz a výsledky deterministicky zapíše do IPC pre Workflow/UI.
        """
        if not proposals:
            print("[COLNÍK] Žiadne návrhy.")
            self._write_responses_to_ipc([])
            return []

        responses = []
        for p in proposals:
            resp = self.process(p)
            responses.append(resp)

        # Uložíme odpovede do súboru, aby ich Workflow a UI panel mali k dispozícii
        self._write_responses_to_ipc(responses)

        print("[COLNÍK] Cycle complete.")
        return responses