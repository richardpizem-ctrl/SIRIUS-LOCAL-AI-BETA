"""Explicit question shapes. A shape identifies a property and a relation direction."""
import re

INGREDIENTS = ("what", "ingredients")
OXIDE_COMPOSITION = ("what", "oxide_composition")
MATERIAL = ("what", "material")
PRODUCTS_FROM = ("what", "products_from")
MILK_TYPE = ("what", "milk_type")
USE = ("what", "use")
MEASURES = ("what", "measures")
MEASURED_BY = ("what", "measured_by")
HABITAT = ("where", "habitat")
DIET = ("what", "diet")
REQUIREMENTS = ("what", "requirements")
PLANET_ORDER = ("what", "planet_order_from_sun")
USERS_OF = ("what", "users_of")
INPUTS_USED = ("what", "inputs_used")
CONTENTS = ("what", "contents")
MEMBERSHIP = ("what", "membership")
# Slovak "čo používa X" can denote either endpoint. Choose only a
# supported direction, or explicitly ask rather than reverse a fact.
USE_DIRECTION = ("what", "use_direction")
CONTENT_DIRECTION = ("what", "content_direction")
CONTAINERS_OF = ("what", "containers_of")
REVERSE_ASPECTS = {PRODUCTS_FROM, USERS_OF, CONTAINERS_OF}
PROVED_RELATIONS = {INPUTS_USED, CONTENTS, MEMBERSHIP, CONTAINERS_OF}
NEGATIVE_RELATIONS = {
    INPUTS_USED: {"nepouziva", "nepouzivaju", "nevyuziva", "nevyuzivaju", "does not use", "do not use"},
    USERS_OF: {"nepouziva", "nepouzivaju", "nevyuziva", "nevyuzivaju", "does not use", "do not use"},
    CONTENTS: {"neobsahuje", "neobsahuju", "does not contain", "do not contain"},
    CONTAINERS_OF: {"neobsahuje", "neobsahuju", "does not contain", "do not contain"},
    MEMBERSHIP: {"nepatri medzi", "nepatria medzi", "does not belong to", "do not belong to"},
}
ATOMIC_NUMBER = ("what", "atomic_number")
SYMBOL = ("what", "symbol")
LATIN_NAME = ("what", "latin_name")
REFERENCE_PROPERTIES = {ATOMIC_NUMBER, SYMBOL, LATIN_NAME}
# A count belongs to a named property of one topic, not to a keyword in prose.
TYPICAL_ROAD_WHEEL_COUNT = "typical_road_wheel_count"
COUNT_LABELS = {
    ("what", "leg_count"): ("počet nôh", "number of legs"),
    ("what", "wheel_count"): ("počet kolies", "number of wheels"),
    ("what", "seat_count"): ("počet sedadiel", "number of seats"),
}
_COUNT_SURFACES = {
    "SK": {"noh": "leg_count", "kolies": "wheel_count", "sedadiel": "seat_count"},
    "EN": {"legs": "leg_count", "wheels": "wheel_count", "seats": "seat_count"},
}


def count_value(value):
    """Only unqualified, nonnegative integer counts; never parse a summary."""
    if type(value) is int and 0 <= value < 10**9:
        return str(value)
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,8}", value):
        return value
    return None


def count_patterns(language):
    en = language == "EN"
    for surface, aspect in _COUNT_SURFACES[language].items():
        patterns = ((rf"how many {surface} (?:does|do) (.+?) have",
                     rf"(?:what is (?:the )?)?number of {surface} (?:of|on|for) (.+)",
                     rf"how many {surface} (?:has|have) (.+?) got",
                     rf"how many {surface} (.+?) (?:has|have)(?: got)?")
                    if en else (rf"kolko {surface} (?:ma|maju) (.+)",
                                rf"kolko {surface} (.+?) (?:ma|maju)",
                                rf"aky pocet {surface} (?:ma|maju) (.+)",
                                rf"(?:aky je )?pocet {surface} (.+)",
                                rf"kolko (?:ma|maju) (.+?) {surface}"))
        yield from ((("what", aspect), pattern) for pattern in patterns)


