from pathlib import Path
import os
import sys

FROZEN = getattr(sys, "frozen", False)
PROJECT_ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT)).resolve()
DATA_ROOT = Path(os.environ.get("SIRIUS_DATA_DIR", str(PROJECT_ROOT / "SIRIUS_DATA"))).resolve()
COLNIK_ROOT = (BUNDLE_ROOT if FROZEN else PROJECT_ROOT) / "COLNIK-6.x"
IPC_DIR = DATA_ROOT / "IPC_DATA"
COLNIK_IPC_DIR = IPC_DIR
IPC_REQUEST = IPC_DIR / "ui_request.json"
IPC_RESPONSE = IPC_DIR / "ui_response.json"
IPC_PROPOSALS = IPC_DIR / "proposals.json"
IPC_RESPONSES = IPC_DIR / "responses.json"
IPC_CONFIRM = IPC_DIR / "confirm.json"
IPC_TRASH_ACTION = IPC_DIR / "trash_action.json"

AUTONOMY_STATE = IPC_DIR / "autonomy_state.json"

KG_UPDATE_LOG = IPC_DIR / "kg_update_log.json"

POST_ACTION_LOG = IPC_DIR / "post_action_log.json"

STATE_LOG = IPC_DIR / "state_manager_log.json"

TRASH_ROOT = DATA_ROOT / 'triage'
_legacy_trash_root = Path('C:/SIRIUS_ARCHIVE/COLNIK-6.x/triage')
if not os.environ.get('SIRIUS_DATA_DIR') and (_legacy_trash_root / 'trash_manifest.json').is_file():
    TRASH_ROOT = _legacy_trash_root
