import os
import time
import threading
import subprocess

WATCH_PATHS = [
    "runtime5/reasoning_engine_5.py",
    "runtime5/workflow_engine_5.py",
    "runtime5/kg_core_5.py",
    "runtime5/kg_commands_5.py",
    "runtime5/parser_5.py"
]

class AutoReload5:
    def __init__(self):
        self.last_mtimes = {}
        for path in WATCH_PATHS:
            if os.path.exists(path):
                self.last_mtimes[path] = os.path.getmtime(path)

    def watch(self):
        while True:
            for path in WATCH_PATHS:
                if not os.path.exists(path):
                    continue

                current_mtime = os.path.getmtime(path)
                if current_mtime != self.last_mtimes.get(path):
                    print(f"[AUTO-RELOAD] Change detected in {path} → restarting Runtime5 CLI...")
                    self.restart_runtime()
                    self.last_mtimes[path] = current_mtime

            time.sleep(1)

    def restart_runtime(self):
        # kill current CLI and restart
        subprocess.Popen(["python", "runtime5_cli.py"])
        os._exit(0)