def count_followup_topic(text, language):
    """Extract the replacement name from an explicit elliptical question."""
    prefix = r"(?:and what about|what about|and) " if language == "EN" else r"(?:a co|a čo|a) "
    match = re.fullmatch(prefix + r"([^?!.;,]{1,80})\?", " ".join(text.split()), re.I)
    if not match:
        return None
    term = match[1].strip(' "„“”')
    if language == "EN":
        term = re.sub(r"^(?:an?|the) ", "", term, flags=re.I)
    # A name, not a clause, explicit procedure, generic pronoun or question.
    stops = ({"is", "are", "does", "do", "has", "have", "and", "or", "it", "they", "how", "why", "what"}
             if language == "EN" else
             {"je", "su", "sú", "ma", "má", "maju", "majú", "a", "alebo", "to", "on", "ona",
              "ono", "ako", "preco", "prečo", "co", "čo", "kolko", "koľko"})
    words = term.split()
    if (1 <= len(words) <= 4 and all(word.replace("-", "").isalpha() for word in words)
            and not any(word.casefold() in stops for word in words)):
        return term
    return None


NEW_ASPECTS = {HABITAT, DIET, REQUIREMENTS, PLANET_ORDER, INGREDIENTS, OXIDE_COMPOSITION, MATERIAL, PRODUCTS_FROM, MILK_TYPE, USE, USERS_OF, INPUTS_USED, CONTENTS, MEMBERSHIP, USE_DIRECTION, CONTENT_DIRECTION, CONTAINERS_OF,
               *REFERENCE_PROPERTIES, *COUNT_LABELS, ("what", "classification")}

MATERIAL_REL = {"vyraba sa z", "vyrobene z", "stavia sa z", "material", "made from", "made of", "material of"}
MILK_REL = {"druh mlieka", "milk type", *MATERIAL_REL}
ATTRIBUTE_KEYS = {
    HABITAT: {"habitat","vyskyt","rozsirenie"},
    DIET: {"diet","strava","potrava"},
    REQUIREMENTS: {"requirements","needs","potrebuje","potreby","poziadavky"},
    PLANET_ORDER: {"planet_order_from_sun"},
    INGREDIENTS: {"composition", "ingredients", "zlozenie", "zlozky"},
    CONTENTS: {"composition", "ingredients", "zlozenie", "zlozky", "envoy_aspect_composition"},
    OXIDE_COMPOSITION: {"oxide_composition"},
    MATERIAL: {"materials", "material", "made_from", "vyrobene_z"},
    MILK_TYPE: {"milk_type", "druh_mlieka"},
    USE: {"uses", "use", "purpose", "application", "applications", "usage", "aplikacia", "aplikacie", "ucel", "pouzitie", "vyuzitie", "stored_use_excerpt"},
    **{aspect: {aspect[1], field} for aspect, field in (
        (("what", "leg_count"), "pocet_noh"), (("what", "wheel_count"), "pocet_kolies"),
        (("what", "seat_count"), "pocet_sedadiel"),
    )},
}
ATTRIBUTE_KEYS[("what", "wheel_count")].add(TYPICAL_ROAD_WHEEL_COUNT)
RELATION_KEYS = {
    HABITAT: {"zije v","vyskytuje sa v","lives in","found in","habitat"},
    DIET: {"zivi sa","zerie","eats","feeds on","diet"},
    REQUIREMENTS: {"potrebuje","vyzaduje","requires","needs"},
    PLANET_ORDER: {"planet order from sun"},
    INGREDIENTS: {"pozostava", "pozostavaju", "sklada sa z", "consists of", "contains", "obsahuje"},
    MATERIAL: MATERIAL_REL,
    PRODUCTS_FROM: MATERIAL_REL,
    MILK_TYPE: MILK_REL,
    USE: {"pouziva sa", "pouziva sa na", "vyuziva sa na", "sluzi", "sluzi na", "used for",
          "is used for", "has use", "serves as", "has purpose"},
    USERS_OF: {"pouziva", "pouzivaju", "vyuziva", "vyuzivaju", "uses", "use"},
    INPUTS_USED: {"pouziva", "pouzivaju", "vyuziva", "vyuzivaju", "uses", "use"},
    CONTENTS: {"obsahuje", "obsahuju", "contains", "contain"},
    CONTAINERS_OF: {"obsahuje", "obsahuju", "contains", "contain"},
    # Direct group membership is not necessarily a transitive subclass link.
    MEMBERSHIP: {"patri medzi", "patria medzi", "belongs to", "je druh", "is a type of", "is a kind of", "is a"},
    ATOMIC_NUMBER: {"ma protonove cislo", "has atomic number"},
    SYMBOL: {"ma znacku", "has symbol"},
    LATIN_NAME: {"ma latinsky nazov", "has the latin name"},
}
_SK_PRONOUN = {"to", "neho", "nej", "toho", "nich", "nichto", "tie", "ony", "on", "ona"}
_EN_PRONOUN = {"it", "this", "that", "them", "they", "these", "those"}

