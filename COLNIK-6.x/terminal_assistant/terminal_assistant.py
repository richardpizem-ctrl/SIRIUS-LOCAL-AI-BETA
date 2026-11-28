import json
import os
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

# ============================================
# IPC KOMUNIKAČNÉ CESTY K ORCHESTRÁTORU
# ============================================
from sirius_paths import IPC_DIR as CENTRAL_IPC_DIR, COLNIK_IPC_DIR as CENTRAL_COLNIK_IPC_DIR
IPC_DIR = str(CENTRAL_IPC_DIR)
IPC_COLNIK_DIR = str(CENTRAL_COLNIK_IPC_DIR)
REQ_FILE = os.path.join(IPC_DIR, "ui_request.json")
RES_FILE = os.path.join(IPC_DIR, "ui_response.json")

PROPOSALS_FILE = os.path.join(IPC_COLNIK_DIR, "proposals.json")
ALT_PROPOSALS_FILE = os.path.join(IPC_DIR, "proposals.json")
COLNIK_RESPONSES = os.path.join(IPC_COLNIK_DIR, "responses.json")

os.makedirs(IPC_DIR, exist_ok=True)
os.makedirs(IPC_COLNIK_DIR, exist_ok=True)

httpd = None

# ============================================
# TERMINAL PANEL - INTEGROVANÝ S TERMINAL ASSISTANT
# ============================================
class TerminalPanel:
    def __init__(self):
        self.current_dir = os.getcwd()
        # Inicializácia bezpečnostného asistenta Colníka (Pilier 0 - TimeCore + Pravidlá)
        try:
            from terminal_assistant.terminal_assistant import TerminalAssistant
            self.assistant = TerminalAssistant()
            print("[TERMINAL_PANEL] TerminalAssistant úspešne naštartovaný.")
        except Exception as e:
            self.assistant = None
            print(f"[TERMINAL_PANEL] Upozornenie: TerminalAssistant sa nepodarilo načítať: {e}")

    def handle(self, text, language):
        command_raw = text.strip()
        
        # 1. Bezpečnostná kontrola príkazu cez TerminalAssistant
        if self.assistant:
            check_result = self.assistant.check_command(command_raw)
            status = check_result.get("status", "ALLOW")
            category = check_result.get("category", "UNKNOWN")
            
            if status == "FORBID":
                return {
                    "request_id": "TERMINAL_CMD",
                    "success": False,
                    "module": "terminal",
                    "action": "blocked",
                    "message": f"❌ PRÍKAZ ZAKÁZANÝ BEZPEČNOSTNÝM PRAVIDLOM (Kategória: {category})",
                    "data": check_result
                }

        parts = command_raw.split(" ", 1)
        command = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else ""
        output = ""

        if command == "shutdown":
            try:
                urllib.request.urlopen("http://localhost:8080/shutdown")
                output = "BACKEND SA VYPÍNA..."
            except Exception as e:
                output = f"CHYBA PRI SHUTDOWN: {e}"
        elif command == "echo":
            output = arg
        elif command in ["ls", "dir"]:
            try:
                output = "\n".join(os.listdir(self.current_dir))
            except Exception as e:
                output = f"CHYBA: {e}"
        elif command == "cd":
            try:
                os.chdir(arg if arg else self.current_dir)
                self.current_dir = os.getcwd()
                output = f"DIR ZMENENÝ NA: {self.current_dir}"
            except Exception as e:
                output = f"CHYBA: {e}"
        elif command == "pwd":
            output = self.current_dir
        elif command == "help":
            output = "DOSTUPNÉ PRÍKAZY:\necho TEXT\nls / dir\ncd PATH\npwd\nclear\nshutdown\nhelp"
        else:
            output = f"NEZNÁMY PRÍKAZ: {command}"
            
        return {
            "request_id": "TERMINAL_CMD",
            "success": True,
            "module": "terminal",
            "action": command,
            "message": output,
            "data": None
        }

