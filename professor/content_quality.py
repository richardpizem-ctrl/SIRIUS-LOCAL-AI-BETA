"""Conservative, read-only selection of topics and evidence for Professor idle."""

from collections import defaultdict
import re

from runtime5.TECHNIC import _attributes, _node, _search_key

DEFINITION_RELATIONS = {"je", "sú", "su", "is", "are"}
PROCEDURE_RELATIONS = {"postup", "vyzaduje postup", "procedure", "requires procedure",
                       "has procedure", "has steps"}
METADATA = {"name", "nazov", "professor_explanation", "source", "sources",
            "source_url", "envoy_source_url", "origin", "provenance", "zdroj"}
NUMBERED_STEP = re.compile(r"(?:^|[\r\n]|[.!?;:]\s+)\s*(\d{1,2})[.)]\s+\S")
BULLETED_STEP = re.compile(r"(?m)^\s*[-*•]\s+\S")
STRUCTURED_STEP_FIELDS = {"kroky", "steps"}
ORDINAL_START = re.compile(
    r"^(?:prv\w*|druh\w*|tret\w*|stvrt\w*|piat\w*|siest\w*|siedm\w*|"
    r"osm\w*|deviat\w*|desiat\w*|first|second|third|fourth|fifth|sixth|"
    r"seventh|eighth|ninth|tenth)$")
EN_SUPERLATIVE = {"simplest", "largest", "smallest", "oldest", "youngest",
                  "longest", "shortest", "highest", "lowest", "most", "least"}


def is_step_block(text):
    """Recognize lists, not an isolated numeric label or decimal value."""
    numbers = [int(match[1]) for match in NUMBERED_STEP.finditer(text)]
    return (any(right == left + 1 for left, right in zip(numbers, numbers[1:]))
            or len(BULLETED_STEP.findall(text)) >= 2)


def _has_steps(attrs):
    for field in STRUCTURED_STEP_FIELDS:
        value = attrs.get(field)
        if isinstance(value, str) and is_step_block(value):
            return True
        if isinstance(value, list) and sum(
            isinstance(item, str) and bool(item.strip()) for item in value
        ) >= 2:
            return True
    return False


def _reads_as_description(label, language):
    words = re.findall(r"[^\W_]+", _search_key(label))
    if language == "EN" and words[:1] in (["a"], ["an"], ["the"]):
        words = words[1:]
    if not words:
        return False
    superlative = words[0].startswith("naj") if language == "SK" else words[0] in EN_SUPERLATIVE
    return (len(words) >= 5
            or (len(words) >= 4 and bool(ORDINAL_START.fullmatch(words[0])))
            or (len(words) >= 2 and superlative))


def classify_content(kg, language, *, protected=()):
    """Return labels to review without changing the graph or its text.

    A descriptive label is not enough on its own: a definition-only node has
    one defining owner, no other use as a target, no outbound relation, and
    no independent attributes beyond labels and provenance.
    """
    incoming = defaultdict(set)
    outgoing = set()
    for edge in kg.relations:
        if not isinstance(edge, dict) or not all(
            isinstance(edge.get(field), str) and edge[field].strip()
            for field in ("source", "relation", "target")
        ):
            continue
        source, relation, target = (_node(edge[field]) for field in ("source", "relation", "target"))
        outgoing.add(source)
        incoming[target].add((source, relation))

    types = {}
    protected = set(protected)
    for key, entity in kg.entities.items():
        attrs = _attributes(entity)
        labels = (key, attrs.get("name"), attrs.get("nazov"))
        if _has_steps(attrs) or any(isinstance(label, str) and is_step_block(label) for label in labels):
            types[key] = "procedure"
            continue
        normalized = _node(key)
        definitions = incoming[normalized]
        if (key not in protected and normalized not in outgoing and definitions
                and len({owner for owner, _ in definitions}) == 1
                and all(relation in DEFINITION_RELATIONS for _, relation in definitions)
                and not (set(attrs) - METADATA)
                and _reads_as_description(key, language)):
            types[key] = "definition_only"
    return types


def professor_evidence_filter(types):
    """Exclude procedure edges from idle evidence; retain definition passages."""
    procedures = {_node(key) for key, kind in types.items() if kind == "procedure"}

    def allows(edge):
        return (_search_key(edge["relation"]) not in PROCEDURE_RELATIONS
                and all(_node(edge[field]) not in procedures and not is_step_block(edge[field])
                        for field in ("source", "target")))

    return allows