SK = (
    (MEASURED_BY, r"(?:cim sa meria|cim meriame|aky pristroj meria|ktory pristroj meria) (.+)"),
    (MEASURES, r"co (?:meria|meraju) (.+)"),
    (MEASURES, r"co (.+?) (?:meria|meraju)"),
    (HABITAT, r"(?:kde zije|kde ziju|kde sa vyskytuje|kde sa vyskytuju) (.+)"),
    (DIET, r"(?:cim sa zivi|cim sa zivia|co zerie) (.+)"),
    (DIET, r"cim sa (.+?) (?:zivi|zivia)"),
    (REQUIREMENTS, r"co (?:potrebuje|potrebuju|vyzaduje|vyzaduju) (.+)"),
    (REQUIREMENTS, r"co (.+?) (?:potrebuje|potrebuju|vyzaduje|vyzaduju)"),    (LATIN_NAME, r"(?:aky je )?latinsky nazov (.+)"),
    (LATIN_NAME, r"aky latinsky nazov ma (.+)"),
    (LATIN_NAME, r"ako sa (.+?) povie po latinsky"),
    (LATIN_NAME, r"ako sa povie po latinsky (.+)"),
    (ATOMIC_NUMBER, r"(?:ake (?:je|ma) )?(?:protonove|atomove) cislo (.+)"),
    (ATOMIC_NUMBER, r"(?:ake (?:protonove|atomove) cislo ma|kolko protonov ma) (.+)"),
    (SYMBOL, r"(?:aka je )?(?:chemicka )?znacka (.+)"),
    (SYMBOL, r"aku (?:chemicku )?znacku ma (.+)"),
    (MILK_TYPE, r"z akeho mlieka sa vyrab(?:a|aju) (.+)"),
    (PRODUCTS_FROM, r"co sa (?:zo? (.+?) vyrab(?:a|aju)|vyrab(?:a|aju) zo? (.+))"),
    (PRODUCTS_FROM, r"co sa da vyrobit zo? (.+)"),
    (INGREDIENTS, r"z coho sa sklad(?:a|aju) (.+)"),
    (INGREDIENTS, r"z coho je zlozen(?:a|e|y) (.+)"),
    (INGREDIENTS, r"ake je zlozenie (.+)"),
    (MATERIAL, r"z coho (?:je|su)(?: vyroben(?:e|y|a))? (.+)"),
    (MATERIAL, r"(?:ake suroviny|ake materialy) sa pouzivaju na vyrobu (.+)"),
    (MATERIAL, r"(?:z akych surovin|z akych materialov) sa vyrab(?:a|aju) (.+)"),
    (OXIDE_COMPOSITION, r"ake oxidy obsahuje (.+)"),
    (MATERIAL, r"z coho sa vyrab(?:a|aju) (.+)"),
    (CONTENTS, r"co (.+?) (?:obsahuje|obsahuju)"),
    (CONTENT_DIRECTION, r"co (?:obsahuje|obsahuju) (.+)"),
    (CONTAINERS_OF, r"(?:kto alebo co|co alebo kto) (?:obsahuje|obsahuju) (.+)"),
    (MEMBERSHIP, r"(?:kam (?:patri|patria)|do akej skupiny (?:patri|patria)|medzi co (?:patri|patria)) (.+)"),
    (MEMBERSHIP, r"do akej skupiny (.+?) (?:patri|patria)"),
    (INPUTS_USED, r"co (.+?) (?:pouziva|pouzivaju|vyuziva|vyuzivaju)"),
    (USE_DIRECTION, r"co (?:pouziva|pouzivaju|vyuziva|vyuzivaju) (.+)"),
    (USERS_OF, r"(?:kto|aky stroj|ktory stroj|ake stroje|ktore stroje|ake zariadenia) (?:pouziva|pouzivaju|vyuziva|vyuzivaju) (.+)"),
    (USE, r"(?:na ?co|na aky ucel) (?:sa )?(?:pouziva(?:ju)?|pouzivame|vyuziva(?:ju)?|sluzi(?:a)?) (.+)"),
    (USE, r"(?:na ?co|k comu) (.+?) (?:sluzi(?:a)?|sa pouziva(?:ju)?)"),
    (USE, r"k comu (?:sluzi(?:a)?|sa pouziva(?:ju)?) (.+)"),
)
EN = (
    (MEASURED_BY, r"(?:what|which instruments?|which devices?) (?:measure|measures) (.+)"),
    (MEASURED_BY, r"what (?:is|are) (.+?) measured with"),
    (MEASURES, r"what (?:does|do) (.+?) measure"),
    (HABITAT, r"where (?:does|do) (.+?) live"),
    (DIET, r"what (?:does|do) (.+?) (?:eat|feed on)"),
    (REQUIREMENTS, r"what (?:does|do) (.+?) (?:need|require)"),    (LATIN_NAME, r"(?:what is (?:the )?)?latin name (?:of|for) (.+)"),
    (LATIN_NAME, r"what (?:is|are) (.+?) called in latin"),
    (ATOMIC_NUMBER, r"(?:what is (?:the )?)?atomic number(?: of)? (.+)"),
    (ATOMIC_NUMBER, r"how many protons (?:do|does) (.+?) (?:have|contain)"),
    (SYMBOL, r"(?:what is (?:the )?)?(?:chemical )?symbol(?: for| of)? (.+)"),
    (MILK_TYPE, r"what (?:kind of |type of )?milk (?:is|are) (.+?) made (?:from|of)"),
    (PRODUCTS_FROM, r"what (?:is|are|can be) (?:made|produced) from (.+)"),
    (INGREDIENTS, r"what (?:do|does) (.+?) consist of"),
    (INGREDIENTS, r"what (?:is|are) (.+?) composed of"),
    (INGREDIENTS, r"what is (?:the )?composition of (.+)"),
    (MATERIAL, r"(?:what|which) (?:raw materials|materials) (?:are used to make|go into making) (.+)"),
    (OXIDE_COMPOSITION, r"(?:what|which) oxides (?:does|do) (.+?) contain"),
    (MATERIAL, r"what (?:is|are) (.+?) made (?:of|from)"),
    (CONTENTS, r"what (?:do|does) (.+?) contain"),
    (INPUTS_USED, r"what (?:do|does) (.+?) use"),
    (CONTAINERS_OF, r"what (?:contains|contain) (.+)"),
    (MEMBERSHIP, r"(?:what|which) group (?:does|do) (.+?) belong to"),
    (("what", "classification"), r"what (?:is|are) (.+?) classified as"),
    (USERS_OF, r"(?:what|who|(?:what|which) (?:machines?|devices?|tools?)) (?:use|uses) (.+)"),
    (USE, r"what (?:is|are) (.+?) used for"),
    (USE, r"what (?:do|does) (?:people|you|we|they) use (.+?) for"),
    (USE, r"what (?:purpose|use) (?:do|does) (.+?) (?:serve|have)"),
)


