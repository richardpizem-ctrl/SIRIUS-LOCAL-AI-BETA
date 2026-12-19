"""Reference-backed comparison profiles; never infer a shared fact from word overlap."""
import re
from collections import defaultdict
from types import SimpleNamespace
from urllib.parse import urlsplit

from runtime5.TECHNIC import _attributes, _edges

from . import general
from .explanation_contract import Evidence, Request, key
from .topic_resolution import exact

_ASPECT = ("compare", "profile")
_KEYS = ("comparison_common", "comparison_feature")
_USGS = ("USGS", "Water Density", "https://www.usgs.gov/water-science-school/science/water-density")
_CYCLE = ("USGS", "Water cycle", "https://www.usgs.gov/special-topics/water-science-school/water-cycle")
_SNOW = ("National Snow and Ice Data Center", "Snow", "https://nsidc.org/learn/parts-cryosphere/snow")
_AIR = ("NASA", "The Atmosphere: Getting a Handle on Carbon Dioxide",
        "https://science.nasa.gov/earth/climate-change/greenhouse-gases/the-atmosphere-getting-a-handle-on-carbon-dioxide/")
_EARTH = ("NASA", "Earth Facts", "https://science.nasa.gov/earth/facts/")

_CHEMISTRY = ("OpenStax", "Chemistry 2e: Chemistry in Context",
              "https://openstax.org/books/chemistry-2e/pages/1-1-chemistry-in-context")
_PHYSICS = ("OpenStax", "Physics: Section Summary",
            "https://openstax.org/books/physics/pages/1-section-summary")

# Keep per-topic facts rather than storing answers for every pair. Compare
# only records on the same axis; there is no default notion of similarity.
_PROFILES = {
    "SK": {
        "chémia": ("matter", "Chémia skúma látky a ich premeny.",
                   "Chémia sa sústreďuje na zloženie a vlastnosti látok a ich chemické premeny.", _CHEMISTRY),
        "fyzika": ("matter", "Fyzika sa zaoberá hmotou a jej interakciami.",
                   "Fyzika skúma všeobecné zákony hmoty, energie, priestoru a času a ich vzájomné pôsobenie.", _PHYSICS),
        "sneh": ("water", "Ľadové kryštáliky v snehu sú z vody.", "Sneh tvoria kryštáliky ľadu, ktoré padajú ako zrážky.", _SNOW),
        "ľad": ("water", "Ľad je voda (H₂O).", "Ľad je voda v tuhom skupenstve.", _USGS),
        "voda": ("water", "Chemický vzorec vody je H₂O.", "Voda označuje látku, ktorá môže byť kvapalná, tuhá alebo plynná.", _CYCLE),
        "kvapalná voda": ("water", "Kvapalná voda je H₂O.", "Kvapalná voda je voda v kvapalnom skupenstve.", _USGS),
        "vzduch": ("atmosphere", "Zemský vzduch je zmes plynov v atmosfére Zeme.", "Vzduch je zmes plynov.", _AIR),
        "zemská atmosféra": ("atmosphere", "Atmosféra Zeme pozostáva z plynov.", "Zemská atmosféra je plynný obal Zeme.", _EARTH),
    },
    "EN": {
        "chemistry": ("matter", "Chemistry studies substances and their transformations.",
                      "Chemistry focuses on the composition, properties and chemical transformations of substances.", _CHEMISTRY),
        "physics": ("matter", "Physics studies matter and its interactions.",
                    "Physics studies general laws of matter, energy, space and time, and their interactions.", _PHYSICS),
        "snow": ("water", "The ice crystals in snow are made of water.", "Snow consists of ice crystals that fall as precipitation.", _SNOW),
        "ice": ("water", "Ice is water (H₂O).", "Ice is water in its solid state.", _USGS),
        "water": ("water", "Water has the chemical formula H₂O.", "Water is a substance that can be liquid, solid or gas.", _CYCLE),
        "liquid water": ("water", "Liquid water is H₂O.", "Liquid water is water in its liquid state.", _USGS),
        "air": ("atmosphere", "Earth’s air is a mixture of gases in its atmosphere.", "Air is a mixture of gases.", _AIR),
        "earth's atmosphere": ("atmosphere", "Earth’s atmosphere consists of gases.", "Earth’s atmosphere is the gaseous envelope of Earth.", _EARTH),
    },
}
_COMMON = {
    "matter": ("Oba odbory skúmajú hmotu, ale z iného hľadiska.", "Both fields study matter, but from different perspectives."),
    "water": ("Oba pojmy sa týkajú vody (H₂O).", "Both concepts concern water (H₂O)."),
    "atmosphere": ("Oba pojmy sa týkajú plynov v okolí Zeme.", "Both concepts concern gases around Earth."),
}


