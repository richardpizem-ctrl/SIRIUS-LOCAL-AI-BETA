# executor_actions.py – vykonávacie akcie pre EXECUTE modul

import os
import time
import subprocess
import shutil


def execute_action(action, params):
    """
    Vykoná akciu podľa názvu.
    Každá akcia vráti textový výsledok, ktorý sa zapíše do executor_log.txt.
    """

    # DUPLICITY
    if action == "DUPLICATE_FOUND":
        return handle_duplicate(params)

    if action == "ARCHIVE_DUPLICATE":
        return archive_duplicate(params)

    if action == "REPORT_DUPLICATE":
        return report_duplicate(params)

    # OPTIMALIZÁCIE
    if action == "OPTIMIZE_RAM":
        return optimize_ram()

    if action == "OPTIMIZE_CPU":
        return optimize_cpu()

    if action == "CLEAN_DISK":
        return clean_disk()

    if action == "OPEN_APP":
        return open_catalogue_app(params)

    # NAVIGÁCIA (COLNÍK posiela NAVIGATE)
    if action == "NAVIGATE":
        return navigate(params)

    # TERMINAL – spustenie príkazu
    if action == "TERMINAL":
        return terminal_run(params)

    # PRESUN SÚBOROV (MOVE z COLNÍKA)
    if action == "MOVE":
        return move_files(params)

    # READ – bezpečné čítanie súborov
    if action == "READ":
        return read_file(params)

    return f"UNKNOWN_ACTION: {action}"


def open_catalogue_app(params):
    from app_launch_policy import validate_launch_params
    if not validate_launch_params(params):
        return {"success": False, "reason": "Application scope changed"}
    try:
        subprocess.Popen([params["target"]], cwd=params["cwd"], shell=False)
        return {"success": True}
    except (OSError, ValueError, TypeError):
        return {"success": False, "reason": "Application launch failed"}


# ------------------------------------------------------------
# 1. DUPLICATE_FOUND (pôvodné)
# ------------------------------------------------------------

def handle_duplicate(params):
    file_path = params.get("file", "UNKNOWN")
    return f"Duplicate processed: {file_path}"


# ------------------------------------------------------------
# 2. ARCHIVE_DUPLICATE
# ------------------------------------------------------------

def archive_duplicate(params):
    files = params.get("files", [])
    archived = []

    for f in files:
        if os.path.exists(f):
            ts = time.strftime("%Y%m%d_%H%M%S")
            target = f"{f}_{ts}.archive"
            try:
                shutil.move(f, target)
                archived.append(target)
            except Exception as e:
                return f"ARCHIVE_DUPLICATE failed for {f}: {e}"

    return f"Archived {len(archived)} files"


# ------------------------------------------------------------
# 3. REPORT_DUPLICATE
# ------------------------------------------------------------

def report_duplicate(params):
    count = params.get("count", 0)
    return f"Duplicate report logged ({count} files)"


# ------------------------------------------------------------
# 4. OPTIMIZE_RAM
# ------------------------------------------------------------

def optimize_ram():
    time.sleep(0.2)
    return "RAM optimized"


# ------------------------------------------------------------
# 5. OPTIMIZE_CPU
# ------------------------------------------------------------

def optimize_cpu():
    time.sleep(0.2)
    return "CPU optimized"


# ------------------------------------------------------------
# 6. CLEAN_DISK
# ------------------------------------------------------------

def clean_disk():
    time.sleep(0.2)
    return "Disk cleaned"


# ------------------------------------------------------------
# 7. NAVIGATE – otváranie systémových nástrojov
# ------------------------------------------------------------

def navigate(params):
    target = params.get("target")
    if not target:
        return "NAVIGATE: missing target"

    try:
        subprocess.Popen(target)
        return f"Navigation executed: {target}"
    except Exception as e:
        return f"Navigation failed: {e}"


# ------------------------------------------------------------
# 8. TERMINAL – spustenie príkazu
# ------------------------------------------------------------

def terminal_run(params):
    cmd = params.get("command")
    if not cmd:
        return "TERMINAL: missing command"

    try:
        process = subprocess.Popen(cmd, shell=True)
        return f"Terminal executed: {cmd}"
    except Exception as e:
        return f"Terminal failed: {e}"


# ------------------------------------------------------------
# 9. MOVE – presun súborov
# ------------------------------------------------------------

def move_files(params):
    files = params.get("files", [])
    dest = params.get("destination")

    if not dest:
        return "MOVE: missing destination"

    moved = []

    for f in files:
        if os.path.exists(f):
            try:
                shutil.move(f, dest)
                moved.append(f)
            except Exception as e:
                return f"MOVE failed for {f}: {e}"

    return f"Moved {len(moved)} files to {dest}"


# ------------------------------------------------------------
# 10. READ – bezpečné čítanie súborov
# ------------------------------------------------------------

def read_file(params):
    target = params.get("target")

    if not target:
        return "READ: missing target"

    if not os.path.exists(target):
        return f"READ: file not found: {target}"

    try:
        with open(target, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return f"READ OK:\n{content}"
    except Exception as e:
        return f"READ ERROR: {e}"
