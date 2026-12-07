"""Narrow, idempotent repair for the historical Slovak flowerpot alias."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

FLOWERPOT = "kvetin\u00e1\u010d"
WRONG = "kvetnica (poprad)"
DEFINITION = "Kvetin\u00e1\u010d je n\u00e1doba na pestovanie rastl\u00edn."
FORMS = {FLOWERPOT, "kvetinac"}
ALIAS_LABELS = {"alias", "synonymum", "canonical", "synonym", "synonym of"}
DEFINITIONS = {
    "definition", "definition_brief", "zhrnutie", "text", "popisy", "envoy_aspect_definition"
}


def clean(value):
    return value.strip().casefold() if isinstance(value, str) else ""


def legacy_edge(row):
    return (clean(row.get("source")) in FORMS
            and clean(row.get("relation")) == "alias"
            and clean(row.get("target")) == WRONG)


def repair_flowerpot(path):
    """Update only a graph with the known erroneous edge; leave other data intact.

    Keep a byte-for-byte snapshot before replacing the original atomically.
    An existing definition or a separately documented alias is not overwritten.
    """
    path = Path(path)
    if not path.is_file():
        return False
    original = path.read_bytes()
    data = json.loads(original.decode("utf-8-sig"))
    if not isinstance(data, dict):
        return False
    entities, relations = data.get("entities"), data.get("relations")
    if (not isinstance(entities, dict) or not isinstance(relations, list)
            or not all(isinstance(row, dict) for row in relations)):
        return False
    remaining = [row for row in relations if not legacy_edge(row)]
    if len(remaining) == len(relations):
        return False
    spellings = {name for name in entities if clean(name) in FORMS}
    if any(not isinstance(entities[name], dict) for name in spellings):
        return False
    for name in spellings:
        other_alias = any(clean(row.get("source")) == clean(name)
                          and (clean(row.get("relation")) in ALIAS_LABELS
                               or (clean(row.get("relation")) == "je"
                                   and clean(row.get("target")).startswith(("alias ", "synonymum pre "))))
                          for row in remaining)
        if not other_alias and entities[name].get("type") == "alias":
            del entities[name]["type"]

    # Do not make a competing identity or overwrite local knowledge.
    has_local_definition = any(
        any(entities[name].get(field) for field in DEFINITIONS) for name in spellings
    ) or any(clean(row.get("source")) in FORMS and clean(row.get("relation")) in {"je", "is", "is_a"}
             for row in remaining)
    has_other_alias = any(clean(row.get("source")) in FORMS
                          and (clean(row.get("relation")) in ALIAS_LABELS
                               or (clean(row.get("relation")) == "je"
                                   and clean(row.get("target")).startswith(("alias ", "synonymum pre "))))
                          for row in remaining)
    if not has_local_definition and not has_other_alias and len(spellings) <= 1:
        name = next(iter(spellings), FLOWERPOT)
        entry = entities.setdefault(name, {})
        entry.setdefault("nazov", FLOWERPOT.capitalize())
        entry["definition"] = {"text": DEFINITION, "origin": "pou\u017e\u00edvate\u013e"}

    data["relations"] = remaining
    backup = path.with_name(path.stem + ".before-flowerpot-repair.json")
    try:
        with backup.open("xb") as stream:
            stream.write(original)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        if backup.read_bytes() != original:
            # Do not overwrite another snapshot or restore old user changes.
            raise OSError("Flowerpot backup already exists for a different graph revision")
    tmp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            tmp = stream.name
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        if path.read_bytes() != original:
            raise OSError("Graph changed during flowerpot repair")
        os.replace(tmp, path)
        tmp = None
    finally:
        if tmp is not None:
            Path(tmp).unlink(missing_ok=True)
    return True
