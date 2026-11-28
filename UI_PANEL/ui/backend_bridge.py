import ast
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import py_compile
import shutil
import subprocess
import sys
import time
import urllib.request

# Pridanie ciest pre COLNÍK moduly (TerminalAssistant, TimeCore)
from sirius_paths import COLNIK_ROOT
COLNIK_BASE = str(COLNIK_ROOT)
if COLNIK_BASE not in sys.path:
  sys.path.insert(0, COLNIK_BASE)

# ============================================
# BEZPEČNOSTNÝ COLNÍK TERMINAL ASSISTANT + TIMECORE
# ============================================
try:
  from timecore import TimeCore
  from terminal_assistant.terminal_assistant_rules import TERMINAL_ASSISTANT_RULES
except ImportError:
  # Fallback bezpečnostná vrstva v prípade absencie lokálnych modulov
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

  TERMINAL_ASSISTANT_RULES = {
      "forbidden": [
          "format",
          "rmdir /s",
          "del /f /s /q c:",
          "drop database",
          ":(){ :|:& };:",
          "diskpart",
      ],
      "allowed": [
          "top",
          "ps",
          "sys",
          "mem",
          "check",
          "lint",
          "verify",
          "grep",
          "search",
          "findstr",
          "info",
          "inspect",
          "cat",
          "read",
          "view",
          "head",
          "tail",
          "template",
          "python",
          "py",
          "git",
          "pip",
          "run",
          "exec",
          "ls",
          "dir",
          "cd",
          "pwd",
          "mkdir",
          "touch",
          "rm",
          "shutdown",
          "echo",
          "clear",
          "help",
      ],
      "risky": ["rm", "kill", "taskkill", "del"],
      "confirmation_required": ["rm", "kill", "taskkill"],
  }


class TerminalAssistant:

  def __init__(self):
    self.timecore = TimeCore()
    self.timecore.runtime_start()
    self.allowed = TERMINAL_ASSISTANT_RULES.get("allowed", [])
    self.risky = TERMINAL_ASSISTANT_RULES.get("risky", [])
    self.forbidden = TERMINAL_ASSISTANT_RULES.get("forbidden", [])
    self.confirmation_required = TERMINAL_ASSISTANT_RULES.get(
        "confirmation_required", []
    )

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

# === UI TRASH & MANIFEST CONFIG ===
UI_TRASH_DIR = r"C:\SIRIUS_ARCHIVE\COLNIK-6.x\triage\ui_trash"
TRASH_MANIFEST = r"C:\SIRIUS_ARCHIVE\COLNIK-6.x\triage\trash_manifest.json"
IPC_TRASH_ACTION = os.path.join(IPC_COLNIK_DIR, "trash_action.json")

os.makedirs(IPC_DIR, exist_ok=True)
os.makedirs(IPC_COLNIK_DIR, exist_ok=True)
os.makedirs(UI_TRASH_DIR, exist_ok=True)

httpd = None


