"""Exact, local application catalogue; never interpret a target as a command."""
import ctypes
import hashlib
import os
from pathlib import Path
import re
import unicodedata

# Only built-in Windows applications, no argument strings, URLs or custom paths.
CATALOG = {
    "notepad": ("System32", "notepad.exe"),
    "calculator": ("System32", "calc.exe"),
    "explorer": ("explorer.exe",),
    "task_manager": ("System32", "Taskmgr.exe"),
    "control_panel": ("System32", "control.exe"),
}
ALIASES = {
    "notepad": ("notepad", "notepad.exe", "poznamkovy blok", "poznamkovy blokik"),
    "calculator": ("calculator", "calc", "calc.exe", "kalkulacka", "kalkulacku"),
    "explorer": ("explorer", "explorer.exe", "file explorer", "prieskumnik", "prieskumnika"),
    "task_manager": ("task manager", "taskmgr", "taskmgr.exe", "spravca uloh", "spravcu uloh"),
    "control_panel": ("control panel", "control.exe", "nastavenia", "ovladaci panel"),
}
_ALIAS_TO_ID = {alias: app_id for app_id, aliases in ALIASES.items() for alias in aliases}
_OPEN = r"otvor|otvorit|spusti|spustit|zapni|zapnut|open|launch|start|run|execute"

def _fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold())
                   if not unicodedata.combining(c))

def parse_application_request(text, *, terminal=False):
    """None = not an application command; empty string = unsupported target."""
    if not isinstance(text, str):
        return None
    body = _fold(text.strip())
    m = re.fullmatch(rf"({_OPEN})(?:[ \t]+(.*))?", body)
    if not m:
        return None
    if terminal and m[1] in {"run", "execute"}:
        return None  # The existing explicit terminal workflow is separate.
    target = (m[2] or "").strip()
    if not target or len(target) > 80:
        return ""
    # No punctuation stripping, no fuzzy matching or command fragments.
    if len(target) >= 2 and target[0] == target[-1] == '"':
        target = target[1:-1]
    return _ALIAS_TO_ID.get(" ".join(target.split()), "")

def windows_root():
    """Ask the OS for its Windows directory, not the current user's PATH."""
    if os.name != "nt":
        raise OSError("Windows application catalogue unavailable")
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetWindowsDirectoryW(buffer, len(buffer))
    if not 0 < length < len(buffer):
        raise OSError("Windows directory unavailable")
    root = Path(buffer.value)
    if not root.is_absolute():
        raise OSError("Windows directory is not absolute")
    return root.resolve(strict=True)

def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def resolve_app(app_id):
    """Resolve and bind the actual file, working directory and empty argument list."""
    if not isinstance(app_id, str) or app_id not in CATALOG:
        raise ValueError("Unknown application")
    root = windows_root()
    expected = root.joinpath(*CATALOG[app_id])
    target = expected.resolve(strict=True)
    if (target != expected or not target.is_file() or not target.is_relative_to(root)):
        raise ValueError("Application path is not a catalogue file")
    return {"app_id": app_id, "target": str(target), "cwd": str(target.parent),
            "sha256": _sha256(target), "args": [], "risk": "local_application_launch"}

def validate_launch_params(params):
    """Re-resolve the exact catalogue record. Extra or altered fields fail closed."""
    if not isinstance(params, dict):
        return False
    try:
        return params == resolve_app(params.get("app_id"))
    except (OSError, ValueError, TypeError, AttributeError):
        return False