def parse(norm, language):
    en = language == "EN"
    for (kind, aspect), regex in (*(EN if en else SK), *count_patterns(language)):
        match = re.fullmatch(regex, norm)
        if match:
            name = next(part for part in match.groups() if part is not None)
            if en:
                name = re.sub(r"^(?:an?|the) ", "", name)
            pronouns = _EN_PRONOUN if en else _SK_PRONOUN
            return {"topic": None if name in pronouns else name, "kind": kind, "aspect": aspect}
    if norm in ({"what does it measure", "what do they measure"} if en else {"co meria", "co meraju"}):
        return {"topic": None, "kind": "what", "aspect": "measures"}
    if norm in ({"what is it used for", "what are they used for"} if en else
                {"na co sa pouziva", "na co sluzi", "na co to sluzi", "k comu sluzi"}):
        return {"topic": None, "kind": "what", "aspect": "use"}
    return None


def causal_clause(phrase, language):
    """Recognize a bounded subject–condition clause, not free-form entailment."""
    heads = r"^(?:is|are|does|do) (.+)" if language == "EN" else r"^(?:(?:je|su) )?(.+)"
    match = re.fullmatch(heads, phrase)
    if not match:
        return ()
    words = match[1].split()
    if not 2 <= len(words) <= 12 or len(match[1]) > 120:
        return ()
    # Both spans are required. No deletion of negation or unsupported
    # qualifiers; the condition must match the evidence later.
    return tuple((" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words)))


def multiword_case_match(topic, name):
    """Match common singular adjective+noun cases, with agreement on every word."""
    asked, canonical = topic.split(), name.split()
    if not 2 <= len(asked) == len(canonical) <= 4 or topic == name:
        return False
    if not all(word.isalpha() for word in asked + canonical):
        return False
    noun = canonical[-1]
    if noun.endswith("a"):
        adj, stem = "a", noun[:-1]
        cases = (("ej", "y"), ("ej", "e"), ("u", "u"), ("ou", "ou"))
    elif noun.endswith("ie"):
        adj, stem = "e", noun[:-2]
        cases = (("eho", "ia"), ("emu", "iu"), ("om", "i"), ("ym", "im"))
    elif noun.endswith("o"):
        adj, stem = "e", noun[:-1]
        cases = (("eho", "a"), ("emu", "u"), ("om", "e"), ("ym", "om"))
    elif not noun.endswith(("e", "i", "u", "y")):
        adj, stem = "y", noun
        cases = (("eho", "u"), ("emu", "u"), ("om", "e"), ("ym", "om"))
    else:
        return False
    soft_base = {"a": "ia", "e": "ie", "y": "i"}[adj]
    soft_case = {"eho": "ieho", "emu": "iemu", "om": "om", "ym": "im",
                 "ej": "ej", "u": "iu", "ou": "ou"}
    modifiers = []
    for word in canonical[:-1]:
        if word.endswith(soft_base) and len(word) - len(soft_base) >= 3:
            modifiers.append((word[:-len(soft_base)], True))
        elif word.endswith(adj) and len(word) >= 4:
            modifiers.append((word[:-1], False))
        else:
            return False
    return len(stem) >= 3 and any(
        asked == [*(root + (soft_case[ae] if soft else ae) for root, soft in modifiers), stem + ne]
        for ae, ne in cases)


def multiword_inflected_topics(topic, names, normalize):
    words = topic.split()
    if not 2 <= len(words) <= 4 or len(topic) > 96 or not all(word.isalpha() for word in words):
        return []
    return sorted({name for name in names if multiword_case_match(topic, normalize(name))})


def inflected_topic(topic, names, normalize):
    """Offer bounded, unique Slovak case forms backed by existing names, never invent a node."""
    prefix, _, word = topic.rpartition(" ")
    variants = set()
    for ending in ("a", "u", "e"):
        if len(word) >= 4 and word.endswith(ending):
            variants.update((word[:-1], word[:-1] + "o", word[:-1] + "a"))
    if len(word) >= 4 and word.endswith("y"):
        variants.add(word[:-1] + "a")
    if len(word) >= 5 and word.endswith("izmu"):
        variants.add(word + "s")
    if len(word) >= 6 and word.endswith("izmom"):
        variants.add(word[:-2] + "us")
    if len(word) >= 6 and word.endswith("ovi"):
        variants.add(word[:-3])
    if len(word) >= 5 and word.endswith("om"):
        variants.update((word[:-2], word[:-2] + "o"))
    if len(word) >= 5 and word.endswith("ou"):
        variants.update((word[:-2], word[:-2] + "a"))
    if len(word) >= 5 and word.endswith("ia"):
        variants.add(word[:-2] + "ie")
    if len(word) >= 5 and word.endswith("ii"):
        variants.add(word[:-1] + "a")
    if len(word) >= 6 and word.endswith(("ani", "eni")):
        variants.add(word + "e")
    candidates = {f"{prefix} {variant}".strip() for variant in variants} - {topic}
    return sorted(set(multiword_inflected_topics(topic, names, normalize))
                  | {name for name in names if normalize(name) in candidates})


def milk_value(predicate, value, normalize):
    if normalize(predicate).replace("_", " ") in {"druh mlieka", "milk type"}:
        return True
    # General 'milk' does not identify a kind, and a definition is not a recipe.
    return bool(re.fullmatch(r"(?:kravske(?:ho)?|kozie(?:ho)?|ovcie(?:ho)?|byvolie(?:ho)?) mlie(?:ko|ka)|(?:cow|goat|sheep|buffalo)(?:['’]s)? milk", normalize(value)))
