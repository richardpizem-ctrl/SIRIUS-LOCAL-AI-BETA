"""Reference-backed comparison profiles; never infer a shared fact from word overlap."""
from types import SimpleNamespace

from . import general
from .explanation_contract import Evidence, Request

_ASPECT = ("compare", "profile")
_KEYS = ("comparison_common", "comparison_feature")
_USGS = ("USGS", "Water Density", "https://www.usgs.gov/water-science-school/science/water-density")
_CYCLE = ("USGS", "Water cycle", "https://www.usgs.gov/special-topics/water-science-school/water-cycle")
_SNOW = ("National Snow and Ice Data Center", "Snow", "https://nsidc.org/learn/parts-cryosphere/snow")
_AIR = ("NASA", "The Atmosphere: Getting a Handle on Carbon Dioxide",
        "https://science.nasa.gov/earth/climate-change/greenhouse-gases/the-atmosphere-getting-a-handle-on-carbon-dioxide/")
_EARTH = ("NASA", "Earth Facts", "https://science.nasa.gov/earth/facts/")

# Keep per-topic facts rather than storing answers for every pair. Compare
# only records on the same axis; there is no default notion of similarity.
_PROFILES = {
    "SK": {
        "sneh": ("water", "Ľadové kryštáliky v snehu sú z vody.", "Sneh tvoria kryštáliky ľadu, ktoré padajú ako zrážky.", _SNOW),
        "ľad": ("water", "Ľad je voda (H₂O).", "Ľad je voda v tuhom skupenstve.", _USGS),
        "voda": ("water", "Chemický vzorec vody je H₂O.", "Voda označuje látku, ktorá môže byť kvapalná, tuhá alebo plynná.", _CYCLE),
        "kvapalná voda": ("water", "Kvapalná voda je H₂O.", "Kvapalná voda je voda v kvapalnom skupenstve.", _USGS),
        "vzduch": ("atmosphere", "Zemský vzduch je zmes plynov v atmosfére Zeme.", "Vzduch je zmes plynov.", _AIR),
        "zemská atmosféra": ("atmosphere", "Atmosféra Zeme pozostáva z plynov.", "Zemská atmosféra je plynný obal Zeme.", _EARTH),
    },
    "EN": {
        "snow": ("water", "The ice crystals in snow are made of water.", "Snow consists of ice crystals that fall as precipitation.", _SNOW),
        "ice": ("water", "Ice is water (H₂O).", "Ice is water in its solid state.", _USGS),
        "water": ("water", "Water has the chemical formula H₂O.", "Water is a substance that can be liquid, solid or gas.", _CYCLE),
        "liquid water": ("water", "Liquid water is H₂O.", "Liquid water is water in its liquid state.", _USGS),
        "air": ("atmosphere", "Earth’s air is a mixture of gases in its atmosphere.", "Air is a mixture of gases.", _AIR),
        "earth's atmosphere": ("atmosphere", "Earth’s atmosphere consists of gases.", "Earth’s atmosphere is the gaseous envelope of Earth.", _EARTH),
    },
}
_COMMON = {
    "water": ("Oba pojmy sa týkajú vody (H₂O).", "Both concepts concern water (H₂O)."),
    "atmosphere": ("Oba pojmy sa týkajú plynov v okolí Zeme.", "Both concepts concern gases around Earth."),
}


def comparison_view(graph, language):
    """Make names from this bounded local supplement resolvable, without writes."""
    entities = dict(graph.entities)
    # Other profiles already have names in the question-aspects supplement.
    # This stub does not override historical Envoy definitions or provenance.
    entities.setdefault("snow" if language == "EN" else "sneh", {"attributes": {}})
    return SimpleNamespace(entities=entities, relations=tuple(getattr(graph, "relations", ())))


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
