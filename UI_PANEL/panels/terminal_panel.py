import ast
import os
from pathlib import Path
import py_compile
import subprocess
import sys
import time
import urllib.request

# Pokus o import pravidiel a TimeCore
try:
  from terminal_assistant.terminal_assistant_rules import TERMINAL_ASSISTANT_RULES
  from timecore import TimeCore
except ImportError:
  TERMINAL_ASSISTANT_RULES = {
      "forbidden": [
          "format",
          "rmdir /s",
          "del /f /s /q c:",
          "drop database",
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
          "save_template",
          "write",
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

  class TimeCore:

    def __init__(self):
      self._c0 = time.time()

    def cycle_start(self):
      self._c0 = time.time()

    def cycle_end(self):
      pass

    def cycle_delta(self):
      return round(time.time() - self._c0, 4)


class TerminalAssistant:

  def __init__(self):
    self.timecore = TimeCore()
    self.forbidden = TERMINAL_ASSISTANT_RULES.get("forbidden", [])
    self.allowed = TERMINAL_ASSISTANT_RULES.get("allowed", [])

  def check_command(self, command: str):
    self.timecore.cycle_start()
    cmd_lower = command.lower()
    for bad in self.forbidden:
      if bad in cmd_lower:
        self.timecore.cycle_end()
        return {
            "status": "FORBID",
            "category": "FORBIDDEN",
            "cycle_time": self.timecore.cycle_delta(),
        }

    for ok in self.allowed:
      if cmd_lower.startswith(ok):
        self.timecore.cycle_end()
        return {
            "status": "ALLOW",
            "category": "ALLOWED",
            "cycle_time": self.timecore.cycle_delta(),
        }

    self.timecore.cycle_end()
    return {
        "status": "ALLOW",
        "category": "UNKNOWN",
        "cycle_time": self.timecore.cycle_delta(),
    }


class TerminalPanel:
  """UI PANEL – TERMINAL PANEL (Univerzálny vývojársky pomocník a systémový monitor)

  Podporuje priame volanie textu aj slovníkový request (req) s bilingválnym
  výstupom EN / SK.
  """

  def __init__(self):
    self.current_dir = os.getcwd()
    self.assistant = TerminalAssistant()

  def _resolve_path(self, path_str: str) -> str:
    if not path_str:
      return self.current_dir
    if not os.path.isabs(path_str):
      return os.path.realpath(os.path.join(self.current_dir, path_str))
    return os.path.realpath(path_str)

  def _run_shell(self, cmd_str: str, is_en: bool = False) -> str:
    try:
      res = subprocess.run(
          cmd_str,
          shell=True,
          cwd=self.current_dir,
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          timeout=30,
      )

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
      if not out:
        return (
            "[Command completed with no output]"
            if is_en
            else "[Príkaz prebehol bez textového výstupu]"
        )
      return out.strip()
    except subprocess.TimeoutExpired:
      return (
          "ERROR: Execution timeout (30s) exceeded."
          if is_en
          else "CHYBA: Časový limit (timeout 30s) bol prekročený."
      )
    except Exception as e:
      return (
          f"EXECUTION ERROR: {e}" if is_en else f"CHYBA PRI SPUSTENÍ: {e}"
      )

  def handle(self, req_or_text, language_or_none=None) -> dict:
    if isinstance(req_or_text, dict):
      rid = req_or_text.get("request_id", "TERMINAL_CMD")
      payload = req_or_text.get("payload", {})
      text = (
          payload.get("text", "")
          if isinstance(payload, dict)
          else str(payload)
      )
      raw_lang = (
          payload.get("language", "SK") if isinstance(payload, dict) else "SK"
      )
    else:
      rid = "TERMINAL_CMD"
      text = str(req_or_text or "")
      raw_lang = language_or_none or "SK"

    language = str(raw_lang).upper()
    is_en = language.startswith("EN")

    trimmed = text.strip()
    if not trimmed:
      return {
          "request_id": rid,
          "success": True,
          "module": "terminal",
          "action": "empty",
          "message": "",
          "output": "",
          "language": language,
          "data": None,
      }

    # 1. BEZPEČNOSTNÝ ŠTÍT COLNÍK GUARD
    guard_check = self.assistant.check_command(trimmed)
    if guard_check["status"] == "FORBID":
      if is_en:
        blocked_msg = (
            f"[COLNIK GUARD INTERVENTION]: Command '{trimmed}' is FORBIDDEN!"
            f" (Category: {guard_check['category']}, Scan time:"
            f" {guard_check['cycle_time']}s)"
        )
      else:
        blocked_msg = (
            f"[COLNÍK GUARD ZÁSAH]: Príkaz '{trimmed}' je ZAKÁZANÝ! (Kategória:"
            f" {guard_check['category']}, Čas: {guard_check['cycle_time']}s)"
        )

      return {
          "request_id": rid,
          "success": False,
          "module": "terminal",
          "action": "blocked",
          "message": blocked_msg,
          "output": blocked_msg,
          "language": language,
          "data": guard_check,
      }

    parts = trimmed.split(" ", 1)
    command = parts[0].lower() if parts else ""
    arg = parts[1].strip() if len(parts) > 1 else ""
    output = ""

    # =========================================================
    # 1. MONITORING PROCESOV (POWERSHELL)
    # =========================================================
    if command in ["ps", "top", "sys"]:
      ps_script = (
          "Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 "
          "ProcessName, Id, @{Name='CPU(s)'; Expression={[math]::round($_.CPU,"
          " 2)}}, @{Name='RAM(MB)';"
          " Expression={[math]::round($_.WorkingSet64 / 1MB, 1)}} | Format-Table"
          " -AutoSize | Out-String"
      )
      output = self._run_shell(
          f'powershell -NoProfile -Command "{ps_script}"', is_en
      )

    elif command == "mem":
      ps_script = (
          "Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object"
          " -First 10 ProcessName, Id, @{Name='RAM(MB)';"
          " Expression={[math]::round($_.WorkingSet64 / 1MB, 1)}},"
          " @{Name='CPU(s)'; Expression={[math]::round($_.CPU, 2)}} |"
          " Format-Table -AutoSize | Out-String"
      )
      output = self._run_shell(
          f'powershell -NoProfile -Command "{ps_script}"', is_en
      )

    # =========================================================
    # 2. PÍSANIE, KÓDOVANIE & DIAGNOSTIKA
    # =========================================================
    elif command == "write":
      write_parts = arg.split(" ", 1)
      if len(write_parts) < 2:
        output = (
            "USAGE: write <file.py> <code_to_write>"
            if is_en
            else "POUŽITIE: write <nazov_suboru.py> <kod na zapisanie>"
        )
      else:
        target_file = self._resolve_path(write_parts[0].strip())
        content = write_parts[1].replace("\\n", "\n")
        try:
          os.makedirs(os.path.dirname(target_file), exist_ok=True)
          with open(target_file, "w", encoding="utf-8") as f:
            f.write(content)
          output = (
              f"CODE SUCCESSFULLY WRITTEN to '{write_parts[0]}' ({len(content)}"
              " chars)."
              if is_en
              else (
                  f"KÓD ÚSPEŠNE ZAPÍSANÝ do '{write_parts[0]}' ({len(content)}"
                  " znakov)."
              )
          )
        except Exception as e:
          output = (
              f"FILE WRITE ERROR: {e}" if is_en else f"CHYBA PRI ZÁPISE: {e}"
          )

    elif command == "save_template":
      tpl_parts = arg.split(" ", 2)
      if len(tpl_parts) < 3:
        output = (
            "USAGE: save_template <class|test|rule> <ClassName> <file.py>"
            if is_en
            else (
                "POUŽITIE: save_template <class|test|rule> <NazovTriedy>"
                " <subor.py>"
            )
        )
      else:
        t_type = tpl_parts[0].lower()
        t_name = tpl_parts[1].strip()
        t_path = tpl_parts[2].strip()
        target_file = self._resolve_path(t_path)

        tpl_code = ""
        if t_type == "class":
          tpl_code = (
              f"class {t_name}:\n"
              f'    """Implementation of component {t_name} for SIRIUS system."""\n\n'
              "    def __init__(self):\n"
              "        self.initialized = True\n\n"
              "    def execute(self, payload: dict) -> dict:\n"
              '        return {"status": "ok", "result": payload}\n'
          )
        elif t_type == "test":
          tpl_code = (
              f"def test_{t_name.lower()}():\n"
              f'    """Unit test for validating functionality of {t_name}."""\n'
              f"    instance = {t_name}()\n"
              '    res = instance.execute({"test": 1})\n'
              '    assert res.get("status") == "ok"\n'
          )
        elif t_type == "rule":
          tpl_code = (
              f"class {t_name}Rule:\n"
              '    """Deductive rule for Knowledge Graph Engine."""\n'
              "    def apply(self, kg, source: str, relation: str, target: str)"
              " -> bool:\n"
              '        if relation in ["is", "je"]:\n'
              "            return True\n"
              "        return False\n"
          )

        if tpl_code:
          try:
            os.makedirs(os.path.dirname(target_file), exist_ok=True)
            with open(target_file, "w", encoding="utf-8") as f:
              f.write(tpl_code)
            output = (
                f"TEMPLATE '{t_type}' generated and SAVED to: '{t_path}'"
                if is_en
                else (
                    f"ŠABLÓNA '{t_type}' vygenerovaná a ULOŽENÁ do: '{t_path}'"
                )
            )
          except Exception as e:
            output = (
                f"TEMPLATE SAVE ERROR: {e}"
                if is_en
                else f"CHYBA PRI UKLADANÍ: {e}"
            )
        else:
          output = (
              "ERROR: Unknown template type. Use: class, test, rule."
              if is_en
              else "CHYBA: Neznámy typ šablóny. Použi: class, test, rule."
          )

    elif command in ["check", "lint", "verify"]:
      if not arg:
        output = (
            "USAGE: check <filename.py>"
            if is_en
            else "POUŽITIE: check <nazov_suboru.py>"
        )
      else:
        target_file = self._resolve_path(arg)
        if not os.path.isfile(target_file):
          output = (
              f"ERROR: File '{arg}' not found."
              if is_en
              else f"CHYBA: Súbor '{arg}' neexistuje."
          )
        else:
          try:
            with open(
                target_file, "r", encoding="utf-8", errors="replace"
            ) as f:
              code = f.read()
            ast.parse(code, filename=arg)
            py_compile.compile(target_file, doraise=True)
            output = (
                f"SYNTAX OK: File '{arg}' contains no syntax errors."
                if is_en
                else (
                    f"SYNTAX OK: Súbor '{arg}' neobsahuje žiadne syntaktické"
                    " chyby."
                )
            )
          except SyntaxError as se:
            err_title = (
                f"SYNTAX ERROR in '{arg}' (Line {se.lineno}, column {se.offset}):"
                if is_en
                else (
                    f"SYNTAX ERROR v '{arg}' (Riadok {se.lineno}, stĺpec"
                    f" {se.offset}):"
                )
            )
            output = f"{err_title}\n{se.text or ''}\n--> {se.msg}"
          except Exception as e:
            output = (
                f"CHECK ERROR: {e}" if is_en else f"CHYBA KONTROLY: {e}"
            )

    elif command in ["grep", "search", "findstr"]:
      if not arg:
        output = (
            "USAGE: grep <search_term> [file_mask]"
            if is_en
            else "POUŽITIE: grep <hladany_text> [maska_suborov]"
        )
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
          hdr = (
              f"MATCHES FOUND FOR '{term}' ({len(matches)}):\n"
              if is_en
              else f"NÁJDENÉ ZHODY PRE '{term}' ({len(matches)}):\n"
          )
          output = hdr + "\n".join(matches[:30])
          if len(matches) > 30:
            output += (
                f"\n... and {len(matches) - 30} more matches."
                if is_en
                else (
                    f"\n... a ďalších {len(matches) - 30} zhod (zobrazených"
                    " prvých 30)."
                )
            )
        else:
          output = (
              f"No matches found for '{term}'."
              if is_en
              else f"Žiadna zhoda pre výraz '{term}'."
          )

    elif command in ["info", "inspect"]:
      if not arg:
        output = (
            "USAGE: info <file.py>" if is_en else "POUŽITIE: info <subor.py>"
        )
      else:
        target_file = self._resolve_path(arg)
        if not os.path.isfile(target_file):
          output = (
              f"ERROR: File '{arg}' not found."
              if is_en
              else f"CHYBA: Súbor '{arg}' neexistuje."
          )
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

            lbl_none = "None" if is_en else "Žiadne"
            c_str = ", ".join(classes) if classes else lbl_none
            f_str = ", ".join(functions[:15]) if functions else lbl_none

            if is_en:
              output = (
                  f"FILE: {os.path.basename(target_file)}\n"
                  f"Size: {stat.st_size} bytes | Line count: {lines}\n"
                  f"Last modified: {time.ctime(stat.st_mtime)}\n"
                  f"Classes ({len(classes)}): {c_str}\n"
                  f"Functions ({len(functions)}): {f_str}"
              )
              if len(functions) > 15:
                output += f" (+ {len(functions) - 15} more)"
            else:
              output = (
                  f"SÚBOR: {os.path.basename(target_file)}\n"
                  f"Veľkosť: {stat.st_size} bajtov | Počet riadkov: {lines}\n"
                  f"Posledná úprava: {time.ctime(stat.st_mtime)}\n"
                  f"Triedy ({len(classes)}): {c_str}\n"
                  f"Funkcie ({len(functions)}): {f_str}"
              )
              if len(functions) > 15:
                output += f" (+ {len(functions) - 15} ďalších)"
          except Exception as e:
            output = (
                f"INSPECTION ERROR: {e}"
                if is_en
                else f"CHYBA PRI INŠPEKCII: {e}"
            )

    elif command in ["cat", "read", "view"]:
      if not arg:
        output = (
            "USAGE: cat <file_path>"
            if is_en
            else "POUŽITIE: cat <cesta_k_suboru>"
        )
      else:
        file_path = self._resolve_path(arg)
        if os.path.isfile(file_path):
          try:
            with open(
                file_path, "r", encoding="utf-8", errors="replace"
            ) as f:
              output = f.read()
          except Exception as e:
            output = (
                f"READ ERROR: {e}" if is_en else f"CHYBA PRI ČÍTANÍ: {e}"
            )
        else:
          output = (
              f"ERROR: File '{arg}' not found."
              if is_en
              else f"CHYBA: Súbor '{arg}' neexistuje."
          )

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
          output = f"ERROR: {e}" if is_en else f"CHYBA: {e}"
      else:
        output = (
            f"ERROR: File '{f_name}' not found."
            if is_en
            else f"CHYBA: Súbor '{f_name}' neexistuje."
        )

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
          output = f"ERROR: {e}" if is_en else f"CHYBA: {e}"
      else:
        output = (
            f"ERROR: File '{f_name}' not found."
            if is_en
            else f"CHYBA: Súbor '{f_name}' neexistuje."
        )

    elif command == "template":
      sub_parts = arg.split(" ", 1)
      t_type = sub_parts[0].lower() if sub_parts else ""
      t_name = sub_parts[1].strip() if len(sub_parts) > 1 else "MyComponent"
      if t_type == "class":
        output = (
            f"class {t_name}:\n"
            f'    """Implementation of {t_name} for SIRIUS system."""\n\n'
            "    def __init__(self):\n"
            "        self.initialized = True\n\n"
            "    def execute(self, payload: dict) -> dict:\n"
            '        return {"status": "ok", "result": payload}\n'
        )
      elif t_type == "test":
        output = (
            f"def test_{t_name.lower()}():\n"
            f'    """Unit test for validating {t_name}."""\n'
            f"    instance = {t_name}()\n"
            '    res = instance.execute({"test": 1})\n'
            '    assert res.get("status") == "ok"\n'
        )
      elif t_type == "rule":
        output = (
            f"class {t_name}Rule:\n"
            '    """Deductive rule for Knowledge Graph Engine."""\n'
            "    def apply(self, kg, source: str, relation: str, target: str)"
            " -> bool:\n"
            '        if relation in ["is", "je"]:\n'
            "            return True\n"
            "        return False\n"
        )
      else:
        output = (
            "AVAILABLE TEMPLATES: template class <N>, template test <N>,"
            " template rule <N>"
            if is_en
            else (
                "DOSTUPNÉ ŠABLÓNY: template class <N>, template test <N>,"
                " template rule <N>"
            )
        )

    # =========================================================
    # 3. RUNTIME, PYTHON, GIT & PIP
    # =========================================================
    elif command in ["python", "py"]:
      output = self._run_shell(f"python {arg}", is_en)

    elif command == "git":
      output = self._run_shell(f"git {arg}", is_en)

    elif command == "pip":
      output = self._run_shell(f"pip {arg}", is_en)

    elif command in ["run", "exec"]:
      if not arg:
        output = (
            "USAGE: run <command>" if is_en else "POUŽITIE: run <prikaz>"
        )
      else:
        output = self._run_shell(arg, is_en)

    # =========================================================
    # 4. SÚBOROVÝ SYSTÉM
    # =========================================================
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
        empty_lbl = (
            "[Directory is empty]" if is_en else "[Priečinok je prázdny]"
        )
        output = "\n".join(formatted) if formatted else empty_lbl
      except Exception as e:
        output = f"ERROR: {e}" if is_en else f"CHYBA: {e}"

    elif command == "cd":
      try:
        new_path = self._resolve_path(arg)
        if os.path.isdir(new_path):
          self.current_dir = new_path
          output = (
              f"DIRECTORY CHANGED TO: {self.current_dir}"
              if is_en
              else f"DIR ZMENENÝ NA: {self.current_dir}"
          )
        else:
          output = (
              f"ERROR: Directory '{arg}' does not exist."
              if is_en
              else f"CHYBA: Priečinok '{arg}' neexistuje."
          )
      except Exception as e:
        output = f"ERROR: {e}" if is_en else f"CHYBA: {e}"

    elif command == "pwd":
      output = self.current_dir

    elif command == "mkdir":
      if not arg:
        output = (
            "USAGE: mkdir <dir_name>"
            if is_en
            else "POUŽITIE: mkdir <nazov_priecinka>"
        )
      else:
        t_dir = self._resolve_path(arg)
        try:
          os.makedirs(t_dir, exist_ok=True)
          output = (
              f"Directory created: {t_dir}"
              if is_en
              else f"Priečinok vytvorený: {t_dir}"
          )
        except Exception as e:
          output = f"ERROR: {e}" if is_en else f"CHYBA: {e}"

    elif command == "touch":
      if not arg:
        output = (
            "USAGE: touch <filename>"
            if is_en
            else "POUŽITIE: touch <nazov_suboru>"
        )
      else:
        t_file = self._resolve_path(arg)
        try:
          with open(t_file, "a", encoding="utf-8"):
            os.utime(t_file, None)
          output = (
              f"File ready: {t_file}"
              if is_en
              else f"Súbor pripravený: {t_file}"
          )
        except Exception as e:
          output = f"ERROR: {e}" if is_en else f"CHYBA: {e}"

    elif command == "rm":
      if not arg:
        output = "USAGE: rm <file>" if is_en else "POUŽITIE: rm <subor>"
      else:
        t_file = self._resolve_path(arg)
        if os.path.isfile(t_file):
          try:
            os.remove(t_file)
            output = (
                f"File removed: {arg}"
                if is_en
                else f"Súbor odstránený: {arg}"
            )
          except Exception as e:
            output = f"ERROR: {e}" if is_en else f"CHYBA: {e}"
        else:
          output = (
              f"ERROR: File '{arg}' does not exist."
              if is_en
              else f"CHYBA: Súbor '{arg}' neexistuje."
          )

    # =========================================================
    # 5. KONTROLA SYSTÉMU & NÁPOVEDA
    # =========================================================
    elif command == "echo":
      output = arg

    elif command == "clear":
      output = ""

    elif command == "shutdown":
      try:
        urllib.request.urlopen("http://127.0.0.1:18787/shutdown")
        output = (
            "BACKEND IS SHUTTING DOWN..."
            if is_en
            else "BACKEND SA VYPÍNA..."
        )
      except Exception as e:
        output = (
            f"SHUTDOWN ERROR: {e}"
            if is_en
            else f"CHYBA PRI SHUTDOWN: {e}"
        )

    elif command == "help":
      if is_en:
        output = (
            "===========================================================\n"
            "       SIRIUS TERMINAL – DEV & SYSTEM ASSISTANT            \n"
            "           (PROTECTED BY COLNIK-6.x SHIELD)                \n"
            "===========================================================\n"
            "DEV & CODING:\n"
            "  write <file.py> <code>     - write code directly to disk\n"
            "  save_template <t> <n> <s>  - generate & save template"
            " (class/test/rule)\n"
            "  template class/test/rule   - preview code scaffold\n"
            "  check / lint <file.py>     - verify Python syntax (AST compile)\n"
            "  info <file.py>             - classes, functions, and file"
            " size\n"
            "  grep <text> [ext]          - search symbol/text in files\n"
            "  cat / view <file>          - display entire file content\n"
            "  head [n] <file>            - display first n lines\n"
            "  tail [n] <file>            - display last n lines (logs)\n\n"
            "PROCESS MONITORING (POWERSHELL):\n"
            "  top / ps                   - active processes (CPU + RAM)\n"
            "  mem                        - processes sorted by RAM usage"
            " (MB)\n\n"
            "EXECUTION COMMANDS:\n"
            "  python / py <args>         - run Python script\n"
            "  git / pip <args>           - manage repository and packages\n"
            "  run / exec <cmd>           - execute system shell command\n\n"
            "FILE OPERATIONS:\n"
            "  ls / dir [path], cd, pwd, mkdir, touch, rm, clear, shutdown"
        )
      else:
        output = (
            "===========================================================\n"
            "       SIRIUS TERMINAL – VÝVOJÁRSKY A SYSTÉMOVÝ POMOCNÍK   \n"
            "           (CHRÁNENÉ BEZPEČNOSTNÝM ŠTÍTOM COLNÍK-6.x)      \n"
            "===========================================================\n"
            "VÝVOJ & PÍSANIE KÓDU:\n"
            "  write <subor.py> <kod>     - zapíše kód do súboru na disk\n"
            "  save_template <t> <n> <s>  - vygeneruje a uloží šablónu"
            " (class/test/rule)\n"
            "  template class/test/rule   - len zobrazí kostru pre kódovanie\n"
            "  check / lint <file.py>     - overí syntax Python súboru\n"
            "  info <file.py>             - zistí triedy, funkcie a veľkosť\n"
            "  grep <text> [ext]          - vyhľadá text/symbol v súboroch\n"
            "  cat / view <file>          - zobrazí obsah súboru\n"
            "  head [n] <file>            - prvých n riadkov\n"
            "  tail [n] <file>            - posledných n riadkov (logy)\n\n"
            "MONITORING (POWERSHELL):\n"
            "  top / ps                   - zoznam procesov (CPU + RAM)\n"
            "  mem                        - procesy podľa spotreby RAM (MB)\n\n"
            "VÝKONNÉ PRÍKAZY:\n"
            "  python / py <args>         - spustí Python skript\n"
            "  git / pip <args>           - správa repozitára a balíčkov\n"
            "  run / exec <cmd>           - spustí systémový príkaz\n\n"
            "PRÁCA SO SÚBORMI:\n"
            "  ls / dir [cesta], cd, pwd, mkdir, touch, rm, clear, shutdown"
        )
    else:
      output = (
          f"UNKNOWN COMMAND: '{command}'. Type 'help' for available commands."
          if is_en
          else (
              f"NEZNÁMY PRÍKAZ: '{command}'. Napíš 'help' pre zoznam"
              " dostupných príkazov."
          )
      )

    return {
        "request_id": rid,
        "success": True,
        "module": "terminal",
        "action": command,
        "message": output,
        "output": output,
        "language": language,
        "data": None,
    }