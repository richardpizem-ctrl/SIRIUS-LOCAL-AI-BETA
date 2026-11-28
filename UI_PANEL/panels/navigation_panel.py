import os
import subprocess
import time


class NavigationPanel:
  """UI PANEL – NAVIGATION PANEL.

  Spracováva reálne prehliadanie súborového systému a otváranie
  priečinkov/súborov vo Windows s bilingválnym výstupom EN / SK.
  """

  def __init__(self):
    self.default_root = "C:\\SIRIUS_ARCHIVE"

  def _resolve_path(self, path_str: str) -> str:
    """Ošetrí a validuje cestu."""
    if not path_str or path_str.strip().lower() in [
        "naviguj",
        "mapuj",
        "start",
        "root",
    ]:
      return (
          self.default_root
          if os.path.exists(self.default_root)
          else os.path.abspath(os.sep)
      )

    clean_path = path_str.strip().strip('"').strip("'")
    if not os.path.isabs(clean_path):
      clean_path = os.path.realpath(os.path.join(self.default_root, clean_path))
    return os.path.realpath(clean_path)

  def handle(self, text: str, language: str = "SK") -> dict:
    """Univerzálny handler pre UI most (backend_bridge)."""
    lang = str(language or "SK").upper()
    is_en = lang.startswith("EN")

    raw_input = text.strip()
    parts = raw_input.split(" ", 1)
    cmd = parts[0].lower() if parts else ""
    target_arg = parts[1].strip() if len(parts) > 1 else ""

    # 1. OTVORENIE PRIEČINKA VO WINDOWS EXPLORERI
    if cmd in ["open", "explore", "show"]:
      target_path = self._resolve_path(target_arg)
      if os.path.exists(target_path):
        try:
          if os.path.isfile(target_path):
            subprocess.Popen(f'explorer /select,"{target_path}"')
            msg = (
                f"File highlighted in Explorer: {target_path}"
                if is_en
                else f"Súbor označený v Prieskumníkovi: {target_path}"
            )
          else:
            os.startfile(target_path)
            msg = (
                f"Folder opened in Explorer: {target_path}"
                if is_en
                else f"Priečinok otvorený v Prieskumníkovi: {target_path}"
            )
          return {
              "request_id": "NAV_CMD",
              "success": True,
              "module": "navigation",
              "action": "open",
              "language": lang,
              "message": msg,
              "output": msg,
              "data": {"path": target_path},
          }
        except Exception as e:
          err_msg = (
              f"Error opening in Explorer: {e}"
              if is_en
              else f"Chyba pri otváraní v systéme: {e}"
          )
          return {
              "request_id": "NAV_CMD",
              "success": False,
              "module": "navigation",
              "action": "open",
              "language": lang,
              "message": err_msg,
              "output": err_msg,
              "data": None,
          }
      else:
        err_msg = (
            f"Path does not exist: {target_path}"
            if is_en
            else f"Cesta neexistuje: {target_path}"
        )
        return {
            "request_id": "NAV_CMD",
            "success": False,
            "module": "navigation",
            "action": "open",
            "language": lang,
            "message": err_msg,
            "output": err_msg,
            "data": None,
        }

    # 2. PREHLIADANIE OBSAHU (LISTING PRE UI)
    target_path = self._resolve_path(raw_input)

    if not os.path.exists(target_path):
      err_msg = (
          f"Error: Specified path does not exist ({target_path})"
          if is_en
          else f"Chyba: Zadaná cesta neexistuje ({target_path})"
      )
      return {
          "request_id": "NAV_CMD",
          "success": False,
          "module": "navigation",
          "action": "browse",
          "language": lang,
          "message": err_msg,
          "output": err_msg,
          "data": None,
      }

    try:
      items = os.listdir(target_path)
      folders = []
      files = []

      dir_tag = "[DIR]   " if is_en else "[ZLOŽKA]"
      file_tag = "[FILE]  " if is_en else "[SÚBOR] "

      for item in sorted(items):
        full_item_path = os.path.join(target_path, item)
        if os.path.isdir(full_item_path):
          folders.append(f"{dir_tag} {item}")
        elif os.path.isfile(full_item_path):
          try:
            sz = os.path.getsize(full_item_path)
            files.append(f"{file_tag} {item:<30} ({sz:>8} B)")
          except Exception:
            files.append(f"{file_tag} {item}")

      header = (
          f"SYSTEM CONTENTS: {target_path}\n"
          if is_en
          else f"OBSAH SYSTÉMU: {target_path}\n"
      )
      output = header + ("=" * 55) + "\n"
      if folders:
        output += "\n".join(folders) + "\n"
      if files:
        output += "\n".join(files) + "\n"
      if not folders and not files:
        output += (
            "Directory is empty." if is_en else "Priečinok je prázdny."
        )

      return {
          "request_id": "NAV_CMD",
          "success": True,
          "module": "navigation",
          "action": "browse",
          "language": lang,
          "message": output,
          "output": output,
          "data": {
              "path": target_path,
              "folders_count": len(folders),
              "files_count": len(files),
          },
      }
    except Exception as e:
      err_msg = (
          f"Access error: {e}" if is_en else f"Chyba prístupu: {e}"
      )
      return {
          "request_id": "NAV_CMD",
          "success": False,
          "module": "navigation",
          "action": "browse",
          "language": lang,
          "message": err_msg,
          "output": err_msg,
          "data": None,
      }