# ============================================
# TRASH PANEL (SPRÁVA VIRTUÁLNEHO KOŠA)
# ============================================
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

  def handle_action(self, item_key: str, command: str) -> dict:
    """command: 'KEEP' (Ponechať/Vrátiť) alebo 'DELETE' (Trvalo zmazať)."""
    payload = {
        "item_key": item_key,
        "command": command.upper(),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    try:
      with open(IPC_TRASH_ACTION, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
      print(
          f"[TRASH_PANEL] Povel '{command}' pre položku '{item_key}' odoslaný cez"
          " IPC."
      )
      return {
          "request_id": "TRASH_ACTION",
          "success": True,
          "action": command,
          "item": item_key,
          "message": f"Povel '{command}' bol úspešne zaznamenaný.",
      }
    except Exception as e:
      print(f"[TRASH_PANEL] Chyba pri odoslaní povelu: {e}")
      return {
          "request_id": "TRASH_ACTION",
          "success": False,
          "action": command,
          "item": item_key,
          "message": f"Chyba: {e}",
      }


# ============================================
# TERMINAL PANEL – PLNODNOTNÝ VÝVOJÁRSKY POMOCNÍK SO ŠTÍTOM COLNÍK
# ============================================
class TerminalPanel:

  def __init__(self):
    self.current_dir = os.getcwd()
    self.assistant = TerminalAssistant()

  def _resolve_path(self, path_str: str) -> str:
    """Prevedie relatívnu cestu na absolútnu voči aktuálnemu adresáru."""
    if not path_str:
      return self.current_dir
    if not os.path.isabs(path_str):
      return os.path.realpath(os.path.join(self.current_dir, path_str))
    return os.path.realpath(path_str)

  def _run_shell(self, cmd_str: str) -> str:
    """Bezpečne vykoná shell príkaz a správne dekóduje výstup Windows konzoly."""
    try:
      res = subprocess.run(
          cmd_str,
          shell=True,
          cwd=self.current_dir,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          timeout=30,
      )

      # Inteligentné dekódovanie: najprv UTF-8, pri zlyhaní Windows CP1250 (slovenčina)
      def decode_bytes(data: bytes) -> str:
        if not data:
          return ""
        try:
          return data.decode("utf-8")
        except UnicodeDecodeError:
          try:
            return data.decode("cp1250")
          except UnicodeDecodeError:
            return data.decode("cp852", errors="replace")

      out = decode_bytes(res.stdout)
      err = decode_bytes(res.stderr)

      if err:
        out += ("\n" if out else "") + f"[STDERR]: {err}"
      return out.strip() if out else "[Príkaz prebehol bez textového výstupu]"
    except subprocess.TimeoutExpired:
      return "CHYBA: Časový limit (timeout 30s) bol prekročený."
    except Exception as e:
      return f"CHYBA PRI SPUSTENÍ: {e}"

  def handle(self, text, language):
    trimmed = text.strip()
    if not trimmed:
      return {
          "request_id": "TERMINAL_CMD",
          "success": True,
          "module": "terminal",
          "action": "empty",
          "message": "",
          "data": None,
      }

    # ⭐ 1. BEZPEČNOSTNÝ FILTER COLNÍK (TERMINAL ASSISTANT + TIMECORE)
    guard_check = self.assistant.check_command(trimmed)
    if guard_check["status"] == "FORBID":
      return {
          "request_id": "TERMINAL_CMD",
          "success": False,
          "module": "terminal",
          "action": "blocked",
          "message": (
              f"[COLNÍK GUARD ZÁSAH]: Príkaz '{trimmed}' je ZAKÁZANÝ!"
              f" (Kategória: {guard_check['category']}, Kontrola:"
              f" {guard_check['cycle_time']}s)"
          ),
          "data": guard_check,
      }

    parts = trimmed.split(" ", 1)
    command = parts[0].lower() if parts else ""
    arg = parts[1].strip() if len(parts) > 1 else ""
    output = ""

    # -----------------------------
    # 2. MONITORING PROCESOV A SYSTÉMU (POWERSHELL)
    # -----------------------------
    if command in ["ps", "top", "sys"]:
      ps_script = (
          "Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 "
          "ProcessName, Id, @{Name='CPU(s)'; Expression={[math]::round($_.CPU,"
          " 2)}}, @{Name='RAM(MB)';"
          " Expression={[math]::round($_.WorkingSet64 / 1MB, 1)}} | Format-Table"
          " -AutoSize | Out-String"
      )
      output = self._run_shell(f'powershell -NoProfile -Command "{ps_script}"')

    elif command == "mem":
      ps_script = (
          "Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object"
          " -First 10 ProcessName, Id, @{Name='RAM(MB)';"
          " Expression={[math]::round($_.WorkingSet64 / 1MB, 1)}},"
          " @{Name='CPU(s)'; Expression={[math]::round($_.CPU, 2)}} |"
          " Format-Table -AutoSize | Out-String"
      )
      output = self._run_shell(f'powershell -NoProfile -Command "{ps_script}"')

    # -----------------------------
    # 3. KÓDOVANIE & DIAGNOSTIKA
    # -----------------------------
    elif command in ["check", "lint", "verify"]:
      if not arg:
        output = "POUŽITIE: check <nazov_suboru.py>"
      else:
        target_file = self._resolve_path(arg)
        if not os.path.isfile(target_file):
          output = f"CHYBA: Súbor '{arg}' neexistuje."
        else:
          try:
            with open(
                target_file, "r", encoding="utf-8", errors="replace"
            ) as f:
              code = f.read()
            ast.parse(code, filename=arg)
            py_compile.compile(target_file, doraise=True)
            output = f"SYNTAX OK: Súbor '{arg}' nemá žiadne syntaktické chyby."
          except SyntaxError as se:
            output = (
                f"SYNTAX ERROR v '{arg}' (Riadok {se.lineno}, stĺpec"
                f" {se.offset}):\n{se.text or ''}\n--> {se.msg}"
            )
          except Exception as e:
            output = f"CHYBA KONTROLY: {e}"

    elif command in ["grep", "search", "findstr"]:
      if not arg:
        output = "POUŽITIE: grep <hladany_text> [maska_suborov]"
      else:
        search_parts = arg.split(" ", 1)
        term = search_parts[0]
        ext = search_parts[1] if len(search_parts) > 1 else ".py"

        matches = []
        for root, _, files in os.walk(self.current_dir):
          for file in files:
            if file.endswith(ext) or ext == "*":
              fpath = os.path.join(root, file)
              try:
                with open(
                    fpath, "r", encoding="utf-8", errors="replace"
                ) as sf:
                  for idx, line in enumerate(sf, 1):
                    if term.lower() in line.lower():
                      rel_path = os.path.relpath(fpath, self.current_dir)
                      matches.append(f"{rel_path}:{idx} -> {line.strip()}")
              except Exception:
                continue

        if matches:
          output = (
              f"NÁJDENÉ ZHODY PRE '{term}' ({len(matches)}):\n"
              + "\n".join(matches[:30])
          )
          if len(matches) > 30:
            output += (
                f"\n... a ďalších {len(matches) - 30} zhod (zobrazených prvých"
                " 30)."
            )
        else:
          output = f"Žiadna zhoda pre výraz '{term}'."

    elif command in ["info", "inspect"]:
      if not arg:
        output = "POUŽITIE: info <subor.py>"
      else:
        target_file = self._resolve_path(arg)
        if not os.path.isfile(target_file):
          output = f"CHYBA: Súbor '{arg}' neexistuje."
        else:
          try:
            stat = os.stat(target_file)
            with open(
                target_file, "r", encoding="utf-8", errors="replace"
            ) as f:
              code = f.read()

            tree = ast.parse(code)
            classes = [
                n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)
            ]
            functions = [
                n.name
                for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef)
            ]
            lines = code.count("\n") + 1

            output = (
                f"SÚBOR: {os.path.basename(target_file)}\nVeľkosť:"
                f" {stat.st_size} bajtov | Počet riadkov: {lines}\nPosledná"
                f" úprava: {time.ctime(stat.st_mtime)}\nTriedy"
                f" ({len(classes)}): {', '.join(classes) if classes else 'Žiadne'}\nFunkcie"
                f" ({len(functions)}): {', '.join(functions[:15]) if functions else 'Žiadne'}"
            )
            if len(functions) > 15:
              output += f" (+ {len(functions) - 15} ďalších)"
          except Exception as e:
            output = f"CHYBA PRI INŠPEKCII: {e}"

    elif command in ["cat", "read", "view"]:
      if not arg:
        output = "POUŽITIE: cat <cesta_k_suboru>"
      else:
        file_path = self._resolve_path(arg)
        if os.path.isfile(file_path):
          try:
            with open(
                file_path, "r", encoding="utf-8", errors="replace"
            ) as f:
              output = f.read()
          except Exception as e:
            output = f"CHYBA PRI ČÍTANÍ: {e}"
        else:
          output = f"CHYBA: Súbor '{arg}' neexistuje."

    elif command == "head":
      sub = arg.split(" ", 1)
      n_lines = 10
      f_name = arg
      if len(sub) == 2 and sub[0].isdigit():
        n_lines = int(sub[0])
        f_name = sub[1]

      f_path = self._resolve_path(f_name)
      if os.path.isfile(f_path):
        try:
          with open(f_path, "r", encoding="utf-8", errors="replace") as f:
            lines = [f.readline() for _ in range(n_lines)]
          output = "".join(lines).strip()
        except Exception as e:
          output = f"CHYBA: {e}"
      else:
        output = f"CHYBA: Súbor '{f_name}' neexistuje."

    elif command == "tail":
      sub = arg.split(" ", 1)
      n_lines = 10
      f_name = arg
      if len(sub) == 2 and sub[0].isdigit():
        n_lines = int(sub[0])
        f_name = sub[1]

      f_path = self._resolve_path(f_name)
      if os.path.isfile(f_path):
        try:
          with open(f_path, "r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()
          output = "".join(all_lines[-n_lines:]).strip()
        except Exception as e:
          output = f"CHYBA: {e}"
      else:
        output = f"CHYBA: Súbor '{f_name}' neexistuje."

    elif command == "template":
      sub_parts = arg.split(" ", 1)
      t_type = sub_parts[0].lower() if sub_parts else ""
      t_name = sub_parts[1].strip() if len(sub_parts) > 1 else "MyComponent"

      if t_type == "class":
        output = (
            f"class {t_name}:\n"
            f'    """Implementácia komponentu {t_name} pre systém SIRIUS."""\n\n'
            "    def __init__(self):\n"
            "        self.initialized = True\n\n"
            "    def execute(self, payload: dict) -> dict:\n"
            '        return {"status": "ok", "result": payload}\n'
        )
      elif t_type == "test":
        output = (
            f"def test_{t_name.lower()}():\n"
            f'    """Unit test pre {t_name}."""\n'
            f"    instance = {t_name}()\n"
            '    res = instance.execute({"test": 1})\n'
            '    assert res.get("status") == "ok"\n'
        )
      elif t_type == "rule":
        output = (
            f"class {t_name}Rule:\n"
            '    """Deduktívne pravidlo pre KG Reasoning Engine."""\n'
            "    def apply(self, kg, source: str, relation: str, target: str)"
            " -> bool:\n"
            '        if relation == "je":\n'
            "            return True\n"
            "        return False\n"
        )
      else:
        output = (
            "DOSTUPNÉ ŠABLÓNY: template class <N>, template test <N>, template"
            " rule <N>"
        )

    # -----------------------------
    # 4. RUNTIME, PYTHON, GIT & PIP
    # -----------------------------
    elif command in ["python", "py"]:
      output = self._run_shell(f"python {arg}")

    elif command == "git":
      output = self._run_shell(f"git {arg}")

    elif command == "pip":
      output = self._run_shell(f"pip {arg}")

    elif command in ["run", "exec"]:
      if not arg:
        output = "POUŽITIE: run <prikaz>"
      else:
        # Dodatočná kontrola vnoreného príkazu v exec/run
        inner_check = self.assistant.check_command(arg)
        if inner_check["status"] == "FORBID":
          return {
              "request_id": "TERMINAL_CMD",
              "success": False,
              "module": "terminal",
              "action": "blocked",
              "message": (
                  f"[COLNÍK GUARD ZÁSAH]: Vnorené volanie '{arg}' je ZAKÁZANÉ!"
              ),
              "data": inner_check,
          }
        output = self._run_shell(arg)

    # -----------------------------
    # 5. SÚBOROVÝ SYSTÉM
    # -----------------------------
    elif command in ["ls", "dir"]:
      try:
        target_path = self._resolve_path(arg)
        items = os.listdir(target_path)
        formatted = []
        for item in sorted(items):
          full = os.path.join(target_path, item)
          if os.path.isdir(full):
            formatted.append(f"[DIR]  {item}")
          else:
            sz = os.path.getsize(full)
            formatted.append(f"{sz:>7} B  {item}")
        output = "\n".join(formatted) if formatted else "[Priečinok je prázdny]"
      except Exception as e:
        output = f"CHYBA: {e}"

    elif command == "cd":
      try:
        new_path = self._resolve_path(arg)
        if os.path.isdir(new_path):
          self.current_dir = new_path
          output = f"DIR ZMENENÝ NA: {self.current_dir}"
        else:
          output = f"CHYBA: Priečinok '{arg}' neexistuje."
      except Exception as e:
        output = f"CHYBA: {e}"

    elif command == "pwd":
      output = self.current_dir

    elif command == "mkdir":
      if not arg:
        output = "POUŽITIE: mkdir <nazov_priecinka>"
      else:
        t_dir = self._resolve_path(arg)
        try:
          os.makedirs(t_dir, exist_ok=True)
          output = f"Priečinok vytvorený: {t_dir}"
        except Exception as e:
          output = f"CHYBA: {e}"

    elif command == "touch":
      if not arg:
        output = "POUŽITIE: touch <nazov_suboru>"
      else:
        t_file = self._resolve_path(arg)
        try:
          with open(t_file, "a", encoding="utf-8"):
            os.utime(t_file, None)
          output = f"Súbor pripravený: {t_file}"
        except Exception as e:
          output = f"CHYBA: {e}"

    elif command == "rm":
      if not arg:
        output = "POUŽITIE: rm <subor>"
      else:
        t_file = self._resolve_path(arg)
        if os.path.isfile(t_file):
          try:
            os.remove(t_file)
            output = f"Súbor odstránený: {arg}"
          except Exception as e:
            output = f"CHYBA: {e}"
        else:
          output = f"CHYBA: Súbor '{arg}' neexistuje."

    # -----------------------------
    # 6. KONTROLA SYSTÉMU & NÁPOVEDA
    # -----------------------------
    elif command == "shutdown":
      try:
        urllib.request.urlopen("http://localhost:8080/shutdown")
        output = "BACKEND SA VYPÍNA..."
      except Exception as e:
        output = f"CHYBA PRI SHUTDOWN: {e}"

    elif command == "echo":
      output = arg

    elif command == "clear":
      output = ""

    elif command == "help":
      output = (
          "===========================================================\n"
          "       SIRIUS TERMINAL – VÝVOJÁRSKY A SYSTÉMOVÝ POMOCNÍK   \n"
          "           (CHRÁNENÉ BEZPEČNOSTNÝM ŠTÍTOM COLNÍK-6.x)      \n"
          "===========================================================\n"
          "MONITORING (POWERSHELL):\n"
          "  top / ps                   - zoznam najvyťaženejších procesov (CPU +"
          " RAM)\n"
          "  mem                        - top procesy podľa spotreby RAM (MB)\n\n"
          "KÓDOVANIE & DIAGNOSTIKA:\n"
          "  check / lint <file.py>    - overí syntax Python súboru (AST"
          " compile)\n"
          "  grep <text> [ext]          - vyhľadá text/symbol v súboroch (napr."
          " grep Dedicsnost)\n"
          "  info <file.py>             - zistí veľkosť, riadky a zoznam tried"
          " a funkcií\n"
          "  cat / view <file>          - zobrazí celý obsah súboru\n"
          "  head [n] <file>            - zobrazí prvých n riadkov (predvolene"
          " 10)\n"
          "  tail [n] <file>            - zobrazí posledných n riadkov (pre"
          " logy)\n"
          "  template class/test/rule  - vygeneruje čistú kostru pre"
          " kódovanie\n\n"
          "VÝKONNÉ PRÍKAZY:\n"
          "  python / py <args>        - spustí Python skript alebo"
          " jednoriadkový kód\n"
          "  git <args>                - spustí git (status, diff, log, pull)\n"
          "  pip <args>                - správa balíčkov (list, show, install)\n"
          "  run / exec <cmd>          - spustí bezpečný príkaz v"
          " CMD/PowerShell\n\n"
          "PRÁCA SO SÚBORMI:\n"
          "  ls / dir [cesta]          - výpis súborov s veľkosťou\n"
          "  cd <cesta>                - prechod do priečinka\n"
          "  pwd                       - aktuálna pracovná cesta\n"
          "  mkdir <priecinok>         - vytvorí priečinok\n"
          "  touch <subor>             - vytvorí prázdny súbor\n"
          "  rm <subor>                - zmaže súbor\n"
          "  clear / shutdown          - vyčistenie okna / vypnutie backendu"
      )

    else:
      output = (
          f"NEZNÁMY PRÍKAZ: '{command}'. Napíš 'help' pre zoznam dostupných"
          " príkazov."
      )

    return {
        "request_id": "TERMINAL_CMD",
        "success": True,
        "module": "terminal",
        "action": command,
        "message": output,
        "data": None,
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
          "data": None,
      }

    try:
      items = os.listdir(target_path)
      folders = [
          f"[ZLOŽKA] {i}"
          for i in items
          if os.path.isdir(os.path.join(target_path, i))
      ]
      files = [
          f"[SÚBOR]  {i}"
          for i in items
          if os.path.isfile(os.path.join(target_path, i))
      ]

      output = (
          f"OBSAH SYSTÉMU: {target_path}\n" + ("=" * 50) + "\n"
      )
      if folders:
        output += "\n".join(folders) + "\n"
      if files:
        output += "\n".join(files) + "\n"
      if not folders and not files:
        output += "Priečinok je prázdny."

      return {
          "request_id": "NAV_CMD",
          "success": True,
          "module": "navigation",
          "action": "browse",
          "message": output,
          "data": None,
      }
    except Exception as e:
      return {
          "request_id": "NAV_CMD",
          "success": False,
          "module": "navigation",
          "action": "browse",
          "message": f"Chyba prístupu: {e}",
          "data": None,
      }


# ============================================
# DUPLICATES PANEL (S ČISTENÍM PROPOSALS)
# ============================================
class DuplicatesPanel:

  def handle(self, req: dict) -> dict:
    rid = req.get("request_id", "UNKNOWN_ID")
    decision = req.get("decision", "UNKNOWN_DECISION")

    print(f"[DUPLICATES_PANEL] Spracovávam duplicitu: {rid}")
    print(f"  Rozhodnutie OWNERA: {decision}")

    time.sleep(0.2)

    # 1. Zápis rozhodnutia pre Orchestrátor do responses.json
    response_entry = {
        "request_id": rid,
        "status": "RESOLVED",
        "decision": decision,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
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
      print(
          f"[DUPLICATES_PANEL] Rozhodnutie '{decision}' úspešne zapísané pre"
          " Orchestrátor."
      )
    except Exception as e:
      print(f"[DUPLICATES_PANEL] Chyba pri zápise do responses.json: {e}")

    # 2. Okamžité vyčistenie vybaveného návrhu z proposals.json
    try:
      target_file = (
          ALT_PROPOSALS_FILE
          if os.path.exists(ALT_PROPOSALS_FILE)
          else PROPOSALS_FILE
          if os.path.exists(PROPOSALS_FILE)
          else None
      )
      if target_file and os.path.exists(target_file):
        with open(target_file, "r", encoding="utf-8") as f:
          prop_data = json.load(f)

        proposals_list = []
        if isinstance(prop_data, dict) and "proposals" in prop_data:
          proposals_list = prop_data["proposals"]
        elif isinstance(prop_data, list):
          proposals_list = prop_data

        new_proposals = [
            p
            for p in proposals_list
            if p.get("request_id") != rid and p.get("proposal_id") != rid
        ]

        if isinstance(prop_data, dict) and "proposals" in prop_data:
          prop_data["proposals"] = new_proposals
        else:
          prop_data = new_proposals

        with open(target_file, "w", encoding="utf-8") as f:
          json.dump(prop_data, f, indent=2, ensure_ascii=False)
        print(
            f"[DUPLICATES_PANEL] Návrh {rid} bol úspešne odstránený z aktívnych"
            " proposals.json."
        )
    except Exception as e:
      print(f"[DUPLICATES_PANEL] Chyba pri čistení proposals.json: {e}")

    return {
        "request_id": rid,
        "success": True,
        "module": "duplicates",
        "action": "resolve",
        "target": decision,
    }


# Inicializácia panelov
terminal_handler = TerminalPanel()
navigation_handler = NavigationPanel()
duplicates_handler = DuplicatesPanel()
trash_handler = TrashPanel()


class BridgeHandler(BaseHTTPRequestHandler):

  def _set_headers(self):
    self.send_response(200)
    self.send_header("Content-type", "application/json; charset=utf-8")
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

    # Endpoint pre načítanie položiek v UI Koši
    if self.path == "/trash":
      self._set_headers()
      manifest = trash_handler.get_manifest()
      self.wfile.write(
          json.dumps(
              {"status": "OK", "trash": manifest},
              ensure_ascii=False,
              indent=2,
          ).encode("utf-8")
      )
      return

    if self.path == "/proposals":
      self._set_headers()
      proposals = []
      target_file = (
          ALT_PROPOSALS_FILE
          if os.path.exists(ALT_PROPOSALS_FILE)
          else PROPOSALS_FILE
          if os.path.exists(PROPOSALS_FILE)
          else None
      )

      if target_file:
        try:
          with open(target_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            proposals = (
                data.get("proposals", data) if isinstance(data, dict) else data
            )
        except Exception:
          pass

      self.wfile.write(
          json.dumps(
              {"status": "OK", "proposals": proposals},
              ensure_ascii=False,
              indent=2,
          ).encode("utf-8")
      )
      return

    self._set_headers()
    self.wfile.write(
        json.dumps({"status": "LIGHTWEIGHT IPC BRIDGE RUNNING"}).encode("utf-8")
    )

  def do_POST(self):
    content_length = int(self.headers.get("Content-Length", 0))
    try:
      data = json.loads(self.rfile.read(content_length).decode("utf-8"))
    except:
      data = {}

    text = data.get("text", "")
    language = data.get("language", "SK")
    module = data.get("module", "none")

    # ⭐ ZÁCHYT AKCIÍ PRE UI KÔŠ (Ponechať / Zmazať)
    if text == "trash_action" or module == "trash":
      item_key = data.get("item_key", "")
      command = data.get("command", "KEEP")
      trash_result = trash_handler.handle_action(item_key, command)
      self._set_headers()
      self.wfile.write(
          json.dumps(
              {"module_selected": "trash", "dispatcher_result": trash_result},
              indent=2,
              ensure_ascii=False,
          ).encode("utf-8")
      )
      return

    # ⭐ ZÁCHYT ROZHODNUTIA PRE DUPLIKÁTY
    if text == "resolve_proposal" and module in ["duplicates", "triage"]:
      prop_data = data.get("proposal_data", {})
      dup_result = duplicates_handler.handle(prop_data)
      self._set_headers()
      self.wfile.write(
          json.dumps(
              {"module_selected": module, "dispatcher_result": dup_result},
              indent=2,
              ensure_ascii=False,
          ).encode("utf-8")
      )
      return

    # ⭐ ZÁCHYT TERMINÁLU A NAVIGÁCIE
    if module == "terminal":
      self._set_headers()
      self.wfile.write(
          json.dumps(
              {
                  "module_selected": module,
                  "dispatcher_result": terminal_handler.handle(text, language),
              },
              indent=2,
              ensure_ascii=False,
          ).encode("utf-8")
      )
      return

    if module == "navigation":
      self._set_headers()
      self.wfile.write(
          json.dumps(
              {
                  "module_selected": module,
                  "dispatcher_result": navigation_handler.handle(
                      text, language
                  ),
              },
              indent=2,
              ensure_ascii=False,
          ).encode("utf-8")
      )
      return

    # ==================================
    # SMEROVANIE DO ORCHESTRÁTORA
    # ==================================
    print(
        "[BACKEND_BRIDGE] Smerujem dopyt do Orchestrátora cez IPC [Jazyk:"
        f" {language}]: {text}"
    )
    if os.path.exists(RES_FILE):
      try:
        os.remove(RES_FILE)
      except:
        pass

    try:
      with open(REQ_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {"input": text, "language": language},
            f,
            ensure_ascii=False,
            indent=2,
        )
    except Exception as e:
      print(f"[BACKEND_BRIDGE] Chyba pri zápise: {e}")

    response_data = None
    start_time = time.time()
    while time.time() - start_time < 5.0:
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
      response_data = {
          "status": "TIMEOUT",
          "message": "Orchestrator timeout.",
          "input": text,
      }

    self._set_headers()
    self.wfile.write(
        json.dumps(
            {
                "module_selected": module,
                "language": language,
                "input": text,
                "dispatcher_result": (
                    response_data
                    if "success" in response_data
                    else {
                        "request_id": "UI_IPC_RUNTIME",
                        "success": True,
                        "module": "core",
                        "message": str(response_data.get("message", "OK")),
                        "data": response_data,
                    }
                ),
            },
            indent=2,
            ensure_ascii=False,
        ).encode("utf-8")
    )


def run_server():
  global httpd
  httpd = HTTPServer(("", 8080), BridgeHandler)
  print(
      "[BACKEND_BRIDGE] Ľahký IPC Bridge beží na porte 8080 (so zapojeným"
      " TerminalAssistant + TimeCore)..."
  )
  httpd.serve_forever()


if __name__ == "__main__":
  run_server()