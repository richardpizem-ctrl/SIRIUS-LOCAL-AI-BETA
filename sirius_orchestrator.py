# sirius_orchestrator.py
import ast
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import hmac
from move_approval import resolve_move, visible_proposals
from trash_approval import handle_trash_file
import webview
import re

# ============================================================
# FIXED PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

PATHS = [
    BASE_DIR / "COLNIK-6.x",
    BASE_DIR / "COLNIK-6.x" / "COLNIK",
    BASE_DIR / "COLNIK-6.x" / "AUTONOMY",
    BASE_DIR / "COLNIK-6.x" / "EXECUTE",
    BASE_DIR / "COLNIK-6.x" / "terminal_assistant",
    BASE_DIR / "UI_PANEL" / "core",
    BASE_DIR / "UI_PANEL" / "panels",
    BASE_DIR / "professor",
]

for p in PATHS:
    p_str = str(p)
    if p_str not in sys.path:
        sys.path.append(p_str)

# ============================================================
# PROFESSOR & GRAMMAR ENGINE IMPORTS
# ============================================================
try:
    from grammar_engine import GrammarEngine
    from atomic_committer import AtomicCommitter
    from staging_quarantine import StagingQuarantine
    PROFESSOR_AVAILABLE = True
    print("[ORCH DIAGNOSTIC] Profesor a GrammarEngine boli úspešne načítané do orchestrátora.")
except ImportError as e:
    PROFESSOR_AVAILABLE = False
    print(f"[ORCH DIAGNOSTIC WARNING] Profesor modul nie je dostupný: {e}")

# ============================================================
# BEZPEČNOSTNÝ COLNÍK TERMINAL ASSISTANT + TIMECORE
# ============================================================
try:
    from terminal_assistant.terminal_assistant_rules import (
        TERMINAL_ASSISTANT_RULES,
    )
    from timecore import TimeCore
except ImportError:
    try:
        from terminal_assistant_rules import TERMINAL_ASSISTANT_RULES
    except ImportError:
        TERMINAL_ASSISTANT_RULES = {
            "forbidden": [
                "format", "rmdir /s", "del /f /s /q c:", "drop database",
                ":(){ :|:& };:", "diskpart",
            ],
            "allowed": [
                "top", "ps", "sys", "mem", "check", "lint", "verify", "grep",
                "search", "findstr", "info", "inspect", "cat", "read", "view",
                "head", "tail", "template", "save_template", "write", "python",
                "py", "git", "pip", "run", "exec", "ls", "dir", "cd", "pwd",
                "mkdir", "touch", "rm", "shutdown", "echo", "clear", "help",
            ],
            "risky": ["rm", "kill", "taskkill", "del"],
            "confirmation_required": ["rm", "kill", "taskkill"],
        }

    class TimeCore:
        def __init__(self):
            self._t0 = time.time()
            self._c0 = time.time()

        def runtime_start(self):
            self._t0 = time.time()

        def cycle_start(self):
            self._c0 = time.time()

        def cycle_end(self):
            pass

        def cycle_delta(self):
            return round(time.time() - self._c0, 4)


class TerminalAssistant:
    def __init__(self):
        self.timecore = TimeCore()
        self.timecore.runtime_start()
        self.allowed = TERMINAL_ASSISTANT_RULES.get("allowed", [])
        self.risky = TERMINAL_ASSISTANT_RULES.get("risky", [])
        self.forbidden = TERMINAL_ASSISTANT_RULES.get("forbidden", [])
        self.confirmation_required = TERMINAL_ASSISTANT_RULES.get("confirmation_required", [])

    def is_forbidden(self, command: str) -> bool:
        cmd_lower = command.lower()
        for bad in self.forbidden:
            if bad in cmd_lower:
                return True
        return False

    def is_allowed(self, command: str) -> bool:
        cmd_lower = command.lower()
        for ok in self.allowed:
            if cmd_lower.startswith(ok):
                return True
        return False

    def is_risky(self, command: str) -> bool:
        cmd_lower = command.lower()
        for r in self.risky:
            if cmd_lower.startswith(r):
                return True
        return False

    def needs_confirmation(self, command: str) -> bool:
        cmd_lower = command.lower()
        for c in self.confirmation_required:
            if cmd_lower.startswith(c):
                return True
        return False

    def check_command(self, command: str):
        self.timecore.cycle_start()

        if self.is_forbidden(command):
            self.timecore.cycle_end()
            return {
                "status": "FORBID",
                "category": "FORBIDDEN",
                "requires_confirmation": False,
                "command": command,
                "cycle_time": self.timecore.cycle_delta(),
            }

        if self.is_allowed(command):
            self.timecore.cycle_end()
            return {
                "status": "ALLOW",
                "category": "ALLOWED",
                "requires_confirmation": False,
                "command": command,
                "cycle_time": self.timecore.cycle_delta(),
            }

        if self.is_risky(command):
            self.timecore.cycle_end()
            return {
                "status": "ALLOW",
                "category": "RISKY",
                "requires_confirmation": self.needs_confirmation(command),
                "command": command,
                "cycle_time": self.timecore.cycle_delta(),
            }

        self.timecore.cycle_end()
        return {
            "status": "ALLOW",
            "category": "UNKNOWN",
            "requires_confirmation": True,
            "command": command,
            "cycle_time": self.timecore.cycle_delta(),
        }


