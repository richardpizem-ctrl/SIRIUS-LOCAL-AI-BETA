import time
import importlib.util
import sys
import os
import json
import argparse
import hashlib
import shutil
from sirius_paths import AUTONOMY_STATE, IPC_CONFIRM, IPC_PROPOSALS, IPC_RESPONSES

# === BASE DIR ===
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

# === AUTONOMY DIR ===
AUTONOMY_DIR = os.path.abspath(os.path.dirname(__file__))
if AUTONOMY_DIR not in sys.path:
    sys.path.append(AUTONOMY_DIR)

AUTONOMY_STATE = str(AUTONOMY_STATE)
IPC_RESPONSES = str(IPC_RESPONSES)
IPC_CONFIRM = str(IPC_CONFIRM)
IPC_PROPOSALS = str(IPC_PROPOSALS)

# === UI TRASH & MANIFEST CONFIG ===
from sirius_paths import TRASH_ROOT

UI_TRASH_DIR = str(TRASH_ROOT / 'ui_trash')
TRASH_MANIFEST = str(TRASH_ROOT / 'trash_manifest.json')
from sirius_paths import IPC_TRASH_ACTION as CENTRAL_TRASH_ACTION
IPC_TRASH_ACTION = str(CENTRAL_TRASH_ACTION)

# ============================================================
# HELPER FUNCTIONS
# ============================================================
def get_file_hash(filepath):
    """Vypočíta SHA-256 hash súboru alebo vráti 'DIR' pre priečinky."""
    if not os.path.exists(filepath):
        return "NOT_FOUND"
    if os.path.isdir(filepath):
        return "DIR"
    
    sha256 = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            while chunk := f.read(8192):
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception:
        return "READ_ERROR"

