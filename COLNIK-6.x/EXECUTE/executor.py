# executor.py – hlavný vykonávací modul EXECUTE

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import os
import time

from executor_actions import execute_action
from executor_rules import is_action_safe
from executor_log import info, warning, error, executed

# COLNÍK ukladá responses.json do IPC_DATA:
# C:\SIRIUS_ARCHIVE\COLNIK-6.x\IPC_DATA\responses.json

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
from sirius_paths import IPC_RESPONSES, IPC_DIR
RESPONSES_PATH = str(IPC_RESPONSES)

# spätná väzba pre AUTONOMY → KG UPDATE
FEEDBACK_PATH = str(IPC_DIR / "execute_feedback.json")


def load_responses():
    """Načíta responses.json vytvorený Colníkom."""
    if not os.path.exists(RESPONSES_PATH):
        error(f"responses.json neexistuje: {RESPONSES_PATH}")
        return None

    try:
        with open(RESPONSES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            info("responses.json načítaný")
            return data.get("responses", [])
    except Exception as e:
        error(f"Chyba pri čítaní responses.json: {e}")
        return None


def save_feedback(feedback):
    """Zapíše výsledky EXECUTE späť do AUTONOMY."""
    payload = {"execute_results": feedback}

    try:
        with open(FEEDBACK_PATH, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        info("execute_feedback.json uložený.")
    except Exception as e:
        error(f"Chyba pri zápise execute_feedback.json: {e}")


def process_responses(executor=None):
    """Spracuje všetky akcie v responses.json."""
    responses = load_responses()
    if not responses:
        warning("Žiadne dáta na spracovanie")
        return

    feedback = []
    executor = executor or Executor(claims_dir=Path(RESPONSES_PATH).parent / "executor_claims")
    for item in responses:
        result = executor.execute(item)
        if result.get("status") in ("DENIED", "ERROR", "SKIPPED"):
            warning("EXECUTE: decision was not completed")
            continue
        feedback.append(result)

    save_feedback(feedback)


# ============================================================
# ⭐ DOPLNENÁ TRIEDA EXECUTOR – PRESNE PRE ORCHESTRÁTOR
# ============================================================

class Executor:
    """
    Executor 6.x – obal nad pôvodnými funkciami.
    Orchestrátor volá Executor.execute(decision_dict)
    """

    def __init__(self, claims_dir=None, approval_check=None):
        self.claims_dir = Path(claims_dir) if claims_dir is not None else IPC_DIR / "executor_claims"
        self.approval_check = approval_check
        print("[EXECUTOR] Initialized (6.x no IPC mode)")

    def _claim(self, decision):
        """Reserve one approved request ID before any action, across threads and restarts.

        A claim is never rolled back, even if execution fails or is interrupted.
        Only the ID digest is stored; no command or user data is written.
        The issuer's separate scope check runs before this persistent replay guard.
        """
        request_id = decision.get("request_id")
        if (not isinstance(request_id, str) or not request_id
                or len(request_id) > 256 or request_id != request_id.strip()
                or request_id.upper() == "AUTO" or not request_id.isprintable()):
            return "Valid unique request ID required"
        try:
            key = hashlib.sha256(request_id.encode("utf-8")).hexdigest()
            self.claims_dir.mkdir(parents=True, exist_ok=True)
            # Exclusive create is the inter-process arbitration, not a check-then-write.
            # Even an empty/partial marker left after a crash counts as consumed.
            with (self.claims_dir / (key + ".claim")).open("xb") as marker:
                marker.write(b"consumed\n")
                marker.flush()
                os.fsync(marker.fileno())
        except FileExistsError:
            return "Request already consumed; fresh approval required"
        except (OSError, UnicodeError, ValueError):
            return "Approval record unavailable; action denied"
        return None

    def _authorized(self, decision, route):
        try:
            return self.approval_check is not None and self.approval_check(decision, route) is True
        except Exception:
            return False

    def execute_trash_file(self, decision: dict, trash_root):
        from trash_approval import execute_confirmed_file

        decision = deepcopy(decision)
        if (not isinstance(decision, dict) or decision.get("status") != "APPROVED"
                or decision.get("action") not in ("MOVE", "DELETE")
                or not isinstance(decision.get("params"), dict)):
            raise ValueError("Explicit trash approval required")
        if not self._authorized(decision, "trash"):
            raise ValueError("Current COLNIK approval required")
        reason = self._claim(decision)
        if reason:
            raise ValueError(reason)
        return execute_confirmed_file(decision, trash_root)

    def execute(self, decision: dict):
        """
        Spracuje JEDEN rozhodovací objekt z COLNÍKA.
        Toto je presne to, čo orchestrátor očakáva.
        """

        if not isinstance(decision, dict):
            return {
                "status": "ERROR",
                "reason": "Invalid decision format"
            }

        decision = deepcopy(decision)
        # FAIL-CLOSED: bez explicitneho schvalenia nevykonat
        if decision.get("status") != "APPROVED":
            return {
                "status": "DENIED",
                "reason": "Explicit approval required"
            }

        action = decision.get("action")
        params = decision.get("params", {})
        req_id = decision.get("request_id")

        if not action:
            warning("Decision nemá akciu – preskakujem")
            return {
                "status": "SKIPPED",
                "reason": "No action"
            }

        # Bezpečnostné pravidlá
        if not is_action_safe(action):
            warning(f"Akcia zamietnutá bezpečnostnými pravidlami: {action}")
            return {
                "status": "DENIED",
                "reason": "Unsafe action"
            }

        if not isinstance(params, dict):
            return {"status": "DENIED", "reason": "Invalid action parameters"}
        route = "app" if action == "OPEN_APP" else "regular"
        if not self._authorized(decision, route):
            return {"status": "DENIED", "reason": "Current COLNIK approval required"}
        reason = self._claim(decision)
        if reason:
            return {"status": "DENIED", "reason": reason}
        # A failed or interrupted action still consumes the approval.
        result = execute_action(action, params)
        executed(action, result)
        if action == "OPEN_APP":
            return {"request_id": req_id, "action": action, "result": result,
                    "status": "OK" if isinstance(result, dict) and result.get("success") is True else "ERROR"}

        return {
            "request_id": req_id,
            "action": action,
            "result": result,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
        }


if __name__ == "__main__":
    process_responses()