# ============================================
# NAVIGATION PANEL
# ============================================
class NavigationPanel:
    def handle(self, text, language):
        target_path = text.strip()
        if not target_path or target_path.lower() in ["naviguj", "mapuj", "start"]:
            target_path = os.path.abspath(os.sep)
            
        if not os.path.exists(target_path):
            return {
                "request_id": "NAV_CMD",
                "success": False,
                "module": "navigation",
                "action": "browse",
                "message": f"Chyba: Zadaná cesta neexistuje ({target_path})",
                "data": None
            }
            
        try:
            items = os.listdir(target_path)
            folders = [f"[ZLOŽKA] {i}" for i in items if os.path.isdir(os.path.join(target_path, i))]
            files = [f"[SÚBOR]  {i}" for i in items if os.path.isfile(os.path.join(target_path, i))]
            
            output = f"OBSAH SYSTÉMU: {target_path}\n" + ("=" * 50) + "\n"
            if folders: output += "\n".join(folders) + "\n"
            if files: output += "\n".join(files) + "\n"
            if not folders and not files: output += "Priečinok je prázdny."
                
            return {
                "request_id": "NAV_CMD",
                "success": True,
                "module": "navigation",
                "action": "browse",
                "message": output,
                "data": None
            }
        except Exception as e:
            return {
                "request_id": "NAV_CMD",
                "success": False,
                "module": "navigation",
                "action": "browse",
                "message": f"Chyba prístupu: {e}",
                "data": None
            }

