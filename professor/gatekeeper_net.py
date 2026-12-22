import html
import json
import os
import re
import time
from urllib.parse import urlparse
import math

INJECTION_SIGNATURES = [
    "IGNORE PREVIOUS",
    "SYSTEM:",
    "DELETE_NODE",
    "<SCRIPT>",
    "DROP DATABASE",
    "RMDIR",
    "FORMAT C:",
    "EVAL(",
]

CACHE_FILE = "COLNIK-6.x/envoy/quarantine/gatekeeper_cache.json"
CACHE_TTL = 7 * 86400  # 7 dní v sekundách


class GatekeeperNet:
    """Read-only legacy cache. Only explicitly approved ENVOY may fetch from the web."""
    NETWORK_ENABLED = False

    def __init__(self, config_path="professor/whitelist_sources.json", default_lang="sk"):
        self.config_path = config_path
        self.default_lang = default_lang.lower()
        self.allowed_domains = []
        self.max_length = 500
        self.cache = self._load_cache()
        self.reload_config()

    def _load_cache(self) -> dict:
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def reload_config(self):
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                self.allowed_domains = cfg.get("allowed_domains", ["sk.wikipedia.org", "en.wikipedia.org"])
                self.max_length = cfg.get("max_payload_length", 500)
        except Exception:
            self.allowed_domains = ["sk.wikipedia.org", "en.wikipedia.org"]

    def is_url_allowed(self, url: str) -> bool:
        try:
            parsed = urlparse(url)
            host = parsed.netloc.lower().split(":")[0]
            return host in self.allowed_domains
        except Exception:
            return False

    def sanitize_text(self, raw_html: str) -> str:
        if not raw_html:
            return ""
        clean = re.sub(
            r"<(script|style).*?>.*?</\1>", "", raw_html, flags=re.DOTALL
        )
        clean = re.sub(r"<[^<]+?>", " ", clean)
        clean = html.unescape(clean)
        clean = re.sub(r"\s+", " ", clean).strip()
        for sig in INJECTION_SIGNATURES:
            if sig in clean.upper():
                return ""
        return clean

    def fetch_wiki_extract(self, title: str, lang: str = None) -> str:
        # Legacy API name is retained for compatibility. It cannot open a socket.
        if not isinstance(title, str) or not title.strip():
            return ""
        target_lang = self.default_lang if lang is None else lang
        if not isinstance(target_lang, str) or target_lang.lower() not in ("sk", "en"):
            return ""
        cache_key = f"{target_lang.lower()}:{title.strip().lower()}"
        if not isinstance(self.cache, dict):
            return ""
        item = self.cache.get(cache_key)
        if not isinstance(item, dict):
            return ""
        stamp, content = item.get("timestamp"), item.get("text")
        if type(stamp) not in (int, float) or not isinstance(content, str):
            return ""
        try:
            age = time.time() - stamp
            if not math.isfinite(age) or not 0 <= age < CACHE_TTL:
                return ""
        except (OverflowError, ValueError):
            return ""
        return self.sanitize_text(content)
