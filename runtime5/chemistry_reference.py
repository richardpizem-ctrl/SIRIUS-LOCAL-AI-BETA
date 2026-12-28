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
                 if name == row["name_en"] or query.strip() == row["znacka"]), None)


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


def element_definition(name, english=False):
    """Build a bounded read-only reference record from the bundled table."""
    field = "name_en" if english else "nazov"
    row = next((r for r in _elements().values() if r[field] == name), None)
    if row is None:
        return None
    text = (f'{name.capitalize()} is a chemical element (symbol {row["znacka"]}, atomic number {row["protonove_cislo"]}).'
            if english else f'{name.capitalize()} je chemický prvok (značka {row["znacka"]}, protónové číslo {row["protonove_cislo"]}).')
    return {"text": text, "origin": "IUPAC", "source_url": "https://iupac.org/what-we-do/periodic-table-of-elements/"}


def reference_lookup(topic, english=False):
    """Use names from the local table, with a conservative Slovak inflection fallback."""
    from inspektor_general.question_types import inflected_topic

    field = "name_en" if english else "nazov"
    # Explicit element properties can use a correctly cased symbol.
    # A molecule such as CO is never the element Co.
    symbol = next((row for row in _elements().values() if row["znacka"] == topic.strip()), None)
    if symbol:
        return [symbol[field]]
    names = [row[field] for row in _elements().values()]
    exact = [name for name in names if _key(name) == _key(topic)]
    if not exact and english:
        name = element_name(topic, True)
        return [name] if name else []
    return exact or inflected_topic(_key(topic), names, _key)


# Traditional Latin names, distinct from IUPAC English names and symbols.
_LATIN_SOURCE = "Univerzita Palackého v Olomouci: Anglické chemické názvosloví"
_LATIN_URL = "https://ucitelchemie.upol.cz/materialy/nazvoslovi/nazvoslovi_a_bezpecnost_v_angl_jazyce.pdf"
_LATIN_NAMES = {
    "H": ("Hydrogenium", 10), "He": ("Helium", 10), "C": ("Carboneum", 10),
    "N": ("Nitrogenium", 10), "O": ("Oxygenium", 10), "F": ("Fluorum", 10),
    "Na": ("Natrium", 10), "Mg": ("Magnesium", 10), "Al": ("Aluminium", 10),
    "Si": ("Silicium", 10), "S": ("Sulphur", 10), "Cl": ("Chlorum", 10),
    "K": ("Kalium", 10), "Ca": ("Calcium", 10), "Fe": ("Ferrum", 10),
    "Cu": ("Cuprum", 11), "Ag": ("Argentum", 11), "Au": ("Aurum", 11),
    "Hg": ("Hydrargyrum", 11), "Pb": ("Plumbum", 11),
}


def element_facts(entity, english=False, *, reference_name=None):
    name = reference_name or element_name(entity, english)
    if name is None:
        return []
    row = _english_element(name) if english else _elements().get(_key(name))
    if row is None:
        return []
    labels = ("has symbol", "has atomic number") if english else ("má značku", "má protónové číslo")
    origin = "Local periodic table (IUPAC)" if english else "Lokálna periodická tabuľka (IUPAC)"
    facts = [
        {"source": entity, "relation": relation, "target": row[attribute],
         "provenance": {"origin": origin, "source_url": "https://iupac.org/what-we-do/periodic-table-of-elements/"}}
        for attribute, relation in zip(("znacka", "protonove_cislo"), labels)
    ]
    if pair := _LATIN_NAMES.get(row["znacka"]):
        value, page = pair
        facts.append({
            "source": entity,
            "relation": "has the Latin name" if english else "má latinský názov",
            "target": value,
            "provenance": {"origin": _LATIN_SOURCE, "source_url": f"{_LATIN_URL}#page={page}"},
        })
    return facts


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
