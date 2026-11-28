# AUTONOMY/modules/navigation.py
# PILIER 3 – Autonómia navigácie (SIRIUS 6.x)
# Navigácia sa generuje podľa potreby – autonómia nesmie blokovať OS.

import os
import json
import time
from sirius_paths import AUTONOMY_STATE

# === AUTONOMY STATE FILE ===
AUTONOMY_STATE = str(AUTONOMY_STATE)

SUPPORTED_NAV_TASKS = {
    "OPEN_EXPLORER": "explorer.exe",
    "OPEN_SETTINGS": "ms-settings:",
    "OPEN_CONTROL_PANEL": "control.exe",
    "OPEN_NETWORK_CONNECTIONS": "ncpa.cpl",
    "OPEN_DISK_MANAGEMENT": "diskmgmt.msc",
    "OPEN_DEVICE_MANAGER": "devmgmt.msc"
}


def load_autonomy_state():
    """Načíta stav autonómie zo súboru autonomy_state.json."""
    if not os.path.exists(AUTONOMY_STATE):
        default_state = {
            "last_snapshot_hash": None,
            "last_navigation": [],
            "last_proposals": [],
            "last_trends": {}
        }
        with open(AUTONOMY_STATE, "w", encoding="utf-8") as f:
            json.dump(default_state, f, indent=2)
        return default_state

    try:
        with open(AUTONOMY_STATE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        default_state = {
            "last_snapshot_hash": None,
            "last_navigation": [],
            "last_proposals": [],
            "last_trends": {}
        }
        with open(AUTONOMY_STATE, "w", encoding="utf-8") as f:
            json.dump(default_state, f, indent=2)
        return default_state


class Navigation:

    def __init__(self):
        pass

    def propose_navigation(self):
        """
        Generuje návrhy navigačných úloh v štandarde SIRIUS 6.x.
        Autonómia nikdy nevykoná akciu sama – len navrhne.
        Navigácia sa generuje vždy, keď ju vyžaduje príkaz používateľa.
        """

        # === LOAD AUTONOMY STATE ===
        state = load_autonomy_state()

        # === Reset navigácie – autonómia musí reagovať na každý príkaz ===
        state["last_navigation"] = []

        proposals = []

        for task_key, command in SUPPORTED_NAV_TASKS.items():
            proposals.append({
                "proposal_id": f"nav-{task_key.lower()}",
                "type": "NAVIGATION_TASK",
                "action": "NAVIGATE",
                "target": command,
                "payload": {
                    "task": task_key,
                    "subaction": "OPEN"
                },
                "priority": "LOW"
            })

        return proposals