# A direction-bearing relation about the scope of a concept, not a generic
# synonym, taxonomy link, shared word, or guessed overlap.
SCOPE_PART = "comparison_scope_part_of"
_SCOPE_REQUEST = ("compare", "scope")
_MAGNETISM = ("OpenStax", "College Physics: Section Summary",
              "https://openstax.org/books/college-physics/pages/22-section-summary")
_ELECTROMAGNETISM = ("OpenStax", "Physics: Magnetic Fields, Field Lines, and Force",
                     "https://openstax.org/books/physics/pages/20-1-magnetic-fields-field-lines-and-force")
_SCOPE_REFERENCES = {
    "SK": (
        ("magnetizmus", "Magnetizmus zahŕňa magnetické polia a ich účinky.", _MAGNETISM),
        ("elektromagnetizmus", "Elektromagnetizmus zahŕňa elektrické aj magnetické javy.",
         _ELECTROMAGNETISM),
    ),
    "EN": (
        ("magnetism", "Magnetism concerns magnetic fields and their effects.", _MAGNETISM),
        ("electromagnetism", "Electromagnetism encompasses both electric and magnetic phenomena.",
         _ELECTROMAGNETISM),
    ),
}
_DEFINITIONS = ("definition_brief", "definition", "zhrnutie", "text", "envoy_aspect_definition")


def _source_record(source):
    return dict(zip(("origin", "title", "source_url"), source))


def _with_slovak_spelling_variants(entities, relations):
    """Use one view of a legacy unaccented key and its accented spelling.

    Do not merge two accented words, conflicting definitions, or alias targets.
    The original graph and its edge records are never written.
    """
    remap, variants_by_key = {}, defaultdict(list)
    for name in entities:
        variants_by_key[key(name)].append(name)
    aliased = {name for edge in relations if key(edge["relation"]) == "alias"
               for name in (edge["source"], edge["target"])}
    for bare in tuple(entities):
        if exact(bare) != key(bare) or not re.fullmatch(r"[a-z]+(?: [a-z]+)*", bare):
            continue
        variants = [name for name in variants_by_key[bare] if name != bare]
        if len(variants) != 1:
            continue
        accented = variants[0]
        a, b = _attributes(entities[bare]), _attributes(entities[accented])
        # A diacritic-free key alone does not establish identity (sud/súd).
        # Legacy imports retain their accented display name in the record.
        display = a.get("nazov") or a.get("name")
        if not isinstance(display, str) or exact(display) != exact(accented):
            continue
        if (a.get("type") == "alias" or b.get("type") == "alias"
                or bare in aliased or accented in aliased):
            continue
        if any(value and b.get(name) and value != b[name] for name, value in a.items()
               if name not in {"nazov", "name"}):
            continue
        has_a, has_b = (any(info.get(field) for field in _DEFINITIONS) for info in (a, b))
        if has_a and has_b:
            continue
        # Keep the originating definition's own provenance together with it.
        values = {**(b if has_a else a), **(a if has_a else b)}
        values["nazov"] = accented
        entities[accented] = {"attributes": values}
        del entities[bare]
        remap[bare] = accented
    return tuple({**edge, "source": remap.get(edge["source"], edge["source"]),
                  "target": remap.get(edge["target"], edge["target"])} for edge in relations)


def comparison_view(graph, language):
    """Read-only spelling and local reference supplement for comparisons."""
    entities, relations = dict(graph.entities), tuple(_edges(graph))
    if language == "SK":
        relations = _with_slovak_spelling_variants(entities, relations)
    entities.setdefault("snow" if language == "EN" else "sneh", {"attributes": {}})
    references = _SCOPE_REFERENCES[language]
    for name, definition, source in references:
        if not any(_attributes(entities.get(name)).get(field) for field in _DEFINITIONS):
            attrs = dict(_attributes(entities.get(name)))
            attrs["definition_brief"] = {"text": definition, **_source_record(source)}
            entities[name] = {"attributes": attrs}
    for name in (("chémia", "fyzika") if language == "SK" else ("chemistry", "physics")):
        entities.setdefault(name, {"attributes": {}})
    smaller, larger = (row[0] for row in references)
    if not any(edge["relation"] == SCOPE_PART
               and {edge["source"], edge["target"]} == {smaller, larger} for edge in relations):
        relations += ({"source": smaller, "relation": SCOPE_PART, "target": larger,
                       **_source_record(_ELECTROMAGNETISM)},)
    return SimpleNamespace(entities=entities, relations=relations)


