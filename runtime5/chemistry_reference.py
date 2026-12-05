"""Answer element-property queries from the shared SK/EN periodic table."""

import csv
from functools import lru_cache
from pathlib import Path
import unicodedata


def _key(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold())
                   if not unicodedata.combining(c)).strip()


@lru_cache(maxsize=1)
def _elements():
    table = Path(__file__).resolve().parent.parent / "knowledge_packs" / "chemistry" / "iupac_sk.csv"
    with table.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return {_key(row["nazov"]): row for row in rows}


def _english_element(query):
    name = {"aluminium": "aluminum", "caesium": "cesium"}.get(_key(query), _key(query))
    return next((row for row in _elements().values()
                 if name in (row["name_en"], row["znacka"].casefold())), None)


def element_name(query, english=False):
    key = _key(query)
    if english:
        # A bare symbol can collide with an ordinary word in graph exploration.
        row = next((row for row in _elements().values() if row["name_en"] == key), None)
        if key in {"aluminium", "caesium"}:
            row = _english_element(query)
        return row["name_en"] if row else None
    row = _elements().get(key)
    if row and unicodedata.normalize("NFC", query.strip().casefold()) == row["nazov"].casefold():
        return row["nazov"]
    return None


def reference_lookup(topic, english=False):
    """Use names from the local table, with a conservative Slovak inflection fallback."""
    from inspektor_general.question_types import inflected_topic

    field = "name_en" if english else "nazov"
    names = [row[field] for row in _elements().values()]
    exact = [name for name in names if _key(name) == _key(topic)]
    if not exact and english:
        name = element_name(topic, True)
        return [name] if name else []
    return exact or inflected_topic(_key(topic), names, _key)


def element_facts(entity, english=False, *, reference_name=None):
    name = reference_name or element_name(entity, english)
    if name is None:
        return []
    row = _english_element(name) if english else _elements()[_key(name)]
    labels = ("has symbol", "has atomic number") if english else ("má značku", "má protónové číslo")
    origin = "Local periodic table (IUPAC)" if english else "Lokálna periodická tabuľka (IUPAC)"
    return [
        {"source": entity, "relation": relation, "target": row[attribute],
         "provenance": {"origin": origin}}
        for attribute, relation in zip(("znacka", "protonove_cislo"), labels)
    ]


def display_symbol(symbol):
    # Latin origin of Cu: https://pubchem.ncbi.nlm.nih.gov/element/Copper
    return "Cu (cuprum)" if symbol == "Cu" else symbol


def element_property(query, attribute, english=False):
    if english:
        row = _english_element(query)
        if row is None:
            message = f"I cannot identify the element '{query}' in the local periodic table."
            return {"status": "NOT_FOUND", "entity": query, "message": message, "response": message}
        label = "the symbol" if attribute == "znacka" else "atomic number"
        name = row["name_en"]
        value = display_symbol(row[attribute]) if attribute == "znacka" else row[attribute]
        message = f"{name[:1].upper()}{name[1:]} has {label} {value}."
        return {"status": "OK", "entity": name, "message": message, "response": message,
                "source": "Local periodic table (IUPAC)"}

    label = {"znacka": "značku", "protonove_cislo": "protónové číslo"}[attribute]
    row = _elements().get(_key(query))
    if row is None:
        message = f"V lokálnej periodickej tabuľke nepoznám prvok {query}."
        return {"status": "NOT_FOUND", "entity": query, "message": message, "response": message}
    name = row["nazov"]
    value = display_symbol(row[attribute]) if attribute == "znacka" else row[attribute]
    message = f"{name[:1].upper()}{name[1:]} má {label} {value}."
    return {"status": "OK", "entity": name, "message": message, "response": message,
            "source": "Lokálna periodická tabuľka (IUPAC)"}
