"""One-way, source-bearing, aspect-limited names from a local reviewed pack."""
from dataclasses import dataclass
from functools import lru_cache
import json
import re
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
    match: str = "name"

    def evidence(self):
        return {"alternate_name": self.alias, "canonical_name": self.canonical,
                "source_title": self.source_title, "source_url": self.source_url}


def _notation(term, language):
    # Chemical symbol case is meaningful. Convert only subscript digits,
    # never compatibility-normalize the letters or accept lookalikes.
    term = term.strip()
    if language == "EN":
        term = re.sub(r"^(?i:a|an|the)\s+", "", term)
    return term.translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))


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
            match = row.get("match", "name")
            if match not in {"name", "formula"}:
                return ()
            if match == "formula" and (not re.fullmatch(r"(?:[A-Z][a-z]?[0-9]*)+", alias)
                                       or aspects != (("what", "definition"),)):
                return ()
            link = urlsplit(url)
            if (row["language"] not in {"SK", "EN"} or link.scheme != "https"
                    or not link.hostname or link.username or link.password
                    or not all(isinstance(s, str) and 0 < len(s.strip()) <= 200
                               for s in (alias, canonical, title))
                    or exact(alias) == exact(canonical) or not aspects
                    or any(a not in {("what", "definition"), ("what", "use"), *COUNT_LABELS} for a in aspects)):
                return ()
            result.append(DocumentedName(row["language"], alias, canonical, aspects, title, url, match))
        return tuple(result)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return ()


def lookup(requested, language, aspect, *, include_elements=False):
    from .topic_resolution import spelling_equivalent, surface
    asked = surface(requested, language)
    matches = tuple(row for row in _load() if row.language == language and aspect in row.aspects
                    and (_notation(requested, language) == row.alias if row.match == "formula"
                         else spelling_equivalent(asked, row.alias)))
    if len(matches) == 1:
        return matches[0]
    if not matches and include_elements:
        from runtime5.chemistry_reference import _elements
        from .question_types import REFERENCE_PROPERTIES
        if aspect in {("what", "definition"), *REFERENCE_PROPERTIES}:
            notation = _notation(requested, language)
            rows = [r for r in _elements().values() if r["znacka"] == notation]
            if len(rows) == 1:
                return DocumentedName(language, notation, rows[0]["name_en" if language == "EN" else "nazov"],
                    (aspect,), "IUPAC Periodic Table of Elements",
                    "https://iupac.org/what-we-do/periodic-table-of-elements/", "element_symbol")
    return None


def notation_warning(requested, language, aspect):
    """Return possible exact notations only when a specific ambiguity is real."""
    from runtime5.chemistry_reference import _elements
    from .question_types import REFERENCE_PROPERTIES
    text = _notation(requested, language)
    known = {row.alias for row in _load() if row.language == language and row.match == "formula"}
    if aspect in REFERENCE_PROPERTIES:
        known |= {row["znacka"] for row in _elements().values()}
    folded = sorted(x for x in known if x.casefold() == text.casefold())
    if text in known and lookup(requested, language, aspect, include_elements=True) is None:
        return folded
    if text not in known and folded:
        return folded
    return ()


def resolve(row, requested, entities, edges):
    """Use only the existing exact canonical key; refuse conflicts and chains."""
    from runtime5.TECHNIC import ALIASES, _attributes, _label
    from .topic_resolution import exact, key, surface
    canonical = exact(row.canonical)
    if row.match in {"formula", "element_symbol"}:
        name = _notation(requested, row.language)
        identity = lambda value: _notation(value, row.language)
    else:
        name = key(surface(requested, row.language))
        identity = key
    # A homonym already present in the graph or a conflicting relation must
    # not be hidden. Do not let graph aliases vouch for the canonical target.
    for stored in entities:
        if exact(stored) != canonical and _attributes(entities[stored]).get("type") != "alias":
            if name in {identity(stored), identity(_label(stored, entities))}:
                return None, "conflict"
    for edge in edges:
        if key(edge["relation"]) not in ALIASES:
            continue
        if identity(edge["source"]) == name and exact(edge["target"]) != canonical:
            return None, "conflict"
        if exact(edge["source"]) == canonical:
            return None, "conflict"
    matches = tuple(stored for stored in entities if exact(stored) == canonical)
    if len(matches) != 1 or _attributes(entities[matches[0]]).get("type") == "alias":
        return None, "missing" if not matches else "conflict"
    return matches[0], None