def _has_url(record):
    try:
        url = urlsplit(record.get("source_url", ""))
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
    except (ValueError, TypeError, AttributeError):
        return False


def _sourced_definition(part, language):
    trace = part.get("audit_trace") or {}
    if trace.get("verdict") == "audited" and not trace.get("retries"):
        if any(_has_url(item["provenance"]) for item in trace["evidence"]):
            return part
        # A legacy local definition may have no article URL. Independently
        # audit a known reference, without pretending it was the old source.
        entity = trace["entity"]
        for name, definition, source in _SCOPE_REFERENCES[language]:
            if name == entity:
                evidence = Evidence("E1", language, entity, "attribute", "definition",
                                    definition, tuple(_source_record(source).items()))
                _, reference = general.run(Request(language, entity, ("what", "definition")),
                                           (evidence,), attribute_keys=("definition",))
                if reference["verdict"] == "audited" and not reference["retries"]:
                    return {"label": entity, "audit_trace": reference}
    return None


def compare_scope(graph, entities, details, language):
    """Release a scope contrast only from two definitions and a typed edge."""
    if len(entities) != 2 or not all(entities):
        return None
    supports = [_sourced_definition(part, language) for part in details]
    if not all(supports):
        return None
    edges = [edge for edge in _edges(graph) if edge["relation"] == SCOPE_PART
             and {edge["source"], edge["target"]} == set(entities)
             and edge.get("status") not in {"pending", "proposed", "quarantined", "draft", "rejected"}]
    if not edges:
        return None
    if len({(edge["source"], edge["target"]) for edge in edges}) != 1:
        return None
    left, right = edges[0]["source"], edges[0]["target"]
    evidence = tuple(Evidence(f"E{i}", language, left, "relation", SCOPE_PART, right,
                              tuple((k, edge[k]) for k in ("origin", "title", "source_url")
                                    if isinstance(edge.get(k), str) and edge[k].strip()),
                              any(edge.get(k) is True for k in ("negated", "negative", "denied"))
                              or str(edge.get("polarity", "")).casefold() == "negative")
                     for i, edge in enumerate(edges, 1)
                     if _has_url(edge) or any(edge.get(k) for k in ("negated", "negative", "denied"))
                     or str(edge.get("polarity", "")).casefold() == "negative")
    if not evidence or any(item.negative for item in evidence):
        return None
    if not all(dict(item.sources).get("origin") and _has_url(dict(item.sources)) for item in evidence):
        return None
    _, trace = general.run(Request(language, left, _SCOPE_REQUEST), evidence,
                           relation_keys=(SCOPE_PART.replace("_", " "),))
    if trace["verdict"] != "audited" or trace["retries"]:
        return None
    a, b = left[:1].upper() + left[1:], right[:1].upper() + right[1:]
    en = language == "EN"
    def definition(part):
        row = part["audit_trace"]
        sources = {i["evidence_id"] for i in row["evidence"] if _has_url(i["provenance"])}
        return next(c["value"] for c in row["claims"] if sources.intersection(c["evidence_ids"]))
    result = (f"Difference in scope: {a} is one part of {right}, not a synonym for it." if en else
              f"Rozdiel v rozsahu: {a} je súčasť širšieho pojmu „{right}“, nie jeho synonymum.")
    ordered = [supports[entities.index(term)] for term in (left, right)]
    lines = [result, *(definition(part) for part in ordered)]
    ordered.append({"label": f"{a} → {b}", "audit_trace": trace})
    return "\n".join(lines), ordered


def compare_profiles(entities, language):
    profiles = _PROFILES[language]
    left, right = (profiles.get(entity) for entity in entities)
    if left is None or right is None or left[0] != right[0]:
        return None
    en = language == "EN"
    common = _COMMON[left[0]][int(en)]
    details = []
    for entity, profile in zip(entities, (left, right)):
        _, common_premise, feature, source = profile
        sources = tuple(zip(("origin", "title", "source_url"), source))
        evidence = tuple(Evidence(f"E{i}", language, entity, "attribute", k, value, sources)
                         for i, (k, value) in enumerate(zip(_KEYS, (common_premise, feature)), 1))
        _, trace = general.run(Request(language, entity, _ASPECT), evidence, attribute_keys=_KEYS)
        if trace["verdict"] != "audited" or trace["retries"] or len(trace["claims"]) != len(_KEYS):
            return None
        details.append({"label": entity, "audit_trace": trace})
    return (("In common: " if en else "Spoločné: ") + common + "\n"
            + ("Difference: " if en else "Rozdiel: ") + left[2] + " " + right[2], details)