# ============================================
# DUPLICATES PANEL - AKTUALIZOVANÝ (S ČISTENÍM PROPOSALS)
# ============================================
class DuplicatesPanel:
    def handle(self, req: dict) -> dict:
        rid = req.get("request_id", "UNKNOWN_ID")
        decision = req.get("decision", "UNKNOWN_DECISION")
        
        print(f"[DUPLICATES_PANEL] Spracovávam duplicitu: {rid}")
        print(f"  Rozhodnutie OWNERA: {decision}")
        
        time.sleep(0.2)

        # 1. Zápis rozhodnutia pre Orchestrátor do responses.json (ZACHOVANIE PAMÄTI)
        response_entry = {
            "request_id": rid,
            "status": "RESOLVED",
            "decision": decision,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")
        }
        
        try:
            responses = []
            if os.path.exists(COLNIK_RESPONSES):
                with open(COLNIK_RESPONSES, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                    if content:
                        data = json.loads(content)
                        if isinstance(data, dict):
                            responses = data.get("responses", [])
                        elif isinstance(data, list):
                            responses = data
            
            responses.append(response_entry)
            
            with open(COLNIK_RESPONSES, "w", encoding="utf-8") as f:
                json.dump({"responses": responses}, f, indent=2, ensure_ascii=False)
            print(f"[DUPLICATES_PANEL] Rozhodnutie '{decision}' úspešne zapísané pre Orchestrátor.")
        except Exception as e:
            print(f"[DUPLICATES_PANEL] Chyba pri zápise do responses.json: {e}")

        # 2. Okamžité vyčistenie vybaveného návrhu z proposals.json (ZMIZNUTIE Z UI)
        try:
            target_file = ALT_PROPOSALS_FILE if os.path.exists(ALT_PROPOSALS_FILE) else PROPOSALS_FILE if os.path.exists(PROPOSALS_FILE) else None
            if target_file and os.path.exists(target_file):
                with open(target_file, "r", encoding="utf-8") as f:
                    prop_data = json.load(f)
                
                proposals_list = []
                if isinstance(prop_data, dict) and "proposals" in prop_data:
                    proposals_list = prop_data["proposals"]
                elif isinstance(prop_data, list):
                    proposals_list = prop_data
                
                # Filtrujeme preč ten návrh, ktorý sa práve vyriešil
                new_proposals = [p for p in proposals_list if p.get("request_id") != rid and p.get("proposal_id") != rid]
                
                if isinstance(prop_data, dict) and "proposals" in prop_data:
                    prop_data["proposals"] = new_proposals
                else:
                    prop_data = new_proposals
                    
                with open(target_file, "w", encoding="utf-8") as f:
                    json.dump(prop_data, f, indent=2, ensure_ascii=False)
                print(f"[DUPLICATES_PANEL] Návrh {rid} bol úspešne odstránený z aktívnych proposals.json.")
        except Exception as e:
            print(f"[DUPLICATES_PANEL] Chyba pri čistení proposals.json: {e}")

        return {
            "request_id": rid,
            "success": True,
            "module": "duplicates",
            "action": "resolve",
            "target": decision
        }

# Inicializácia panelov
terminal_handler = TerminalPanel()
navigation_handler = NavigationPanel()
duplicates_handler = DuplicatesPanel()

class BridgeHandler(BaseHTTPRequestHandler):

    def _set_headers(self):
        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        global httpd

        if self.path == "/shutdown":
            self._set_headers()
            self.wfile.write(json.dumps({"status": "SHUTTING DOWN"}).encode("utf-8"))
            import threading
            threading.Thread(target=lambda: (httpd.shutdown(), os._exit(0))).start()
            return

        if self.path == "/proposals":
            self._set_headers()
            proposals = []
            target_file = ALT_PROPOSALS_FILE if os.path.exists(ALT_PROPOSALS_FILE) else PROPOSALS_FILE if os.path.exists(PROPOSALS_FILE) else None
                
            if target_file:
                try:
                    with open(target_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        proposals = data.get("proposals", data) if isinstance(data, dict) else data
                except Exception:
                    pass
            
            self.wfile.write(json.dumps({"status": "OK", "proposals": proposals}, ensure_ascii=False, indent=2).encode("utf-8"))
            return

        self._set_headers()
        self.wfile.write(json.dumps({"status": "LIGHTWEIGHT IPC BRIDGE RUNNING"}).encode("utf-8"))

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        try:
            data = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except:
            data = {}

        text = data.get("text", "")
        language = data.get("language", "SK")
        module = data.get("module", "none")

        # ⭐ ZÁCHYT ROZHODNUTIA PRE DUPLIKÁTY
        if text == "resolve_proposal" and module in ["duplicates", "triage"]:
            prop_data = data.get("proposal_data", {})
            dup_result = duplicates_handler.handle(prop_data)
            self._set_headers()
            self.wfile.write(json.dumps({"module_selected": module, "dispatcher_result": dup_result}, indent=2).encode("utf-8"))
            return

        # ⭐ ZÁCHYT TERMINÁLU A NAVIGÁCIE
        if module == "terminal":
            self._set_headers()
            self.wfile.write(json.dumps({"module_selected": module, "dispatcher_result": terminal_handler.handle(text, language)}, indent=2).encode("utf-8"))
            return

        if module == "navigation":
            self._set_headers()
            self.wfile.write(json.dumps({"module_selected": module, "dispatcher_result": navigation_handler.handle(text, language)}, indent=2).encode("utf-8"))
            return

        # ==================================
        # SMEROVANIE DO ORCHESTRÁTORA
        # ==================================
        print(f"[BACKEND_BRIDGE] Smerujem dopyt do Orchestrátora cez IPC [Jazyk: {language}]: {text}")
        if os.path.exists(RES_FILE):
            try: os.remove(RES_FILE)
            except: pass

        try:
            with open(REQ_FILE, 'w', encoding='utf-8') as f:
                json.dump({"input": text, "language": language}, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[BACKEND_BRIDGE] Chyba pri zápise: {e}")

        response_data = None
        start_time = time.time()
        while time.time() - start_time < 5.0:
            if os.path.exists(RES_FILE):
                try:
                    with open(RES_FILE, 'r', encoding='utf-8') as f:
                        response_data = json.load(f).get("output", {})
                    os.remove(RES_FILE)
                    break
                except:
                    time.sleep(0.05)
            else:
                time.sleep(0.05)

        if response_data is None:
            response_data = {"status": "TIMEOUT", "message": "Orchestrator timeout.", "input": text}

        self._set_headers()
        self.wfile.write(json.dumps({
            "module_selected": module,
            "language": language,
            "input": text,
            "dispatcher_result": response_data if "success" in response_data else {
                "request_id": "UI_IPC_RUNTIME", "success": True, "module": "core", "message": str(response_data.get("message", "OK")), "data": response_data
            }
        }, indent=2, ensure_ascii=False).encode("utf-8"))

def run_server():
    global httpd
    httpd = HTTPServer(("", 8080), BridgeHandler)
    print("[BACKEND_BRIDGE] Ľahký IPC Bridge beží na porte 8080...")
    httpd.serve_forever()

if __name__ == "__main__":
    run_server()