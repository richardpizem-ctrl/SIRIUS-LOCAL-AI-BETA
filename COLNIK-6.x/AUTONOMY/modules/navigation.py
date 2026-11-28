# AUTONOMY/modules/navigation.py
# Navigácia SIRIUS 6.x – BEZPEČNÁ A ROZŠÍRENÁ VERZIA

WINDOWS_MAP = {
    # Terminál & Konzola
    "príkazový riadok": "cmd.exe",
    "prikazovy riadok": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "cmd.exe",
    "termínál": "cmd.exe",
    "cmd": "cmd.exe",

    # Textové editory & Kancelária
    "poznámkový blok": "notepad.exe",
    "poznamkovy blok": "notepad.exe",
    "notepad": "notepad.exe",
    "bloknot": "notepad.exe",
    "wordpad": "wordpad.exe",
    "kalkulačka": "calc.exe",
    "kalkulacka": "calc.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "maľovanie": "mspaint.exe",
    "malovanie": "mspaint.exe",
    "paint": "mspaint.exe",

    # Správa systému & Diagnostika
    "prieskumník": "explorer.exe",
    "prieskumnik": "explorer.exe",
    "explorer": "explorer.exe",
    "nastavenia": "ms-settings:",
    "settings": "ms-settings:",
    "ovládací panel": "control.exe",
    "ovladaci panel": "control.exe",
    "control panel": "control.exe",
    "centrum pripomienok": "ms-actioncenter:",
    "action center": "ms-actioncenter:",
    "správca zariadení": "devmgmt.msc",
    "spravca zariadeni": "devmgmt.msc",
    "device manager": "devmgmt.msc",
    "sieťové pripojenia": "ncpa.cpl",
    "sietove pripojenia": "ncpa.cpl",
    "network connections": "ncpa.cpl",
    "správa diskov": "diskmgmt.msc",
    "sprava diskov": "diskmgmt.msc",
    "disk management": "diskmgmt.msc",
    "správca úloh": "taskmgr.exe",
    "spravca ulah": "taskmgr.exe",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
    "resmon": "resmon.exe",
    "služby": "services.msc",
    "sluzby": "services.msc",
    "services": "services.msc",

    # Webové prehliadače
    "google chrome": "chrome.exe",
    "chrome": "chrome.exe",
    "msedge": "msedge.exe",
    "edge": "msedge.exe",
    "firefox": "firefox.exe",
    "prehliadač": "msedge.exe",
    "prehliadac": "msedge.exe",
    "browser": "msedge.exe"
}


class Navigation:

    def __init__(self):
        pass

    def propose_navigation(self, analysis=None):
        """
        Autonómia volá propose_navigation(analysis)
        -> Ak analysis chýba alebo je None, inicializuje sa prázdny slovník {},
           čo zabráni TypeError chybe pri volaní bez argumentu.
        """
        if analysis is None or not isinstance(analysis, dict):
            analysis = {}

        raw = analysis.get("raw_input", "").lower()

        # Musí obsahovať sloveso na spustenie/otvorenie
        verbs = ["otvor", "open", "spusti", "launch", "run", "zapni", "ukaz", "zobraz"]
        if not any(x in raw for x in verbs):
            return []

        # Nájsť cieľ (Zotriedenie kľúčov podľa dĺžky zabráni chybám pri čiastočných zhodách)
        target = None
        sorted_keys = sorted(WINDOWS_MAP.keys(), key=len, reverse=True)
        for key in sorted_keys:
            if key in raw:
                target = WINDOWS_MAP[key]
                break

        if not target:
            return []

        # Vytvoriť návrh
        return [{
            "proposal_id": f"nav-{target}",
            "module": "navigation",
            "type": "NAVIGATION_TASK",
            "action": "NAVIGATE",
            "target": target,
            "payload": {
                "task": f"OPEN_{target}",
                "subaction": "OPEN"
            },
            "priority": "LOW"
        }]