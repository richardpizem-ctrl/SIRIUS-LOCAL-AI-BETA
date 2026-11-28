# runtime5/envoy_quarantine_5.py
# SIRIUS LOCAL AI – ENVOY Quarantine 5.4 (PERSISTENT DISK VERSION)

import os
import json
import hashlib
from runtime5.logging_5 import log5


class EnvoyQuarantine5:
    """
    ENVOY Quarantine 5.4 – PERSISTENT DISK VERSION
    Stores:
      - RAW HTTP responses (FETCH) -> saved as JSON files on disk
      - FLAGGED EXECUTE results -> saved as JSON files on disk
    """

    def __init__(self, quarantine_dir: str = "COLNIK-6.x/envoy/quarantine"):
        self.raw_store = []    # list of {"url", "bytes", "data"}
        self.flag_store = []    # list of {"url", "reason", "payload"}
        
        # Cesta k fyzickému priečinku na disku
        self.quarantine_dir = quarantine_dir
        
        try:
            os.makedirs(self.quarantine_dir, exist_ok=True)
            log5(f"[EnvoyQuarantine5] Initialized quarantine store. Directory: {self.quarantine_dir}")
        except Exception as e:
            log5(f"[EnvoyQuarantine5] WARNING: Could not create quarantine directory: {e}")

    # --------------------------------------------------------
    # QUARANTINE ROTATION / CLEANUP HELPER (MAX 100 FILES)
    # --------------------------------------------------------
    def _rotate_quarantine(self, max_files: int = 100):
        try:
            if not os.path.exists(self.quarantine_dir):
                return
            files = [
                os.path.join(self.quarantine_dir, f)
                for f in os.listdir(self.quarantine_dir)
                if f.endswith(".json")
            ]
            if len(files) > max_files:
                # Zoradíme súbory od najstaršieho po najnovší podľa času úpravy
                files.sort(key=os.path.getmtime)
                excess = len(files) - max_files
                for filepath in files[:excess]:
                    os.remove(filepath)
                    log5(f"[EnvoyQuarantine5] Rotated/deleted old quarantine file: {filepath}")
        except Exception as e:
            log5(f"[EnvoyQuarantine5] ERROR during quarantine rotation: {e}")

    # --------------------------------------------------------
    # PERSISTENCE HELPER
    # --------------------------------------------------------
    def _save_to_disk(self, prefix: str, identifier: str, data: dict):
        try:
            safe_id = hashlib.sha256(identifier.encode("utf-8")).hexdigest()[:16]
            filename = f"{prefix}_{safe_id}.json"
            filepath = os.path.join(self.quarantine_dir, filename)
            
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                
            log5(f"[EnvoyQuarantine5] Saved quarantine record to disk: {filepath}")
            
            # Spustíme rotáciu a prečistenie starých súborov nad limit 100
            self._rotate_quarantine(100)
        except Exception as e:
            log5(f"[EnvoyQuarantine5] ERROR saving quarantine to disk: {e}")

    # --------------------------------------------------------
    # STORE RAW FETCH RESPONSE
    # --------------------------------------------------------
    def store_raw(self, url: str, raw):
        """
        raw môže byť:
        - bytes
        - dict {"raw": bytes, ...}
        - čokoľvek iné (fallback)
        """

        # 1) bytes
        if isinstance(raw, (bytes, bytearray)):
            entry = {
                "url": url,
                "bytes": len(raw),
                "data": raw[:5000].decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw[:5000])
            }
            self.raw_store.append(entry)
            self._save_to_disk("raw", url, entry)
            log5(f"[EnvoyQuarantine5] Stored RAW bytes ({len(raw)} bytes) for: {url}")
            return

        # 2) dict s kľúčom "raw"
        if isinstance(raw, dict) and "raw" in raw:
            raw_bytes = raw["raw"]
            if isinstance(raw_bytes, (bytes, bytearray)):
                entry = {
                    "url": url,
                    "bytes": len(raw_bytes),
                    "data": raw_bytes[:5000].decode("utf-8", errors="ignore") if isinstance(raw_bytes, bytes) else str(raw_bytes[:5000])
                }
                self.raw_store.append(entry)
                self._save_to_disk("raw", url, entry)
                log5(f"[EnvoyQuarantine5] Stored RAW dict ({len(raw_bytes)} bytes) for: {url}")
                return

        # 3) fallback – neznámy typ (napr. dict s textom alebo iné payloady)
        entry = {
            "url": url,
            "bytes": None,
            "data": str(raw)[:5000]
        }
        self.raw_store.append(entry)
        self._save_to_disk("raw", url, entry if isinstance(raw, dict) else {"url": url, "payload": str(raw)})
        log5(f"[EnvoyQuarantine5] Stored RAW fallback for: {url}")

    # --------------------------------------------------------
    # STORE FLAGGED EXECUTE RESULT
    # --------------------------------------------------------
    def store_flag(self, url: str, reason: str, payload: dict):
        entry = {
            "url": url,
            "reason": reason,
            "payload": payload
        }
        self.flag_store.append(entry)
        self._save_to_disk("flag", url, entry)
        log5(f"[EnvoyQuarantine5] Stored FLAG for: {url} ({reason})")

    # --------------------------------------------------------
    # GETTERS
    # --------------------------------------------------------
    def get_raw(self):
        return list(self.raw_store)

    def get_flags(self):
        return list(self.flag_store)