# -*- coding: utf-8 -*-
import json
from pathlib import Path

class BilingualQueryEngine:
    def __init__(self, base_dir=None):
        self.base_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parent.parent
        self.sk_data = self._load(self.base_dir / "autosave_kg.json")
        self.en_data = self._load(self.base_dir / "autosave_kg_en.json")

    def _load(self, path):
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"relations": []}

    def query(self, entity_name):
        term = entity_name.strip().lower()
        for lang, g in [("SK", self.sk_data), ("EN", self.en_data)]:
            res = [r for r in g.get("relations", []) if term in str(r.get("source", "")).lower()]
            if res:
                return {"lang": lang, "term": term, "count": len(res), "sample": res[0]}
        return {"status": "NOT_FOUND", "term": term}

if __name__ == "__main__":
    e = BilingualQueryEngine()
    print("- SK (bryndza):", e.query("bryndza"))
    print("- EN (tachometer):", e.query("tachometer"))