# ============================================================
# TRASH & MANIFEST MANAGEMENT (Human-in-the-Loop)
# ============================================================
def load_trash_manifest():
    if not os.path.exists(TRASH_MANIFEST):
        return {}
    try:
        with open(TRASH_MANIFEST, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_trash_manifest(manifest):
    try:
        os.makedirs(os.path.dirname(TRASH_MANIFEST), exist_ok=True)
        with open(TRASH_MANIFEST, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
    except Exception as e:
        print(f"[TRASH] Chyba pri ukladaní manifestu koša: {e}")

def move_to_ui_trash(target_path, reason="duplicate_or_incomplete"):
    """Bezpečne presunie súbor/priečinok do virtuálneho UI koša namiesto okamžitého zmazania."""
    if not os.path.exists(target_path):
        return False
    
    try:
        os.makedirs(UI_TRASH_DIR, exist_ok=True)
        base_name = os.path.basename(target_path)
        dest_path = os.path.join(UI_TRASH_DIR, base_name)
        
        # Ošetrenie kolízie názvov v koši
        if os.path.exists(dest_path):
            name, ext = os.path.splitext(base_name)
            dest_path = os.path.join(UI_TRASH_DIR, f"{name}_{int(time.time())}{ext}")

        shutil.move(target_path, dest_path)

        manifest = load_trash_manifest()
        manifest[os.path.basename(dest_path)] = {
            "original_path": os.path.abspath(target_path),
            "trash_path": dest_path,
            "name": base_name,
            "reason": reason,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "type": "directory" if os.path.isdir(dest_path) else "file"
        }
        save_trash_manifest(manifest)
        print(f"[TRASH] Bezpečne presunuté do UI koša: {target_path} -> {dest_path}")
        return True
    except Exception as e:
        print(f"[TRASH] Zlyhalo presunutie do koša pre {target_path}: {e}")
        return False

def process_trash_actions():
    """Spracuje prípadné požiadavky z UI panelu (Zmazať / Ponechať)."""
    if not os.path.exists(IPC_TRASH_ACTION):
        return
    try:
        with open(IPC_TRASH_ACTION, "r", encoding="utf-8") as f:
            action_data = json.load(f)
        
        item_key = action_data.get("item_key")
        command = action_data.get("command")  # "KEEP" alebo "DELETE"
        
        manifest = load_trash_manifest()
        if item_key in manifest:
            info = manifest[item_key]
            trash_path = info["trash_path"]
            original_path = info["original_path"]

            if command == "KEEP":
                if os.path.exists(trash_path):
                    os.makedirs(os.path.dirname(original_path), exist_ok=True)
                    shutil.move(trash_path, original_path)
                    print(f"[TRASH] Položka vrátená na pôvodné miesto: {original_path}")
                del manifest[item_key]
            elif command == "DELETE":
                if os.path.exists(trash_path):
                    if os.path.isdir(trash_path):
                        shutil.rmtree(trash_path)
                    else:
                        os.remove(trash_path)
                    print(f"[TRASH] Položka definitívne zmazaná z disku: {trash_path}")
                del manifest[item_key]

            save_trash_manifest(manifest)
        
        os.remove(IPC_TRASH_ACTION)
    except Exception as e:
        print(f"[TRASH] Chyba pri spracovaní akcie koša: {e}")

# ============================================================
# LOAD / SAVE AUTONOMY STATE
# ============================================================
def load_autonomy_state():
    default_state = {
        "last_snapshot_hash": None,
        "last_navigation": [],
        "last_proposals": [],
        "last_trends": {}
    }
    
    if not os.path.exists(AUTONOMY_STATE):
        try:
            os.makedirs(os.path.dirname(AUTONOMY_STATE), exist_ok=True)
            with open(AUTONOMY_STATE, "w", encoding="utf-8") as f:
                json.dump(default_state, f, indent=2)
        except Exception as e:
            print(f"[STATE] Nepodarilo sa vytvoriť stavový súbor: {e}")
        return default_state

    try:
        with open(AUTONOMY_STATE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[STATE] Chyba pri načítaní stavu: {e}")
        return default_state


def save_autonomy_state(snapshot_hash, navigation_list, proposals_list, trends):
    new_state = {
        "last_snapshot_hash": snapshot_hash,
        "last_navigation": navigation_list,
        "last_proposals": proposals_list,
        "last_trends": trends
    }
    try:
        os.makedirs(os.path.dirname(AUTONOMY_STATE), exist_ok=True)
        with open(AUTONOMY_STATE, "w", encoding="utf-8") as f:
            json.dump(new_state, f, indent=2)
        print("[STATE] autonomy_state.json uložený.")
    except Exception as e:
        print(f"[STATE] Zlyhalo uloženie stavu: {e}")


def compute_snapshot_hash(snapshot):
    try:
        raw = json.dumps(snapshot, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
    except Exception:
        return None

# ============================================================
# KG + TIMECORE
# ============================================================
try:
    from kg.kg_core import KGCore
    kg = KGCore()
except ImportError:
    class DummyKG:
        def __init__(self): self.entities = {}
        def add_entity(self, *a, **k): pass
        def add_relation(self, *a, **k): pass
    kg = DummyKG()

try:
    from timecore import TimeCore
except ImportError:
    class TimeCore:
        def runtime_start(self): pass
        def cycle_start(self): self._start = time.time()
        def cycle_end(self): self._end = time.time()
        def cycle_delta(self): return round(getattr(self, '_end', time.time()) - getattr(self, '_start', time.time()), 4)

# ============================================================
# IPC FUNCTIONS
# ============================================================
def read_ipc_responses():
    if not os.path.exists(IPC_RESPONSES):
        return []
    try:
        with open(IPC_RESPONSES, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                return []
            data = json.loads(content)
            
        if isinstance(data, dict):
            resp = data.get("RESPONSES") or data.get("responses") or data.get("Responses")
            if isinstance(resp, list):
                return resp
            elif isinstance(resp, dict):
                return [resp]
            return []
        elif isinstance(data, list):
            return data
    except Exception as e:
        print(f"[IPC] Chyba pri parózovaní responses.json: {e}")
    return []

def check_confirmation():
    responses = read_ipc_responses()
    if not responses:
        return None

    last = responses[-1]
    if isinstance(last, dict):
        if last.get("decision") in ["REQUIRE_CONFIRMATION", "WAITING_CONFIRMATION"] or last.get("status") in ["WAITING_CONFIRMATION", "REQUIRE_CONFIRMATION"]:
            return last.get("request_id")
    return None


def send_confirmation(request_id):
    payload = {"request_id": request_id, "confirm": True, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        os.makedirs(os.path.dirname(IPC_CONFIRM), exist_ok=True)
        with open(IPC_CONFIRM, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        print(f"[CONFIRM] Request {request_id} bol úspešne potvrdený.")
    except Exception as e:
        print(f"[CONFIRM] Zlyhalo odoslanie potvrdenia: {e}")

# ============================================================
# MONITOR
# ============================================================
try:
    monitor_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "monitor.py"))
    spec = importlib.util.spec_from_file_location("sirius_monitor_real", monitor_path)
    monitor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(monitor)
    SystemMonitor = monitor.SystemMonitor
except Exception:
    class SystemMonitor:
        def snapshot(self):
            return {
                "system": {"cpu": 0, "ram": 0, "disk": 0},
                "processes": [],
                "issues": []
            }

# ============================================================
# ANALYZER + PROPOSER
# ============================================================
try:
    if os.environ.get('SIRIUS_AUTONOMY_SCAN_ROOT'):
        from AUTONOMY.analyzer import analyze
    else:
        from analyzer import analyze
except ImportError:
    if os.environ.get('SIRIUS_AUTONOMY_SCAN_ROOT'):
        raise
    def analyze(snap): return {"system": snap.get("system", {}), "trends": {"cpu": "flat", "ram": "flat", "disk": "flat"}, "issues": []}

try:
    if os.environ.get('SIRIUS_AUTONOMY_SCAN_ROOT'):
        from AUTONOMY.proposer import generate_proposals
    else:
        from proposer import generate_proposals
except ImportError:
    if os.environ.get('SIRIUS_AUTONOMY_SCAN_ROOT'):
        raise
    def generate_proposals(analysis): return []

# ============================================================
# IPC SEND/RECEIVE
# ============================================================
try:
    if __package__:
        from .send_to_colnik import IPCSender
    else:
        from send_to_colnik import IPCSender
except ImportError:
    class IPCSender:
        def send(self, reqs):
            try:
                os.makedirs(os.path.dirname(IPC_PROPOSALS), exist_ok=True)
                with open(IPC_PROPOSALS, "w", encoding="utf-8") as f:
                    json.dump(reqs, f, indent=2)
            except Exception as e:
                print(f"[IPC] Chyba pri ukladaní proposals: {e}")

try:
    from receive_responses import IPCReceiver
except ImportError:
    class IPCReceiver:
        def receive(self):
            return read_ipc_responses()

# ============================================================
# MODULES
# ============================================================
try: from modules.navigation import Navigation
except ImportError:
    class Navigation:
        def propose_navigation(self): return []

try: from triage_folders.triage_folders import TriageFolders
except ImportError:
    class TriageFolders:
        def triage(self): return []

try: from modules.terminal_assistant import TerminalAssistant
except ImportError:
    class TerminalAssistant: pass

try: from modules.detection import Detection
except ImportError:
    class Detection: pass

try: from modules.duplicates.duplicates_module import DuplicatesModule
except ImportError:
    class DuplicatesModule:
        def run(self): return []

detector = Detection() if 'Detection' in locals() else None

# ============================================================
# GUARD
# ============================================================
try: from guard.guard_monitor import GuardMonitor
except ImportError:
    class GuardMonitor:
        def observe(self, data): return data

try: from guard.guard_analyzer import GuardAnalyzer
except ImportError:
    class GuardAnalyzer:
        def __init__(self):
            self.proposal_history = {}
            self.target_history = {}
            self.subaction_history = {}
        def analyze(self, snap): return []

try: from guard.guard_rules import GuardRules
except ImportError:
    class GuardRules:
        def validate(self, probs): 
            if isinstance(probs, list) and len(probs) > 0:
                return {"status": "PROBLEMS_FOUND", "problems": probs}
            return {"status": "OK", "problems": []}

try: from guard.guard_alerts import GuardAlerts
except ImportError:
    class GuardAlerts:
        def handle(self, val): 
            if isinstance(val, dict) and val.get("status") == "STOP":
                return "STOP"
            return "OK"

# ============================================================
# SYSTEM INFO
# ============================================================
try: from core.system_info.system_info_main import collect_system_info
except ImportError:
    def collect_system_info(): return {"sirius": {"modules": {}, "configs": {}}}

# ============================================================
# ACTION MAP & PROPOSAL TRANSLATION
# ============================================================
VALID_ACTIONS = [
    "READ", "WRITE", "MOVE", "DELETE", "EXECUTE",
    "SYSTEM_CHANGE", "NAVIGATE"
]

VALID_PRIORITIES = ["LOW", "NORMAL", "HIGH", "CRITICAL"]

ACTION_MAP = {
    "IGNORE_DUPLICATE": "IGNORE",
    "DELETE_DUPLICATE_SAFE": "DELETE",
    "ARCHIVE_DUPLICATE": "MOVE",
    "QUARANTINE_DUPLICATE": "SYSTEM_CHANGE",
    "REPORT_DUPLICATE": "SYSTEM_CHANGE",
    "DELETE_DUPLICATE": "DELETE",
    "OPTIMIZE_CPU": "SYSTEM_CHANGE",
    "OPTIMIZE_RAM": "SYSTEM_CHANGE",
    "CLEAN_DISK": "SYSTEM_CHANGE",
    "REPORT_CORRUPTED_FILE": "SYSTEM_CHANGE",
    "REPORT_DANGEROUS_FILE": "SYSTEM_CHANGE",
    "DELETE_EMPTY_FOLDER": "DELETE",
    "MOVE_TO_ARCHIVE": "MOVE",
    "REORGANIZE_FOLDER": "MOVE",
    "KILL": "EXECUTE",
    "QUARANTINE": "SYSTEM_CHANGE",
    "OPEN": "NAVIGATE"
}

def proposal_to_request(p):
    original_action = p.get("action")
    action = ACTION_MAP.get(original_action, original_action)

    if action not in VALID_ACTIONS:
        return None

    priority = p.get("priority", "NORMAL")
    if priority not in VALID_PRIORITIES:
        priority = "NORMAL"

    payload = p.get("payload", {}) or {}
    payload["subaction"] = original_action

    requires_confirmation = action in ('SYSTEM_CHANGE', 'MOVE')

    if payload.get("category") in ["CRITICAL", "KG"]:
        action = "SYSTEM_CHANGE"
        requires_confirmation = True

    target = p.get("target", "SYSTEM")

    if action == "MOVE":
        files = payload.get("files", [])
        if (target == "SYSTEM" or not target) and files:
            target = files[0]

        if os.path.isdir(target):
            payload["file_hash"] = "DIR"
            payload["hash"] = "DIR"
        else:
            if payload.get("category") == "EMPTY":
                payload["file_hash"] = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
                payload["hash"] = payload["file_hash"]
            elif payload.get("hash"):
                payload["file_hash"] = payload.get("hash")
            else:
                computed_hash = get_file_hash(target)
                payload["file_hash"] = computed_hash
                payload["hash"] = computed_hash

        payload["source_file"] = target

    created = time.time()
    req = {
        "request_id": p.get("proposal_id", "AUTO"),
        "origin": "AUTONOMY",
        "action": action,
        "target": target,
        "priority": priority,
        "requires_confirmation": requires_confirmation,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(created)),
        "_epoch_created": created,
        "payload": payload
    }

    if req["requires_confirmation"]:
        req["ttl"] = 300

    return req

# ============================================================
# AUTONOMY CLASS
# ============================================================
class Autonomy:

    _cached_duplicates = None
    _last_dupe_check = 0

    def __init__(self):
        self.scan_root = os.environ.get('SIRIUS_AUTONOMY_SCAN_ROOT')
        if self.scan_root and (not os.path.isabs(self.scan_root) or not os.path.isdir(self.scan_root)):
            raise ValueError('Invalid SIRIUS_AUTONOMY_SCAN_ROOT')
        self.monitor = SystemMonitor()
        self.nav = Navigation()
        self.triage_folders = TriageFolders(base_path=self.scan_root) if self.scan_root else TriageFolders()
        self.term = TerminalAssistant() if 'TerminalAssistant' in locals() else None
        self.sender = IPCSender()
        self.receiver = IPCReceiver()
        self.guard_monitor = GuardMonitor()
        self.guard_analyzer = GuardAnalyzer()
        self.guard_rules = GuardRules()
        self.guard_alerts = GuardAlerts()
        self.safe_processes = set()
        self.hard_stop_required = False
        self.timecore = TimeCore()
        self.timecore.runtime_start()

    def generate_real_proposals(self, analysis):
        proposals = []
        trends = analysis.get("trends", {})
        system = analysis.get("system", {})

        cpu_trend = trends.get("cpu", "flat")
        ram_trend = trends.get("ram", "flat")
        disk_trend = trends.get("disk", "flat")

        cpu_val = system.get("cpu", 0)
        ram_val = system.get("ram", 0)
        disk_val = system.get("disk", 0)

        if cpu_trend == "rising" and cpu_val > 80:
            proposals.append({
                "proposal_id": "cpu-optimize",
                "action": "OPTIMIZE_CPU",
                "target": "SYSTEM",
                "payload": {"cpu": cpu_val},
                "priority": "HIGH"
            })

        if ram_trend == "rising" and ram_val > 80:
            proposals.append({
                "proposal_id": "ram-optimize",
                "action": "OPTIMIZE_RAM",
                "target": "SYSTEM",
                "payload": {"ram": ram_val},
                "priority": "NORMAL"
            })

        return proposals

    def cycle(self):
        self.timecore.cycle_start()

        # Monitor snapshot
        try:
            system_snapshot = self.monitor.snapshot()
        except Exception:
            system_snapshot = {
                "system": {"cpu": 0, "ram": 0, "disk": 0},
                "processes": [],
                "issues": []
            }

        state = load_autonomy_state()
        current_hash = compute_snapshot_hash(system_snapshot)

        system_info = collect_system_info()
        sirius_info = system_info.get("sirius", {})
        modules = sirius_info.get("modules", {})
        configs = sirius_info.get("configs", {})

        modules["kg"] = True
        configs["kg_autosave"] = True

        kg_size = len(getattr(kg, "entities", {}))
        sirius_info["kg_size"] = kg_size
        sirius_info["status"] = "ok"
        sirius_info["modules"] = modules
        sirius_info["configs"] = configs
        system_info["sirius"] = sirius_info

        folders = system_snapshot.get("folders", {})
        if isinstance(folders, dict):
            folders['root'] = self.scan_root or r"C:\SIRIUS_ARCHIVE\COLNIK-6.x"
            system_snapshot["folders"] = folders

        analysis = analyze(system_snapshot)
        analysis.setdefault('archive_destination', os.environ.get('SIRIUS_ARCHIVE_DESTINATION'))
        analysis["system_info"] = system_info

        proposals = []
        proposals.extend(self.generate_real_proposals(analysis))
        generated = generate_proposals(analysis)
        if self.scan_root:
            print('[AUTONOMY TRACE] modules:', analyze.__module__, generate_proposals.__module__)
            print('[AUTONOMY TRACE] issues:', [x.get('type') for x in analysis.get('issues', [])])
            print('[AUTONOMY TRACE] generated:', [x.get('action') for x in generated])
        proposals.extend(generated)

        try:
            triage_props = self.triage_folders.triage()
            if isinstance(triage_props, list) and triage_props:
                proposals.extend(triage_props)
        except Exception:
            pass

        try:
            current_time = time.time()
            if Autonomy._cached_duplicates is None or (current_time - Autonomy._last_dupe_check > 300):
                duplicates_module = DuplicatesModule(base_path=self.scan_root) if self.scan_root else DuplicatesModule()
                Autonomy._cached_duplicates = duplicates_module.run()
                Autonomy._last_dupe_check = current_time

            if Autonomy._cached_duplicates:
                proposals.extend(Autonomy._cached_duplicates)
        except Exception:
            pass

        priority_order = {"CRITICAL": 4, "HIGH": 3, "NORMAL": 2, "LOW": 1}
        proposals.sort(key=lambda x: priority_order.get(x.get("priority", "NORMAL"), 1), reverse=True)

        guard_snapshot = self.guard_monitor.observe({
            "proposals": proposals,
            "responses": read_ipc_responses(),
            "trends": analysis.get("trends", {}),
            "system": analysis.get("system", {}),
            "system_info": system_info
        })

        guard_problems = self.guard_analyzer.analyze(guard_snapshot)
        guard_validation = self.guard_rules.validate(guard_problems)
        guard_result = self.guard_alerts.handle(guard_validation) or "OK"

        if guard_result == "STOP":
            return {"status": "STOP", "proposals": proposals}

        # Presun položiek na zmazanie do UI koša
        requests = []
        for p in proposals:
            if p.get("action") in ["DELETE_DUPLICATE", "DELETE_DUPLICATE_SAFE", "DELETE_EMPTY_FOLDER"]:
                continue

            req = proposal_to_request(p)
            if req:
                requests.append(req)
                kg.add_entity(req["request_id"], {
                    "action": req["action"],
                    "target": req["target"],
                    "priority": req["priority"]
                })
                kg.add_relation(req["request_id"], "targets", req["target"])

        if self.scan_root:
            print('[AUTONOMY TRACE] requests:', [x.get('action') for x in requests])
        self.sender.send(requests)
        responses = read_ipc_responses()

        # OPRAVENÉ: p.get("action") namiesto p.get("action"]
        navigation_list = [p.get("target") for p in proposals if p.get("action") == "OPEN"]
        proposal_ids = [p.get("proposal_id") for p in proposals]

        save_autonomy_state(
            snapshot_hash=current_hash,
            navigation_list=navigation_list,
            proposals_list=proposal_ids,
            trends=analysis.get("trends", {})
        )

        self.timecore.cycle_end()
        print(f"[TIMECORE] Optimalizovaný cyklus trval: {self.timecore.cycle_delta()} sec")

        return {
            "status": "OK",
            "snapshot": system_snapshot,
            "analysis": analysis,
            "proposals": proposals,
            "responses": responses
        }

if __name__ == "__main__":
    auto = Autonomy()
    result = auto.cycle()
    sys.exit(0)