import json
import os
from sirius_paths import IPC_CONFIRM, IPC_RESPONSES

IPC_RESPONSES = str(IPC_RESPONSES)
IPC_CONFIRM = str(IPC_CONFIRM)

def check_confirmation():
    if not os.path.exists(IPC_RESPONSES):
        return None

    try:
        with open(IPC_RESPONSES, "r", encoding="utf-8") as f:
            data = json.load(f)
    except:
        return None

    if not data:
        return None

    last = data[-1]

    if last.get("decision") == "REQUIRE_CONFIRMATION":
        return last.get("request_id")

    return None


def send_confirmation(request_id):
    payload = {
        "request_id": request_id,
        "confirm": True
    }

    with open(IPC_CONFIRM, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"[CONFIRM] Request {request_id} potvrdený.")
