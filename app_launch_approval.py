"""Trusted native confirmation for one catalogue application; no textual YES."""
from uuid import uuid4
import time

from app_launch_policy import parse_application_request, resolve_app

def handle_application(colnik, window, app_id, language):
    en = str(language).upper().startswith("EN")
    def reply(status, sk, english):
        message = "SIRIUS: " + (english if en else sk)
        return {"status": status, "message": message, "response": message,
                "inspektor": {"intent": "APP_LAUNCH", "language": "EN" if en else "SK"}}
    if not app_id:
        return reply("DENIED", "Neznáma alebo nepodporovaná aplikácia. Použi presný názov podporovanej aplikácie.",
                     "Unknown or unsupported application. Use the exact name of a supported application.")
    if colnik is None or window is None:
        return reply("DENIED", "Otvorenie aplikácie vyžaduje potvrdenie v lokálnom paneli.",
                     "Opening an application requires confirmation in the local panel.")
    try:
        params = resolve_app(app_id)
        proposal = {"request_id": uuid4().hex, "origin": "USER", "action": "OPEN_APP",
                    "target": params["target"],
                    "payload": {key: value for key, value in params.items() if key != "target"},
                    "_epoch_created": time.time(), "ttl": 120, "requires_confirmation": True}
        offer = colnik.begin_confirmation(proposal, route="app")
        if offer.get("status") != "WAITING_CONFIRMATION":
            return reply("DENIED", "COLNÍK požiadavku zamietol.", "COLNIK denied the request.")
        approval_id = offer["approval_id"]
        accepted = False
        try:
            title = "Confirm local application launch" if en else "Potvrdiť otvorenie lokálnej aplikácie"
            message = (f'Open: {params["target"]}\nWorking directory: {params["cwd"]}\nNo arguments. One launch.'
                       if en else f'Otvoriť: {params["target"]}\nPracovný priečinok: {params["cwd"]}\nBez argumentov. Jedno spustenie.')
            accepted = window.create_confirmation_dialog(title, message) is True
        except Exception:
            pass
        decision = colnik.finish_confirmation(proposal, approval_id, accepted)
        if not accepted:
            return reply("CANCELLED", "Otvorenie aplikácie zrušené.", "Application launch cancelled.")
        if decision.get("status") != "APPROVED":
            return reply("DENIED", "Súhlas vypršal alebo sa zmenil cieľ. Zadaj požiadavku znova.",
                         "Approval expired or target changed. Submit the request again.")
        outcome = colnik.executor.execute(decision)
        if outcome.get("status") == "OK" and (outcome.get("result") or {}).get("success") is True:
            return reply("OK", f'Požiadavka na spustenie {params["target"]} bola vykonaná.',
                         f'Launch requested for {params["target"]}.')
        return reply("ERROR", "Aplikáciu sa nepodarilo spustiť. Nový pokus vyžaduje nový súhlas.",
                     "Application launch failed. A new attempt requires fresh approval.")
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return reply("ERROR", "Bezpečné otvorenie aplikácie nie je dostupné.", "Safe application launch is unavailable.")
