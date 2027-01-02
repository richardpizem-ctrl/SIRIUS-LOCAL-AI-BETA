"""Conservative identity checks for the audited question path.

Graph alias edges are proposals, not identity proof. Supported forms may
come from spelling, an unambiguous qualifier, or the bundled language pack.
"""
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

from .explanation_contract import TopicResolution, key

QUALIFIER = re.compile(r"(.+?) \(([^()]+)\)$")


def exact(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def surface(text, language):
    clean = exact(text)
    return re.sub(r"^(?:a|an|the)\s+", "", clean) if language == "EN" else clean


def balanced_parentheses(text):
    depth = 0
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def qualified_candidates(topic, entities, language):
    """Suggest known senses without treating a stem as proven identity."""
    from runtime5.TECHNIC import _attributes

    identity = key(surface(topic, language))
    return sorted(
        name for name, info in entities.items()
        if (match := QUALIFIER.fullmatch(name)) and key(match[1]) == identity
        and _attributes(info).get("type") != "alias"
    )[:8]


def spelling_equivalent(requested, target):
    # Accent omission can be an input convenience. Replacing already supplied
    # accents (šálka -> Salka) is not evidence that the referent is the same.
    return exact(requested) == exact(target) or (key(requested) == key(target)
                                                 and exact(requested) == key(requested))


def original_term(text, parsed):
    if not text or not parsed.strip():
        return parsed
    from .question_answering import normalize, _QUOTES
    words = list(re.finditer(r"\S+", text))
    count = len(parsed.split())
    matches = []
    for i in range(len(words) - count + 1):
        segment = text[words[i].start():words[i + count - 1].end()].strip()
        segment = segment.strip(_QUOTES + "?! .")
        if normalize(segment) == normalize(parsed.strip(_QUOTES)):
            matches.append(segment)
    return matches[-1] if matches else parsed


@lru_cache(maxsize=1)
def _bundled_aliases():
    path = Path(__file__).resolve().parents[1] / "knowledge_packs" / "question_aspects_v1.json"
    try:
        pack = json.loads(path.read_text(encoding="utf-8"))
        if pack.get("schema") != "sirius.question-aspects.v1":
            return frozenset()
        return frozenset(
            (language, key(alias), key(entity))
            for language, entities in pack["languages"].items()
            for entity, item in entities.items()
            if not item.get("count_only")
            for alias in item["attributes"].get("aliases", ())
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return frozenset()


def has_alias_edge(topic, edges, language):
    from runtime5.TECHNIC import ALIASES
    identity = key(surface(topic, language))
    return any(key(edge["relation"]) in ALIASES and key(edge["source"]) == identity for edge in edges)


def nearby_graph_alias(topic, edges, language):
    # A typo correction must not disguise the first hop of a graph alias.
    from runtime5.TECHNIC import ALIASES
    from .question_answering import _one_edit
    identity = key(surface(topic, language))
    return any(key(edge["relation"]) in ALIASES
               and _one_edit(identity, key(edge["source"])) for edge in edges)


def exact_label_matches(topic, entities, edges, language):
    """Prefer a real key or its exact stored display label before accent folding.

    Alias-only entries and explicit outgoing alias edges never qualify. A
    label can establish the spelling of an accentless storage key, not a
    different word; ambiguous labels remain ambiguous.
    """
    from runtime5.TECHNIC import ALIASES, _attributes, _label
    asked = surface(topic, language)
    blocked = {exact(edge["source"]) for edge in edges if key(edge["relation"]) in ALIASES}
    eligible = [name for name, info in entities.items() if isinstance(name, str)
                and _attributes(info).get("type") != "alias" and exact(name) not in blocked]
    direct = [name for name in eligible if exact(name) == asked]
    if direct:
        return sorted(direct)
    # Exact stored labels must agree with their own spelling.
    labels = [name for name in eligible if exact(_label(name, entities)) == asked
              and spelling_equivalent(name, _label(name, entities))]
    return sorted(labels)


def build_resolution(requested, entity, language, *, graph_alias=False, route="name", stored_label=None):
    asked = surface(requested, language)
    if (stored_label and route == "name" and not graph_alias
            and exact(stored_label) == asked and exact(entity) != asked
            and spelling_equivalent(entity, stored_label)):
        return TopicResolution(requested, entity, "normalized", "stored_label", stored_label)
    if route == "documented_name" or route.startswith("reference_classification_"):
        mode = "alias"
    elif route == "context" or (route == "name" and not graph_alias and exact(requested) == exact(entity)):
        mode = "direct"
    elif graph_alias or (route == "name" and not spelling_equivalent(asked, entity)):
        mode = "alias"
    else:
        mode = "normalized"
    return TopicResolution(requested, entity, mode, route, stored_label if route.startswith("entity_form_") else None)


def narrower_alias_candidate(requested, target, language):
    """Recognize a plausible more specific label for clarification, never for identity."""
    asked = key(surface(requested, language)).split()
    words = key(surface(target, language)).split()
    if not asked or len(words) <= len(asked):
        return False
    if any(words[i:i + len(asked)] == asked for i in range(len(words) - len(asked) + 1)):
        return True
    if language == "EN":
        return len(asked) == 1 and any(asked[0] == word + "s" for word in words)
    if len(asked) == 1 and len(asked[0]) >= 5 and asked[0][-1:] in {"i", "y"}:
        # Legacy alias keys may carry a plural form. This is just a hint.
        return asked[0][:-1] in words
    return False


def reference_classification_forms(requested,language,role):
    """Only existing reviewed taxon names and grammatical forms of those names.

    Not a global synonym registry: an unqualified broader label (such as
    cat for domestic cat) cannot establish a narrower taxon identity.
    """
    from .classification_pack import _load
    from .grammar_forms import entity_form_matches
    data=_load()
    if not data or role not in {"definition","overview","comparison","explanation"}:
        return ()
    nodes,_,links,_,_=data
    subjects={a for a,_,_ in links}
    asked=surface(requested,language)
    exact_hits=set()
    form_hits=set()
    for node in subjects:
        names=nodes[node][language]
        canonical=names[0]
        for name in names:
            if narrower_alias_candidate(name,canonical,language):
                continue
            if spelling_equivalent(asked,name):
                exact_hits.add(canonical)
            elif entity_form_matches(asked,name,language,role):
                form_hits.add(canonical)
    return tuple(sorted(exact_hits or form_hits))


def check_topic(request):
    """Independently verify the identity binding before allowing fact auditing."""
    info = request.resolution
    if info is None:  # Existing internal callers with already canonical entities.
        return None
    if (not isinstance(info, TopicResolution) or info.resolved_entity != request.entity
            or not all(isinstance(value, str) and value.strip() for value in (
                info.requested_term, info.resolved_entity, info.resolution_type, info.route))):
        return "alias_topic_mismatch"
    asked = surface(info.requested_term, request.language)
    target = exact(info.resolved_entity)
    if info.route in {"reference_classification_definition","reference_classification_overview","reference_classification_comparison","reference_classification_explanation"}:
        role=info.route.removeprefix("reference_classification_")
        allowed=(info.resolution_type=="alias"
                 and request.aspect in {("what","definition"),("what","overview")}
                 and reference_classification_forms(info.requested_term,request.language,role)==(info.resolved_entity,))
    elif info.route == "documented_name":
        from .documented_names import lookup

        row = lookup(info.requested_term, request.language, request.aspect, include_elements=True)
        allowed = (info.resolution_type == "alias" and row is not None
                   and exact(row.canonical) == target)
    elif info.resolution_type == "direct":
        allowed = exact(info.requested_term) == target
    elif info.resolution_type == "normalized":
        allowed = spelling_equivalent(asked, target)
        if info.route == "stored_label":
            allowed = (isinstance(info.matched_label, str) and exact(info.matched_label) == asked
                       and spelling_equivalent(target, info.matched_label))
        if not allowed and info.route in {"entity_form_definition","entity_form_overview","entity_form_comparison","entity_form_explanation"}:
            from .grammar_forms import entity_form_matches
            label=info.matched_label or info.resolved_entity
            role=info.route.removeprefix("entity_form_")
            allowed=(spelling_equivalent(info.resolved_entity,label)
                     and request.aspect in {("what","definition"),("what","overview")}
                     and entity_form_matches(asked,label,request.language,role))
        if not allowed and info.route == "typo":
            from .question_answering import _one_edit
            allowed = _one_edit(key(asked), key(target))
        if not allowed and info.route == "inflection" and request.language == "SK":
            from .question_types import inflected_topic
            allowed = bool(inflected_topic(key(asked), (target,), key))
        if not allowed and info.route == "reference":
            from runtime5.chemistry_reference import reference_lookup
            allowed = tuple(reference_lookup(asked, request.language == "EN")) == (info.resolved_entity,)
    elif info.resolution_type == "alias":
        qualifier = QUALIFIER.fullmatch(target)
        allowed = (spelling_equivalent(asked, target)
                   or (qualifier is not None and spelling_equivalent(asked, qualifier[1]))
                   or (qualifier is not None and spelling_equivalent(asked, f"{qualifier[1]} {qualifier[2]}"))
                   or (request.language, key(asked), key(target)) in _bundled_aliases())
    else:
        allowed = False
    return None if allowed else "alias_topic_mismatch"
