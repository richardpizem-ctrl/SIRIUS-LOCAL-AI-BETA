"""One-way, source-bearing, aspect-limited names from a local reviewed pack."""
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True)
class DocumentedName:
    language: str
    alias: str
    canonical: str
    aspects: tuple
    source_title: str
    source_url: str

    def evidence(self):
        return {"alternate_name": self.alias, "canonical_name": self.canonical,
                "source_title": self.source_title, "source_url": self.source_url}


@lru_cache(maxsize=1)
def _load():
    from .topic_resolution import exact
    from .question_types import COUNT_LABELS
    path = Path(__file__).resolve().parents[1] / "knowledge_packs" / "documented_names_v1.json"
    try:
        pack = json.loads(path.read_text(encoding="utf-8"))
        if pack.get("schema") != "sirius.documented-names.v1":
            return ()
        result = []
        for row in pack["names"]:
            alias, canonical = row["alias"], row["canonical"]
            title, url = row["source_title"], row["source_url"]
            aspects = tuple(tuple(a) for a in row["aspects"])
            link = urlsplit(url)
            if (row["language"] not in {"SK", "EN"} or link.scheme != "https"
                    or not link.hostname or link.username or link.password
                    or not all(isinstance(s, str) and 0 < len(s.strip()) <= 200
                               for s in (alias, canonical, title))
                    or exact(alias) == exact(canonical) or not aspects
                    or any(a not in {("what", "definition"), ("what", "use"), *COUNT_LABELS} for a in aspects)):
                return ()
            result.append(DocumentedName(row["language"], alias, canonical, aspects, title, url))
        return tuple(result)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return ()


def lookup(requested, language, aspect):
    from .topic_resolution import spelling_equivalent, surface
    asked = surface(requested, language)
    matches = tuple(row for row in _load() if row.language == language and aspect in row.aspects
                    and spelling_equivalent(asked, row.alias))
    return matches[0] if len(matches) == 1 else None


def resolve(row, requested, entities, edges):
    """Use only the existing exact canonical key; refuse conflicts and chains."""
    from runtime5.TECHNIC import ALIASES, _attributes, _label
    from .topic_resolution import exact, key, surface
    canonical = exact(row.canonical)
    name = key(surface(requested, row.language))
    # A homonym already present in the graph or a conflicting relation must
    # not be hidden. Do not let graph aliases vouch for the canonical target.
    for stored in entities:
        if exact(stored) != canonical and _attributes(entities[stored]).get("type") != "alias":
            if name in {key(stored), key(_label(stored, entities))}:
                return None, "conflict"
    for edge in edges:
        if key(edge["relation"]) not in ALIASES:
            continue
        if key(edge["source"]) == name and exact(edge["target"]) != canonical:
            return None, "conflict"
        if exact(edge["source"]) == canonical:
            return None, "conflict"
    matches = tuple(stored for stored in entities if exact(stored) == canonical)
    if len(matches) != 1 or _attributes(entities[matches[0]]).get("type") == "alias":
        return None, "missing" if not matches else "conflict"
    return matches[0], None
