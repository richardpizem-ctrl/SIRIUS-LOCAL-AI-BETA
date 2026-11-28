import os
import json

class PanelAPI:
    """
    Pokročilé API pre UI PANEL (IPC Mód).
    Namiesto blokujúceho terminálu komunikuje cez zdieľané JSON súbory,
    čím umožňuje Orchestrátoru bežať plynule na pozadí.
    """

    def __init__(self):
        print("[UI_PANEL] PanelAPI initialized (IPC Mode)")
        
        # Cesty pre komunikačné súbory medzi Bridge a Orchestrátorom
        self.ipc_dir = "C:/SIRIUS_ARCHIVE/IPC_DATA"
        self.req_file = os.path.join(self.ipc_dir, "ui_request.json")
        self.res_file = os.path.join(self.ipc_dir, "ui_response.json")
        
        # Uistíme sa, že priečinok existuje
        os.makedirs(self.ipc_dir, exist_ok=True)
        
        # Pri štarte vyčistíme staré odpovede, ak nejaké ostali
        if os.path.exists(self.res_file):
            try:
                os.remove(self.res_file)
            except:
                pass

    def get_user_input(self):
        """
        Namiesto čakania na konzolu, len bleskovo skontroluje,
        či backend_bridge nevytvoril novú požiadavku od používateľa.
        """
        if os.path.exists(self.req_file):
            try:
                with open(self.req_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Súbor s požiadavkou okamžite vymažeme
                os.remove(self.req_file)
                
                # ⭐ OPRAVA: Okamžite vymažeme aj starú odpoveď, aby Bridge nenačítal cache!
                if os.path.exists(self.res_file):
                    os.remove(self.res_file)
                
                return data.get("input", "")
            except Exception as e:
                print(f"[UI_PANEL] Chyba pri čítaní požiadavky: {e}")
                return None
                
        # Ak nič nepríde, vráti None a Orchestrátor ide ďalej
        return None

    def update(self, output):
        """
        Výsledok z Orchestrátora (RuntimeCore/Execute) nezobrazí len do konzoly,
        ale zapíše ho do JSON súboru, odkiaľ si ho prevezme backend_bridge.
        """
        try:
            with open(self.res_file, 'w', encoding='utf-8') as f:
                json.dump({"output": output}, f, ensure_ascii=False, indent=2)
            print(f"[UI_PANEL] Odpoveď pre panel bola úspešne vygenerovaná.")
        except Exception as e:
            print(f"[UI_PANEL] Chyba pri zápise odpovede: {e}")

    def show_error(self, msg):
        """
        Cez rovnaký kanál pošleme aj kritické chyby priamo do prehliadača.
        """
        self.update({"status": "ERROR", "message": str(msg)})