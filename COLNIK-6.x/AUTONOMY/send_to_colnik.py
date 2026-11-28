# IPC – SEND TO COLNIK
# Autonómia posiela návrhy do COLNÍKA cez JSON súbor

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from sirius_paths import IPC_PROPOSALS
from threading import RLock

IPC_QUEUE_LOCK = RLock()


class IPCSender:

  def __init__(self, out_path=None):
    self.out_path = os.path.abspath(IPC_PROPOSALS if out_path is None else out_path)

  def send(self, proposals):
    """proposals = list of JSON-ready dicts"""
    with IPC_QUEUE_LOCK:
      return self._send(proposals)

  def _send(self, proposals):
    try:
      # Validácia vstupu
      if not isinstance(proposals, list):
        print("IPC SEND ERROR: proposals must be a list")
        return False

      # Vytvorenie priečinka ak neexistuje
      os.makedirs(os.path.dirname(self.out_path), exist_ok=True)

      # Zápis JSON – kompatibilné s COLNÍK 6.x
      if not proposals:
        return True

      path = Path(self.out_path)
      try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
      except FileNotFoundError:
        data = {}
      if isinstance(data, list):
        data = {'proposals': data}
      if not isinstance(data, dict) or not isinstance(data.get('proposals', []), list):
        raise ValueError('Invalid proposal queue')

      pending = data.setdefault('proposals', [])
      def ids(item):
        return {item[key] for key in ('request_id', 'proposal_id') if isinstance(item.get(key), str) and item[key].strip()}

      if any(not isinstance(item, dict) for item in pending + proposals):
        raise ValueError('Invalid proposal entry')
      known = set().union(*(ids(item) for item in pending))
      original_count = len(pending)
      for item in proposals:
        keys = ids(item)
        if not keys:
          raise ValueError('Proposal ID is missing')
        if keys.isdisjoint(known):
          pending.append(item)
          known.update(keys)
      if len(pending) == original_count:
        return True

      temp = None
      try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
          temp = Path(f.name)
          json.dump(data, f, ensure_ascii=False, indent=2)
        temp.replace(path)
      finally:
        if temp is not None:
          temp.unlink(missing_ok=True)

      print("[IPC] proposals.json uložený ->", self.out_path)
      return True

    except Exception as e:
      print("IPC SEND ERROR:", e)
      return False