# ============================================================
# SYSTEM CORE IMPORTS
# ============================================================
from colnik_manager import Colnik
from executor import Executor
from panel_api import PanelAPI
from runtime5.runtime_core_5 import RuntimeCore

try:
    import runtime5.runtime_core_5 as rc_module
    print("[ORCH DIAGNOSTIC] RuntimeCore File Path:", getattr(rc_module, "__file__", "Unknown path"))
except Exception as e:
    print("[ORCH DIAGNOSTIC] Path check warning:", e)

from AUTONOMY.send_to_colnik import IPC_QUEUE_LOCK
from sirius_paths import (
    IPC_DIR as CENTRAL_IPC_DIR,
    COLNIK_IPC_DIR as CENTRAL_COLNIK_IPC_DIR,
    IPC_RESPONSES,
)

IPC_DIR = str(CENTRAL_IPC_DIR)
IPC_COLNIK_DIR = str(CENTRAL_COLNIK_IPC_DIR)
REQ_FILE = os.path.join(IPC_DIR, "ui_request.json")
RES_FILE = os.path.join(IPC_DIR, "ui_response.json")

PROPOSALS_FILE = os.path.join(IPC_COLNIK_DIR, "proposals.json")
ALT_PROPOSALS_FILE = os.path.join(IPC_DIR, "proposals.json")
COLNIK_RESPONSES = os.path.join(IPC_COLNIK_DIR, "responses.json")
RESPONSES_FILE = IPC_RESPONSES

from sirius_paths import TRASH_ROOT

UI_TRASH_DIR = str(TRASH_ROOT / 'ui_trash')
TRASH_MANIFEST = str(TRASH_ROOT / 'trash_manifest.json')
IPC_TRASH_ACTION = os.path.join(IPC_COLNIK_DIR, "trash_action.json")

os.makedirs(IPC_DIR, exist_ok=True)
os.makedirs(IPC_COLNIK_DIR, exist_ok=True)
os.makedirs(UI_TRASH_DIR, exist_ok=True)

httpd_server = None
shutdown_requested = threading.Event()


