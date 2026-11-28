class Dispatcher:
    """
    UI PANEL – ACTION DISPATCHER
    Rozhoduje, ktorý modul vykoná akciu podľa typu requestu,
    vrátane korekcie stavov pre Envoy vyslanca a interaktívne voľby [ÁNO / NIE].
    """

    def __init__(self):
        # Stavová premenná pre aktívne Envoy potvrdenie v UI
        self.pending_envoy_entity = None

    def dispatch(self, req: dict) -> str:
        """
        Vráti názov modulu, ktorý má spracovať request.
        """
        if not isinstance(req, dict):
            return "unknown"

        action = req.get("action", "").lower()
        payload = req.get("payload", {})

        # ⭐ ENVOY / INTERAKTÍVNE STAVY (ÁNO / NIE)
        if action in ("envoy_confirm", "envoy_yes", "ano", "yes"):
            return "envoy_deploy"

        if action in ("envoy_cancel", "envoy_no", "nie", "no"):
            self.pending_envoy_entity = None
            return "core"

        if action in ("delete_duplicate", "resolve_duplicate"):
            return "duplicates"

        if action in ("triage_folder", "move_folder"):
            return "triage"

        if action in ("navigate", "open_folder", "open_file"):
            return "navigation"

        if action in ("run_terminal", "execute_command"):
            return "terminal"

        if action in ("update_config", "set_config"):
            return "config"

        if action in ("query", "chat", "message", ""):
            return "core"

        # fallback
        return "unknown"

    def handle_response(self, response_data: dict) -> dict:
        """
        Koriguje stavy prichádzajúce z backendu. 
        Ak systém detekuje čiastočné/chybajúce dáta, aktivuje Envoy kontext.
        """
        if isinstance(response_data, dict):
            if response_data.get("prompt_envoy") is True:
                self.pending_envoy_entity = response_data.get("entity")
                response_data["ui_mode"] = "ENVOY_PROMPT"
                response_data["message"] = (
                    f"SIRIUS: O entite '{self.pending_envoy_entity}' nemám dostatok detailov. "
                    f"Chceš vyslať Envoy pre doplnenie dát? [ÁNO / NIE]"
                )
        return response_data