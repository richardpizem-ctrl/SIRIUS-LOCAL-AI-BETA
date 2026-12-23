import os
import sys
import json
import time
from pathlib import Path
from threading import RLock
from uuid import uuid4
from copy import deepcopy
from approval_policy import canonical, remaining_seconds, origin_allowed

# Pridáme priečinok EXECUTE do sys.path, aby Python našiel executor (pre prípadnú budúcu alebo manuálnu správu)
sys.path.append(os.path.join(os.path.dirname(__file__), "EXECUTE"))

from validator import validate_request
from decision_engine import decide
from executor import Executor
from executor_rules import is_action_safe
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
        self._approval_lock = RLock()
        self._pending_approvals = {}
        self._issued_approvals = {}
        self.executor = Executor(claims_dir=Path(responses_path).parent / "executor_claims",
                                 approval_check=self.consume_approval)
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
                "status": "DENIED",
                "reason": "Invalid proposal format",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
            }

        # 1. Validácia návrhu
        errors = validate_request(proposal)
        if errors:
            return dict(request_id=proposal.get('request_id'), status='DENIED', reason=str(errors))

        if not origin_allowed(proposal.get("origin"), proposal.get("action")):
            return dict(request_id=proposal.get("request_id"), status="DENIED",
                        reason="Origin has no permission for action")
        # No missing/malformed TTL may silently turn into unlimited approval.
        try:
            remaining = remaining_seconds(proposal)
            if remaining is not None and remaining <= 0:
                raise ValueError("Proposal expired")
            canonical(proposal)
        except (ValueError, TypeError, OverflowError, AttributeError):
            return dict(request_id=proposal.get("request_id"), status="DENIED",
                        reason="Expired or invalid proposal scope")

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
        if decision_type not in ("ALLOW", "REQUIRE_CONFIRMATION"):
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

    CONFIRM_SECONDS = 120
    MAX_APPROVALS = 256

    @staticmethod
    def _denied(request, reason):
        return {"status": "DENIED", "request_id": request.get("request_id") if isinstance(request, dict) else None,
                "reason": reason}

    def _prune(self, now):
        for records in (self._pending_approvals, self._issued_approvals):
            for key, entry in list(records.items()):
                if entry["deadline"] <= now:
                    del records[key]

    def _supersede(self, request_id):
        for records in (self._pending_approvals, self._issued_approvals):
            for key, entry in list(records.items()):
                if entry["request_id"] == request_id:
                    del records[key]

    def begin_confirmation(self, proposal, *, route="regular"):
        """Called only by a trusted native dialog handler, never by JSON input."""
        try:
            proposal = deepcopy(proposal)
        except Exception:
            return self._denied(proposal, "Invalid approval scope")
        pending = self.process(proposal)
        if pending.get("status") != "WAITING_CONFIRMATION":
            return pending
        action = pending["action"]
        if route == "trash":
            allowed = proposal["origin"] == "USER" and action in ("MOVE", "DELETE")
        elif route == "app":
            allowed = proposal["origin"] == "USER" and action == "OPEN_APP"
        else:
            allowed = route == "regular" and action != "OPEN_APP" and is_action_safe(action)
        if not allowed:
            return self._denied(proposal, "Action not available on this confirmation route")
        try:
            scope = canonical(proposal)
            remaining = remaining_seconds(proposal)
            now = time.monotonic()
            deadline = now + min(self.CONFIRM_SECONDS, remaining if remaining is not None else self.CONFIRM_SECONDS)
        except (ValueError, TypeError, OverflowError):
            return self._denied(proposal, "Invalid approval scope")
        if deadline <= now:
            return self._denied(proposal, "Proposal expired")
        with self._approval_lock:
            self._prune(now)
            self._supersede(pending["request_id"])
            if len(self._pending_approvals) + len(self._issued_approvals) >= self.MAX_APPROVALS:
                return self._denied(proposal, "Confirmation capacity reached")
            approval_id = uuid4().hex
            self._pending_approvals[approval_id] = {
                "scope": scope, "request_id": pending["request_id"], "deadline": deadline,
                "decision": deepcopy(pending), "route": route,
            }
        return dict(pending, approval_id=approval_id)

    def finish_confirmation(self, proposal, approval_id, accepted):
        """One native YES for the exact proposal, or a terminal cancellation."""
        if not isinstance(approval_id, str):
            return self._denied(proposal, "Missing approval ID")
        with self._approval_lock:
            now = time.monotonic()
            self._prune(now)
            entry = self._pending_approvals.pop(approval_id, None)
            if entry is None or accepted is not True:
                return self._denied(proposal, "No current approval")
            try:
                proposal = deepcopy(proposal)
                if canonical(proposal) != entry["scope"]:
                    return self._denied(proposal, "Approval scope changed")
                latest = self.process(proposal)
                if (latest.get("status") != "WAITING_CONFIRMATION"
                        or latest["action"] != entry["decision"]["action"]
                        or latest["params"] != entry["decision"]["params"]
                        or time.monotonic() >= entry["deadline"]):
                    return self._denied(proposal, "Approval expired or scope changed")
                approved = dict(entry["decision"], status="APPROVED", approval_id=approval_id,
                                approval_route=entry["route"], origin=proposal["origin"])
                self._issued_approvals[approval_id] = {
                    "scope": canonical(approved), "request_id": entry["request_id"],
                    "deadline": entry["deadline"], "route": entry["route"],
                }
                return deepcopy(approved)
            except (ValueError, TypeError, OverflowError, KeyError):
                return self._denied(proposal, "Invalid approval scope")

    def consume_approval(self, decision, route):
        """Executor's private in-process check; a raw IPC APPROVED is not a grant."""
        key = decision.get("approval_id") if isinstance(decision, dict) else None
        if not isinstance(key, str):
            return False
        with self._approval_lock:
            self._prune(time.monotonic())
            entry = self._issued_approvals.pop(key, None)
            if entry is None or route != entry["route"]:
                return False
            try:
                return canonical(decision) == entry["scope"]
            except (TypeError, ValueError, OverflowError):
                return False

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