class TrashPanel:
    def get_manifest(self) -> dict:
        if not os.path.exists(TRASH_MANIFEST):
            return {}
        try:
            with open(TRASH_MANIFEST, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[TRASH_PANEL] Chyba pri načítaní manifestu: {e}")
            return {}

    def handle_action(self, colnik, window, item_key, command, language="SK"):
        return handle_trash_file(colnik, window, UI_TRASH_DIR, TRASH_MANIFEST,
                                 item_key, command, language)


try:
    from terminal_panel import TerminalPanel
except ImportError:
    class TerminalPanel:
        def __init__(self):
            self.current_dir = os.getcwd()
            self.assistant = TerminalAssistant()
        def handle(self, req_or_text, language="SK"):
            text = req_or_text.get("payload", {}).get("text", "") if isinstance(req_or_text, dict) else str(req_or_text or "")
            return {"request_id": "TERMINAL_CMD", "success": True, "module": "terminal", "action": "exec", "message": text}


try:
    from navigation_panel import NavigationPanel
except ImportError:
    class NavigationPanel:
        def handle(self, text, language="SK"):
            return {"request_id": "NAV_CMD", "success": True, "module": "navigation", "action": "browse", "message": f"Path: {text}", "data": None}


try:
    from duplicates_panel import DuplicatesPanel
except ImportError:
    class DuplicatesPanel:
        def handle(self, req: dict, language="SK"):
            return {"request_id": req.get("request_id", "UNKNOWN_ID"), "success": True, "module": "duplicates", "action": "resolve", "target": req.get("decision", "UNKNOWN_DECISION")}


terminal_handler = TerminalPanel()


_inspector_runtime = None

def inspector_terminal_request(text, language):
    global _inspector_runtime
    if _inspector_runtime is None:
        _inspector_runtime = RuntimeCore()
        _inspector_runtime.inspektor_general.terminal = terminal_handler
    result = _inspector_runtime.process({"input": text, "language": language, "channel": "terminal"})
    return {"request_id": "TERMINAL_CMD", "module": "terminal", "action": "inspektor_general",
            "success": result.get("status") in ("OK", "pending_confirmation"),
            "message": result.get("message", result.get("response", "")),
            "output": result.get("message", result.get("response", "")), "data": result}
navigation_handler = NavigationPanel()
duplicates_handler = DuplicatesPanel()
trash_handler = TrashPanel()


class BridgeHandler(BaseHTTPRequestHandler):
    def _set_headers(self, status=200):
        self.send_response(status)
        self.send_header("Content-type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Sirius-Token")
        self.end_headers()

    def do_GET(self):
        global httpd_server
        if self.path == "/shutdown":
            self._set_headers()
            self.wfile.write(json.dumps({"status": "SHUTTING DOWN"}).encode("utf-8"))
            shutdown_requested.set()
            return
        if self.path == "/trash":
            self._set_headers()
            self.wfile.write(json.dumps({"status": "OK", "trash": trash_handler.get_manifest()}, ensure_ascii=False, indent=2).encode("utf-8"))
            return
        if self.path == "/proposals":
            self._set_headers()
            proposals = []
            target_file = ALT_PROPOSALS_FILE if os.path.exists(ALT_PROPOSALS_FILE) else (PROPOSALS_FILE if os.path.exists(PROPOSALS_FILE) else None)
            if target_file:
                try:
                    with open(target_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        proposals = data.get("proposals", data) if isinstance(data, dict) else data
                except Exception:
                    pass
            proposals = visible_proposals(sirius.colnik, proposals)
            self.wfile.write(json.dumps({"status": "OK", "proposals": proposals}, ensure_ascii=False, indent=2).encode("utf-8"))
            return
        self._set_headers()
        self.wfile.write(json.dumps({"status": "LIGHTWEIGHT IPC BRIDGE RUNNING"}).encode("utf-8"))

    def do_POST(self):
        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self.send_error(400)
            return
        if self.path == "/cookbook" and not 0 < content_length <= 128 * 1024:
            self.send_error(413)
            return
        try:
            data = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except:
            data = {}

        if not isinstance(data, dict):
            self.send_error(400)
            return
        text = data.get("text", "")
        language = str(data.get("language", "SK")).upper()
        module = data.get("module", "none")
        token = getattr(webview, "token", None)
        supplied = self.headers.get("X-Sirius-Token", "")
        native = bool(token and hmac.compare_digest(supplied.encode(), token.encode()))

        def private_reply(result):
            from inspektor_general.presentation import answer_state
            result={**result,"answer_state":answer_state(result)}
            # Private data is returned only to this authenticated UI, never to
            # the request/response spool, runtime logs, graph, or history files.
            self.send_response(200)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin","*")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(json.dumps({"response":result["message"], "dispatcher_result":{"data":result}},
                                        ensure_ascii=False).encode("utf-8"))

        def clear_generic_consent():
            inspector = sirius.runtime.inspektor_general
            with inspector.lock:
                inspector.reset_session("local")
                inspector._clear_pending()

        if self.path == "/cookbook":
            if not native or set(data) != {"action","language","payload"} or language not in {"SK","EN"}:
                self.send_error(403)
                return
            clear_generic_consent()
            provider = lambda dish,lang: sirius.runtime.envoy_execution_layer.approved_public_recipe(dish,lang,approved=True)
            private_reply(sirius.cookbook.handle(data["action"],language,data["payload"],provider=provider))
            return

        # Block a policy-bypass instruction before cookbook or native app
        # routing can mistake a compound request for an authorized action.
        from inspektor_general.action_boundary import action_reason, refusal
        if ("logical_confirmation" not in data and isinstance(text, str) and module in {"none", "terminal"}
                and action_reason(text) == "consent_boundary"):
            sirius.cookbook.clear()
            clear_generic_consent()
            private_reply(refusal("EN" if language.startswith("EN") else "SK", "consent_boundary"))
            return

        # Exact native private recipe lookups are intercepted BEFORE generic
        # persistence. All other topics keep their previous routing.
        if native and module == "none" and "logical_confirmation" not in data and language in {"SK","EN"} and isinstance(text,str):
            if sirius.cookbook.pending and text.strip().casefold() in {"yes","no","áno","ano","nie"}:
                sirius.cookbook.clear()
                clear_generic_consent()
                from cookbook import response
                msg = "Use the dedicated cookbook buttons after a new request." if language=="EN" else "Zadaj znova recept do chatu a použi aktuálne potvrdenie kuchárky."
                private_reply(response(language,"CANCELLED",msg))
                return
            graph = sirius.runtime.kg_en if language=="EN" else sirius.runtime.kg_sk
            try:
                local = sirius.cookbook.natural(text, language, graph)
            except (OSError,ValueError,TypeError):
                local = sirius.cookbook.error(language)
            if local is not None:
                clear_generic_consent()
                private_reply(local)
                return
        elif native:
            sirius.cookbook.clear()

        # Dedicated local confirmation cannot fall through to an application,
        # terminal, or ENVOY action. The WebView token authenticates only the UI.
        if "logical_confirmation" in data:
            token = getattr(webview, "token", None)
            supplied = self.headers.get("X-Sirius-Token", "")
            choice = data["logical_confirmation"]
            if (not token or not hmac.compare_digest(supplied.encode(), token.encode())
                    or module != "none" or not isinstance(choice, dict)
                    or set(choice) != {"id", "choice"} or choice.get("choice") not in ("yes", "no")
                    or not isinstance(choice.get("id"), str) or not re.fullmatch(r"[a-f0-9]{32}",choice["id"])):
                self.send_error(403)
                return
            text = ("YES" if choice["choice"] == "yes" else "NO") if language.startswith("EN") else ("ÁNO" if choice["choice"] == "yes" else "NIE")

        if text == "trash_action" or module == "trash":
            token = getattr(webview, "token", None)
            supplied = self.headers.get("X-Sirius-Token", "")
            if not token or not hmac.compare_digest(supplied.encode(), token.encode()):
                self.send_error(403)
                return
            trash_result = trash_handler.handle_action(
                sirius.colnik, webview.windows[0] if webview.windows else None,
                data.get("item_key"), data.get("command"), language,
            )
            self._set_headers()
            self.wfile.write(json.dumps({"module_selected": "trash", "dispatcher_result": trash_result}, indent=2, ensure_ascii=False).encode("utf-8"))
            return

        if text == "resolve_proposal" and module in ["duplicates", "triage"]:
            token = getattr(webview, 'token', None)
            supplied = self.headers.get('X-Sirius-Token', '')
            if not token or not hmac.compare_digest(supplied.encode(), token.encode()):
                self.send_error(403)
                return
            target_file = ALT_PROPOSALS_FILE if os.path.exists(ALT_PROPOSALS_FILE) else (
                PROPOSALS_FILE if os.path.exists(PROPOSALS_FILE) else None
            )
            dup_result = resolve_move(
                sirius.colnik, webview.windows[0] if webview.windows else None,
                target_file, data.get("proposal_data", {}), language,
            )
            if dup_result is None:
                with IPC_QUEUE_LOCK:
                    dup_result = duplicates_handler.handle(data.get("proposal_data", {}), language)
            self._set_headers()
            self.wfile.write(json.dumps({"module_selected": module, "dispatcher_result": dup_result}, indent=2, ensure_ascii=False).encode("utf-8"))
            return

        # Application launches are a native-dialog route, not IPC text or
        # a legacy workflow action. The WebView token only authenticates
        # the caller; it is not consent to launch anything.
        from app_launch_approval import handle_application, parse_application_request
        app_id = (parse_application_request(text, terminal=module == "terminal")
                  if module in ("none", "terminal") else None)
        if app_id is not None:
            token = getattr(webview, "token", None)
            supplied = self.headers.get("X-Sirius-Token", "")
            authorized = bool(token and hmac.compare_digest(supplied.encode(), token.encode()))
            if not authorized:
                message = ("SIRIUS: Native local panel required." if language.startswith("EN")
                           else "SIRIUS: Vyžaduje sa lokálny panel.")
                result = {"status": "DENIED", "message": message, "response": message,
                          "inspektor": {"intent": "APP_LAUNCH", "language": language}}
            else:
                sirius.runtime.inspektor_general.reset_session("local")
                result = handle_application(sirius.colnik, webview.windows[0] if webview.windows else None,
                                            app_id, language)
            self._set_headers(200 if authorized else 403)
            self.wfile.write(json.dumps({"module_selected": module, "language": language,
                "input": text, "response": result["message"], "message": result["message"],
                "dispatcher_result": {"request_id": "APP_LAUNCH", "success": result["status"] == "OK",
                    "module": "core", "message": result["message"], "data": result}},
                ensure_ascii=False).encode("utf-8"))
            return

        if module == "terminal":
            self._set_headers()
            self.wfile.write(json.dumps({"module_selected": module, "dispatcher_result": inspector_terminal_request(text, language)}, indent=2, ensure_ascii=False).encode("utf-8"))
            return

        if module == "navigation":
            self._set_headers()
            self.wfile.write(json.dumps({"module_selected": module, "dispatcher_result": navigation_handler.handle(text, language)}, indent=2, ensure_ascii=False).encode("utf-8"))
            return

        if os.path.exists(RES_FILE):
            try:
                os.remove(RES_FILE)
            except:
                pass

        try:
            with open(REQ_FILE, "w", encoding="utf-8") as f:
                packet={"input": text, "language": language}
                if "logical_confirmation" in data:
                    packet["logical_confirmation"] = data["logical_confirmation"]
                json.dump(packet, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[BACKEND_BRIDGE] Chyba pri zápise: {e}")

        response_data = None
        start_time = time.time()
        while time.time() - start_time < 15.0:
            if os.path.exists(RES_FILE):
                try:
                    with open(RES_FILE, "r", encoding="utf-8") as f:
                        response_data = json.load(f).get("output", {})
                    os.remove(RES_FILE)
                    break
                except:
                    time.sleep(0.05)
            else:
                time.sleep(0.05)

        if response_data is None:
            response_data = {"status": "TIMEOUT", "message": "Orchestrator timeout.", "input": text}

        out_msg = response_data.get("response") or response_data.get("message") or str(response_data) if isinstance(response_data, dict) else str(response_data)

        self._set_headers()
        self.wfile.write(json.dumps({
            "module_selected": module,
            "language": language,
            "input": text,
            "response": out_msg,
            "message": out_msg,
            "dispatcher_result": response_data if "success" in response_data else {"request_id": "UI_IPC_RUNTIME", "success": True, "module": "core", "message": out_msg, "data": response_data}
        }, indent=2, ensure_ascii=False).encode("utf-8"))


def start_http_bridge_server():
    global httpd_server
    httpd_server = HTTPServer(('127.0.0.1', 18787), BridgeHandler)
    threading.Thread(target=httpd_server.serve_forever, name="SiriusPanelBridge", daemon=True).start()


class SiriusOrchestrator:
    def __init__(self):
        self.runtime = RuntimeCore()
        from cookbook import CookbookController
        self.cookbook = CookbookController()
        self.runtime.inspektor_general.terminal = terminal_handler
        global _inspector_runtime
        _inspector_runtime = self.runtime
        self.colnik = Colnik()
        self.executor = self.colnik.executor if hasattr(self.colnik, "executor") and self.colnik.executor is not None else Executor()
        self.ui = PanelAPI()
        self.state = {"last_input": None, "last_runtime_output": None}
        
        # Inicializácia Professora pre aktívne učenie cez orchestrátor
        if PROFESSOR_AVAILABLE:
            try:
                self.grammar = GrammarEngine()
                self.committer = AtomicCommitter()
                self.quarantine = StagingQuarantine()
            except Exception as e:
                print(f"[ORCHESTRATOR] Nepodarilo sa inicializovať Professora: {e}")
                
        start_http_bridge_server()
        self.gama_bridge = None
        try:
            from gama_beta_bridge import start_configured_bridge
            self.gama_bridge = start_configured_bridge(self.runtime)
        except (OSError, ValueError):
            print('[GAMA BRIDGE] Most nie je dostupny; skontroluj lokalne sparovanie a port.')

    def _get_entity_metrics(self, entity: str, language: str = "SK") -> str:
        """Exact local active relation counts only; no alias inference or fabricated defaults."""
        if not isinstance(entity,str) or not entity.strip():return ""
        label="[METRIC]" if language=="EN" else "[METRIKA]"
        try:
            from runtime5.TECHNIC import _edges,ALIASES
            kg=getattr(self.runtime,"kg_en" if language=="EN" else "kg_sk",None)
            if kg is None:return ""
            nodes=getattr(kg,"entities",{})
            if entity not in nodes:return ""
            edges=[e for e in _edges(kg) if e["relation"].strip().casefold() not in ALIASES
                   and str(e.get("status","")).casefold() not in {"pending","proposed","quarantined","draft","rejected"}]
            outgoing=sum(e["source"]==entity and e["target"]!=entity for e in edges)
            incoming=sum(e["target"]==entity and e["source"]!=entity for e in edges)
            return f"{label} {entity}:{outgoing}:{incoming} (stored relations out/in)" if language=="EN" else f"{label} {entity}:{outgoing}:{incoming} (uložené vzťahy von/dnu)"
        except (ValueError,TypeError,AttributeError,KeyError):return ""

    def format_panel_output(self, raw_result, entity_hint: str = None, language: str = "SK") -> str:
        main_text = ""
        ent = None
        from inspektor_general.presentation import display_math
        is_en = (str(language).upper() == "EN")

        if isinstance(raw_result, dict):
            main_text = raw_result.get("human_response") or raw_result.get("response") or raw_result.get("message") or ""
            inspector = raw_result.get("inspektor", {})
            if inspector and inspector.get("intent") != "RUNTIME" and not raw_result.get("entity"):
                return display_math(main_text)
            ent = raw_result.get("entity") or raw_result.get("args", {}).get("entity")

            from runtime5.deterministic_synthesis import append_panel_summary
            main_text = append_panel_summary(raw_result, main_text, language)

        elif isinstance(raw_result, str):
            main_text = raw_result

        if not main_text:
            # Missing output is not successful learning or command execution.
            main_text = ("SIRIUS: The request ended without a response. Successful execution is not confirmed." if is_en else
                         "SIRIUS: Požiadavka skončila bez odpovede. Úspešné vykonanie nie je potvrdené.")

        # Strip only the old trailing diagnostic suffix, never infer a topic from query words.
        for existing_label in ("[METRIKA]","[METRIC]"):
            separator=f"\n---\n{existing_label}"
            if separator in main_text:
                left,tail=main_text.rsplit(separator,1)
                if "\n" not in tail:main_text=left
        main_text=display_math(main_text)
        metric_line=self._get_entity_metrics(ent,"EN" if is_en else "SK") if ent else ""
        return f"{main_text}\n---\n{metric_line}" if metric_line else main_text

    def run(self):
        # SIRIUS_SAFE_EXIT_V1
        try:
            self._run_main_loop()
        finally:
            print("[SIRIUS EXIT] Ukladam KG a stav Runtime...")
            self.runtime.shutdown()
            print("[SIRIUS EXIT] Runtime shutdown dokončeny.")

    def _professor_idle_batch(self):
        from tempfile import NamedTemporaryFile
        from runtime5.kg_export_import_5 import KGExportImport5
        from runtime5.TECHNIC import explore, topic_fact_inventory
        from professor.content_quality import classify_content, professor_evidence_filter
        from professor.technic_explanation import enrich_explanation, explanation, idle_topic_priority, related_topics, topic_index
        from professor.technic_explanation import formation_proposal, is_incomplete_target, protected_topics, topic_aliases
        from runtime5.deterministic_synthesis import rephrase_explanation
        from runtime5.diagnostics import professor_decision

        language = self._professor_language
        english = language == "EN"
        kg = self.runtime.kg_en if english else self.runtime.kg_sk
        graph_path = Path(self.runtime.en_file if english else self.runtime.sk_file)

        def foreground_pending():
            return shutdown_requested.is_set() or os.path.exists(REQ_FILE)

        def yield_before_scan():
            if not foreground_pending():
                return False
            print(f"[PROFESSOR IDLE] {language}: checked=0, saved=0 (foreground pending)")
            return True

        # Use the same single writer as before. Yield between bounded work
        # phases rather than starting an entire idle batch for a queued request.
        if yield_before_scan():
            return
        aliases = topic_aliases(kg.entities)
        protected = protected_topics(kg, language)
        if yield_before_scan():
            return
        content_types = classify_content(kg, language, protected=protected)
        if yield_before_scan():
            return
        index = topic_index(kg.entities, language, aliases, protected=protected,
                            excluded=content_types)
        edge_filter = professor_evidence_filter(content_types)
        def target_filter(target):
            return not is_incomplete_target(target, language)

        if yield_before_scan():
            return
        inventory = topic_fact_inventory(kg, language, target_filter, edge_filter=edge_filter)
        if yield_before_scan():
            return
        supported = inventory.keys() | protected
        candidate = formation_proposal("rosa", kg.get_attributes("rosa") or {}, language)
        proposal_signature = tuple(candidate.values()) if candidate else None
        reported = getattr(self, "_reported_formation_proposal", None)
        if candidate and proposal_signature != reported:
            already_stored = any(
                all(row.get(key) == candidate[key] for key in ("source", "relation", "target"))
                for row in kg.relations
            )
            if not already_stored:
                professor_decision(language, "rosa", "formation_relation_proposed", proposal=candidate)
            self._reported_formation_proposal = proposal_signature
        index = {phrase: keys & supported for phrase, keys in index.items() if keys & supported}
        named_topics = {key for keys in index.values() for key in keys}
        priorities = {key: idle_topic_priority(key, language, inventory.get(key, ()))
                      for key in named_topics}
        ordered = tuple(sorted(named_topics, key=lambda key: (priorities[key], key)))
        previous_entities, start = self._professor_scan.get(language, (None, 0))
        topic_state = getattr(self, "_professor_topics", {})
        cursor = start if ordered == previous_entities else 0
        visited_before, pending_before = (
            topic_state.get(language, (set(), {})) if cursor else (set(), {})
        )
        visited, pending = visited_before.copy(), pending_before.copy()

        changes = []
        saved_subjects = []
        missing = object()

        def restore_explanations():
            for attrs, previous in changes:
                if previous is missing:
                    attrs.pop("professor_explanation", None)
                else:
                    attrs["professor_explanation"] = previous

        scanned = 0
        self._professor_language = "SK" if english else "EN"
        print(f"[PROFESSOR IDLE] {language}: offset={cursor}, entities={len(kg.entities)}, "
              f"eligible_topics={len(ordered)}, protected_topics={len(protected)}, "
              f"procedures={sum(kind == 'procedure' for kind in content_types.values())}, "
              f"definition_only={sum(kind == 'definition_only' for kind in content_types.values())}")

        try:
            while scanned < 32 and len(visited) < len(ordered):
                if foreground_pending():
                    break
                parent = None
                while ordered[cursor] in visited:
                    cursor += 1
                next_topic = ordered[cursor]
                # Related topics may jump the queue, but never outrank stronger evidence.
                related = next((topic for topic in pending
                                if priorities[topic] == priorities[next_topic]), None)
                if related is not None:
                    subject = related
                    parent = pending.pop(subject)
                    print(f"[PROFESSOR IDLE] {language}: related topic {parent} -> {subject}")
                else:
                    subject = next_topic
                    pending.pop(subject, None)
                    cursor += 1
                visited.add(subject)
                scanned += 1
                entity = kg.entities.get(subject)
                if not isinstance(entity, dict):
                    continue
                attrs = entity.get("attributes")
                if not isinstance(attrs, dict):
                    continue

                result = explore(kg, subject, language=language, target_filter=target_filter,
                                 exact_topic=True, edge_filter=edge_filter)
                if foreground_pending():
                    break
                if result.get("status") != "ok" or result.get("entity") != subject:
                    if parent is not None:
                        print(f"[PROFESSOR IDLE] {language}: analysis {subject}: "
                              f"status={result.get('status')}, resolved={result.get('entity')}")
                    continue
                for topic in related_topics(result, index, language):
                    if topic not in visited:
                        pending.setdefault(topic, subject)
                record = explanation(result, language)
                if parent is not None:
                    print(f"[PROFESSOR IDLE] {language}: analysis {subject}: "
                          f"facts={len(result['facts'])}, context={len(result['context'])}, "
                          f"conclusions={len(result['conclusions'])}, candidate={bool(record)}")
                if record is None:
                    if parent is not None:
                        professor_decision(language, subject, "no_eligible_explanation",
                                           related_from=parent, facts=len(result["facts"]))
                    continue
                previous = attrs.get("professor_explanation", missing)
                rewritten = None if result.get("conclusions") else rephrase_explanation(record, subject)
                proton = next((item for item in record.get("conclusions", [])
                               if item.get("rule_id") == "atomic_number_to_protons"), None)
                if (proton and isinstance(previous, dict)
                        and previous.get("language") == language
                        and isinstance(previous.get("text"), str)
                        and isinstance(previous.get("premises"), list)
                        and isinstance(previous.get("conclusions", []), list)
                        and all(isinstance(item, dict) for item in previous.get("conclusions", []))
                        and not any(item.get("rule_id") == proton["rule_id"]
                                    for item in previous.get("conclusions", []))):
                    premises = previous["premises"] + [
                        fact for fact in proton["premises"] if fact not in previous["premises"]
                    ]
                    label = "Rule" if english else "Pravidlo"
                    text = (f"{subject[:1].upper()}{subject[1:]} "
                            f"{proton['relation']} {proton['target']}. {label}: {proton['rule']}")
                    record = {**previous, "text": f"{previous['text']} {text}".strip(),
                              "premises": premises,
                              "conclusions": [*previous.get("conclusions", []), proton]}
                elif previous is not missing:
                    enriched = enrich_explanation(previous, record, language)
                    if enriched is not None:
                        record, rewritten = enriched, None
                    elif (not rewritten or not isinstance(previous, dict)
                            or previous.get("premises") != record["premises"]
                            or previous.get("text") not in (record["text"], rewritten)):
                        professor_decision(language, subject, "no_new_supported_content",
                                           related_from=parent)
                        continue
                if rewritten:
                    record = {**record, "text": rewritten}
                if previous == record or (isinstance(previous, dict) and previous.get("text") == record["text"]):
                    professor_decision(language, subject, "unchanged", related_from=parent)
                    continue
                changes.append((attrs, previous))
                saved_subjects.append((subject, parent))
                attrs["professor_explanation"] = record

            if changes:
                if foreground_pending():
                    restore_explanations()
                    return

                if not graph_path.is_file():
                    raise FileNotFoundError(graph_path)
                with NamedTemporaryFile(
                    dir=graph_path.parent, suffix=".json", delete=False
                ) as temporary:
                    temporary_path = Path(temporary.name)
                try:
                    result = KGExportImport5(kg).export_to_file(str(temporary_path.resolve()))
                    if result.get("status") != "ok":
                        raise RuntimeError(result.get("error", "Graph export failed"))
                    if foreground_pending():
                        restore_explanations()
                        return
                    os.replace(temporary_path, graph_path)
                finally:
                    temporary_path.unlink(missing_ok=True)
                for subject, parent in saved_subjects:
                    professor_decision(language, subject, "saved", related_from=parent)

            if len(visited) == len(ordered):
                cursor, visited, pending = 0, set(), {}
            self._professor_scan[language] = ordered, cursor
            topic_state[language] = visited, pending
            self._professor_topics = topic_state
            print(f"[PROFESSOR IDLE] {language}: checked={scanned}, saved={len(changes)}")

        except Exception:
            restore_explanations()
            raise

    def _run_main_loop(self):
        professor_last_input = time.monotonic()
        professor_next_batch = 0.0
        self._professor_language = "SK"
        self._professor_scan = {}
        while not shutdown_requested.is_set():
            try:
                user_input = ""
                input_language = "SK"
                logical_confirmation = None
                logical_confirmation_present = False

                if os.path.exists(REQ_FILE):
                    try:
                        with open(REQ_FILE, "r", encoding="utf-8") as rf:
                            req_payload = json.load(rf)
                        os.remove(REQ_FILE)
                        if isinstance(req_payload, dict):
                            user_input = req_payload.get("input", "")
                            input_language = str(req_payload.get("language", "SK")).upper()
                            if "logical_confirmation" in req_payload:
                                logical_confirmation_present = True
                                logical_confirmation = req_payload["logical_confirmation"]
                        else:
                            user_input = str(req_payload)
                    except Exception:
                        user_input = ""
                else:
                    user_input_raw = self.ui.get_user_input()
                    if isinstance(user_input_raw, dict):
                        user_input = user_input_raw.get("input", "")
                        input_language = str(user_input_raw.get("language", "SK")).upper()
                    else:
                        user_input = str(user_input_raw or "")

                if not user_input:
                    now = time.monotonic()
                    if (
                        now - professor_last_input >= 45
                        and now >= professor_next_batch
                        and not os.path.exists(REQ_FILE)
                        and not shutdown_requested.is_set()
                    ):
                        professor_next_batch = now + 2
                        try:
                            with self.runtime.inspektor_general.lock:
                                self._professor_idle_batch()
                        except Exception as error:
                            print(f"[PROFESSOR IDLE ERROR] {error}")
                    shutdown_requested.wait(0.1)
                    continue

                professor_last_input = time.monotonic()
                self.state["last_input"] = user_input

                # Runtime owns learning, confirmation and duplicate checks for both languages.
                extracted_entity = None
                runtime_out = None

                if runtime_out is None:
                    try:
                        packet={"input": user_input, "language": input_language}
                        if logical_confirmation_present:
                            packet["logical_confirmation"] = logical_confirmation
                        runtime_out = self.runtime.process(packet)
                    except Exception as ex:
                        runtime_out = {
                            "status": "ERROR",
                            "response": "SIRIUS: Processing failed. Check the local diagnostic log." if input_language == "EN" else "SIRIUS: Spracovanie zlyhalo. Pozri miestny diagnostický výpis.",
                            "error": str(ex)
                        }

                self.state["last_runtime_output"] = runtime_out

                if isinstance(runtime_out, dict):
                    extracted_entity = runtime_out.get("entity") or runtime_out.get("args", {}).get("entity") or extracted_entity

                if not extracted_entity and user_input:
                    words = [w.strip("?.,!;:'\'") for w in user_input.strip().split()]
                    candidates = [w for w in words if w.lower() not in {"what", "is", "are", "co", "čo", "kto", "kde", "ako", "sa", "does", "do"}]
                    if candidates:
                        extracted_entity = candidates[0]

                final_panel_text = self.format_panel_output(runtime_out, entity_hint=extracted_entity, language=input_language)

                bridge_payload = runtime_out if isinstance(runtime_out, dict) else {"status": "OK", "data": runtime_out}
                from inspektor_general.presentation import answer_state
                bridge_payload["answer_state"] = answer_state(bridge_payload)
                bridge_payload["response"] = final_panel_text
                bridge_payload["message"] = final_panel_text

                try:
                    with open(RES_FILE, "w", encoding="utf-8") as wf:
                        json.dump({"output": bridge_payload}, wf, ensure_ascii=False, indent=2)
                except Exception:
                    pass

                if isinstance(runtime_out, dict):
                    self.ui.update({"status": "SUCCESS", "message": final_panel_text, "response": final_panel_text, "data": runtime_out})
                else:
                    self.ui.update({"status": "OK", "message": final_panel_text, "response": final_panel_text})

            except KeyboardInterrupt:
                break
            except Exception as e:
                traceback.print_exc()
                self.ui.show_error(str(e))

# SIRIUS_INTEGRATED_UI_V1
def start_integrated_ui():
    ui_file = (
        Path(getattr(sys, "_MEIPASS", BASE_DIR))
        / "UI_PANEL" / "ui" / "index.html"
    )

    if not ui_file.is_file():
        raise FileNotFoundError(
            f"SIRIUS UI PANEL nenajdeny: {ui_file}"
        )

    window = webview.create_window(
        "SIRIUS LOCAL AI - AKTUALIZOVANA BETA",
        url=ui_file.as_uri(),
        width=1280,
        height=850,
        min_size=(900, 600),
        text_select=True,
    )

    def on_window_closed():
        shutdown_requested.set()

    window.events.closed += on_window_closed
    webview.start()


if __name__ == "__main__":
    if '--autonomy-once' in sys.argv:
        from tempfile import gettempdir

        scan = Path(os.environ.get('SIRIUS_AUTONOMY_SCAN_ROOT', '')).resolve()
        archive = Path(os.environ.get('SIRIUS_ARCHIVE_DESTINATION', '')).resolve()
        temp_root = Path(gettempdir()).resolve()
        if (scan.name != 'scan' or archive.name != 'archiv'
                or scan.parent != archive.parent or scan.parent.parent != temp_root
                or not scan.parent.name.startswith('SIRIUS_AUTONOMY_EXE_TEST_')
                or not scan.is_dir() or not archive.is_dir()):
            raise SystemExit('STOP: Neplatne skusobne priecinky Autonomie.')

        from AUTONOMY.autonomy import Autonomy

        print('[AUTONOMY ONCE] Zacinam skusobny cyklus.')
        outcome = Autonomy().cycle()
        print('[AUTONOMY ONCE] Cyklus skoncil:', outcome.get('status', 'bez statusu') if isinstance(outcome, dict) else type(outcome).__name__)

    autonomy_worker = None
    if '--autonomy' in sys.argv and '--autonomy-once' not in sys.argv:
        scan_value = os.environ.get('SIRIUS_AUTONOMY_SCAN_ROOT')
        archive_value = os.environ.get('SIRIUS_ARCHIVE_DESTINATION')
        if not scan_value or not archive_value:
            raise SystemExit('AUTONOMY: Nastav skenovany priecinok aj archiv.')
        scan, archive = Path(scan_value), Path(archive_value)
        if not scan.is_absolute() or not archive.is_absolute():
            raise SystemExit('AUTONOMY: Vyzdaduju sa absolutne cesty.')
        scan, archive = scan.resolve(), archive.resolve()
        if (not scan.is_dir() or not archive.is_dir()
                or scan.is_relative_to(archive) or archive.is_relative_to(scan)):
            raise SystemExit('AUTONOMY: Sken a archiv musia byt existujuce a oddelene priecinky.')

        def run_autonomy():
            try:
                from AUTONOMY.autonomy import Autonomy
                autonomy = Autonomy()
                while not shutdown_requested.is_set():
                    print('[AUTONOMY] Zacinam cyklus.')
                    result = autonomy.cycle()
                    if result.get('status') == 'STOP':
                        print('[AUTONOMY] Guard zastavil dalsie cykly.')
                        break
                    shutdown_requested.wait(300)
            except Exception:
                print('[AUTONOMY] Cyklus zastaveny po chybe.')
                traceback.print_exc()

        autonomy_worker = threading.Thread(target=run_autonomy, name='SiriusAutonomy')

    sirius = SiriusOrchestrator()
    worker = threading.Thread(target=sirius.run, daemon=False)
    worker.start()

    try:
        if autonomy_worker is not None:
            autonomy_worker.start()
        start_integrated_ui()
    finally:
        shutdown_requested.set()
        if sirius.gama_bridge is not None:
            sirius.gama_bridge.shutdown()
            sirius.gama_bridge.server_close()
        if autonomy_worker is not None and autonomy_worker.ident is not None:
            autonomy_worker.join()

        # Cakame na dokoncenie spracovania a ulozenie KG.
        worker.join()

        # Az po ukonceni Runtime zastavime HTTP bridge.
        if httpd_server is not None:
            httpd_server.shutdown()
            httpd_server.server_close()

        print("[SIRIUS EXIT] Bezpecne vypinanie dokoncene.")
