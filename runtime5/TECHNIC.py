"""Read-only bounded graph context and explicit two-premise membership reasoning."""

from collections import defaultdict, deque
from copy import deepcopy
import json
import re
import unicodedata

from .diagnostics import decision, technic_conclusion


ALIASES = {"alias", "synonymum", "canonical"}
MEMBERSHIP = {
    "patrí medzi", "je druh", "is_a",
    "is a type of", "is a kind of", "belongs to",
}


def _node(text):
    return " ".join(unicodedata.normalize("NFC", str(text)).casefold().split())


def _search_key(text):
    return "".join(
        char for char in unicodedata.normalize("NFD", _node(text))
        if unicodedata.category(char) != "Mn"
    )


def _attributes(entity):
    if not isinstance(entity, dict):
        return {}
    attrs = entity.get("attributes", entity)
    return attrs if isinstance(attrs, dict) else {}


def _label(key, entities):
    attrs = _attributes(entities.get(key))
    return str(attrs.get("nazov") or attrs.get("name") or key)


def _sort_fact(edge):
    parts = tuple(edge[key] for key in ("source", "relation", "target"))
    return tuple(_node(part) for part in parts) + parts


def _edges(kg):
    return sorted(
        (edge for edge in getattr(kg, "relations", ())
         if isinstance(edge, dict)
         and all(isinstance(edge.get(key), str) and edge[key].strip()
                 for key in ("source", "relation", "target"))),
        key=lambda edge: _sort_fact(edge) + (json.dumps(edge, ensure_ascii=False, sort_keys=True, default=str),),
    )


def _resolve(query, entities, edges, *, prefer_key=False):
    """Keep every alias branch; never silently pick an ambiguous target."""
    names = defaultdict(set)
    keys = defaultdict(set)
    for key, entity in entities.items():
        keys[_node(key)].add(key)
        for name in (key, _label(key, entities)):
            names[_search_key(name)].add(key)
    aliases = defaultdict(set)
    for edge in edges:
        if _node(edge["relation"]) in ALIASES:
            aliases[_node(edge["source"])].update(keys.get(_node(edge["target"]), ()))
    exact = keys.get(_node(query)) if prefer_key else None
    pending = list(exact or names.get(_search_key(query), ()))
    seen, resolved = set(), set()
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        targets = aliases.get(_node(key))
        if targets:
            pending.extend(targets)
        elif _attributes(entities[key]).get("type") != "alias":
            resolved.add(key)
    return sorted(resolved, key=lambda key: (_search_key(key), key))


def _provenance(edge, entities):
    result = {}
    for key in ("source_url", "origin", "zdroj", "envoy_source_url"):
        value = edge.get(key)
        if isinstance(value, str) and value.strip():
            result[key] = value
    if edge.get("professor_rule") == "explicit_stored_sentence_v1":
        for key in ("article_title", "evidence", "verification_status", "source_list_size",
                    "alias_name", "alias_source_title", "alias_source_url", "alias_evidence", "alias_binding"):
            value = edge.get(key)
            if isinstance(value, str) and value.strip():
                result[key] = value
    attrs = _attributes(entities.get(edge.get("source")))
    for key, output in (("envoy_source_url", "entity_source_url"),
                        ("source_url", "entity_reference"),
                        ("zdroj", "entity_source"), ("origin", "entity_origin")):
        value = attrs.get(key)
        if isinstance(value, str) and value.strip():
            result[output] = value
    return result or {"origin": "neznámy"}


def _fact(edge, entities):
    return {**{key: edge[key] for key in ("source", "relation", "target")},
            "provenance": _provenance(edge, entities)}


_EN_PROVENANCE_LABELS = {"zdroj": "source"}
_EN_PROVENANCE_VALUES = {
    "neznámy": "unknown",
    "lokálna_databáza": "local database",
    "externá_znalostná_báza": "external knowledge base",
    "preklad faktu zo SK grafu": "translated from the Slovak knowledge graph",
}


def _provenance_text(provenance, english, *, include_keys=True):
    if english:
        provenance = {
            _EN_PROVENANCE_LABELS.get(key, key): _EN_PROVENANCE_VALUES.get(value, value)
            for key, value in provenance.items()
        }
    return "; ".join(f"{key}: {value}" if include_keys else value
                     for key, value in provenance.items())


def fact_display_target(fact):
    if fact["relation"] in {"má značku", "has symbol"}:
        from .chemistry_reference import display_symbol

        return display_symbol(fact["target"])
    return fact["target"]


def _fact_text(fact, english=False):
    provenance = _provenance_text(fact["provenance"], english)
    text = f"{fact['source']} — {fact['relation']} → {fact_display_target(fact)} [{provenance}]"
    return f"{text} — {fact['evidence']}" if fact.get("evidence") else text


# Traversal supplies context, never a new inference rule.
MAX_DEPTH = 3
MAX_CONTEXT_FACTS = 64
MAX_CONTEXT_NODES = 64


def membership_claim(fact):
    """Semantic display identity only; original evidence is never rewritten."""
    relation, target = _node(fact["relation"]), _node(fact["target"])
    if relation == "patrí" and target.startswith("medzi "):
        target = target[len("medzi "):].strip()
    elif relation not in {_node(label) for label in MEMBERSHIP}:
        return None
    if not target:
        return None
    return (_node(fact["source"]), "membership", target)


def material_presence_path(subject, target, evidence):
    """Propose only constituent → mixture → location, not arbitrary composition."""
    from inspektor_general.explanation_contract import MIXTURE_COMPONENT, MIXTURE_PRESENT

    usable = [item for item in evidence if item.kind == "relation" and not item.negative]
    for first in usable:
        if first.predicate != MIXTURE_COMPONENT or first.subject != subject:
            continue
        for second in usable:
            if (second.predicate == MIXTURE_PRESENT and second.subject == first.value
                    and second.value == target and first.language == second.language
                    and len({subject, first.value, target}) == 3):
                return first.id, second.id
    return ()


def taxonomy_path(subject, target, evidence, limit=4):
    """Propose a short, directed type-of path; the auditor validates it independently."""
    from inspektor_general.explanation_contract import taxonomy_relation

    outgoing = defaultdict(list)
    for item in evidence:
        if item.kind == "relation" and not item.negative and taxonomy_relation(item.predicate):
            outgoing[item.subject].append(item)
    queue = deque([(subject, (), frozenset({subject}))])
    while queue:
        node, path, seen = queue.popleft()
        if node == target and path:
            return path
        if len(path) >= limit:
            continue
        for item in outgoing[node]:
            if item.value not in seen:
                queue.append((item.value, path + (item.id,), seen | {item.value}))
    return ()


def _domain(edge, entities):
    for data in (edge, _attributes(entities.get(edge["source"]))):
        for key in ("oblast", "domain", "oblasť"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    relation = _node(edge["relation"])
    if membership_claim(edge):
        return "classification"
    if relation in {"používa sa na", "používa sa v", "využíva sa na", "used for", "used in", "has use"}:
        return "use"
    # Unknown predicates remain explicit graph predicates, not guessed disciplines.
    return edge["relation"]


def _context(entity, entities, edges):
    outgoing = defaultdict(list)
    members = defaultdict(list)
    for edge in edges:
        if _node(edge["relation"]) not in ALIASES:
            outgoing[_node(edge["source"])].append(edge)
        if claim := membership_claim(edge):
            members[claim[2]].append(edge)
    pending = deque([(entity, [])])
    visited = {_node(entity)}
    seen_facts, facts = set(), []
    while pending and len(facts) < MAX_CONTEXT_FACTS:
        current, path = pending.popleft()
        if len(path) >= MAX_DEPTH:
            continue
        for edge in outgoing.get(_node(current), ()):
            fact = _fact(edge, entities)
            identity = tuple(_node(fact[key]) for key in ("source", "relation", "target"))
            if identity in seen_facts:
                continue
            seen_facts.add(identity)
            route = path + [fact]
            facts.append({"fact": fact, "domain": _domain(edge, entities), "path": route})
            target = _node(edge["target"])
            if target not in visited and len(visited) < MAX_CONTEXT_NODES:
                visited.add(target)
                pending.append((edge["target"], route))
            if len(facts) >= MAX_CONTEXT_FACTS:
                break
        # Show examples of the category in their original direction.
        # Other facts about an example do not describe the current entity.
        if path and membership_claim(path[-1]) is None:
            continue
        for edge in members.get(_node(current), ()):
            if len(facts) >= MAX_CONTEXT_FACTS:
                break
            identity = tuple(_node(edge[key]) for key in ("source", "relation", "target"))
            if identity in seen_facts:
                continue
            seen_facts.add(identity)
            fact = _fact(edge, entities)
            facts.append({"fact": fact, "domain": _domain(edge, entities), "path": path + [fact]})
    return facts


_PASSAGE = re.compile(r"([^.!?\n]+?)\s+prechádza cez\s+([^.!?,;:\n]+)", re.IGNORECASE)


def _definition_passages(entity, entities):
    for owner, value in entities.items():
        attrs = _attributes(value)
        summary = attrs.get("zhrnutie")
        if attrs.get("stav") != "obohatené_cez_envoy" or not isinstance(summary, str):
            continue
        names = {_node(owner), _node(_label(owner, entities))}
        forms = names | {name[:-1] + "u" for name in names if name.endswith("a")}
        for match in _PASSAGE.finditer(summary):
            source = _node(match[1])
            if source not in entities or source == owner or _node(match[2]) not in forms:
                continue
            if entity is None or entity in (source, owner):
                fact = _fact({"source": source, "relation": "prechádza cez",
                              "target": owner}, entities)
                provenance = _provenance({"source": owner, "origin": "Envoy"}, entities)
                fact["provenance"] = provenance
                fact["evidence"] = match[0].strip() + "."
                yield fact


def topic_fact_inventory(kg, language, target_filter, *, edge_filter=None):
    """Index the same local evidence sources as explore, without deriving anything."""
    from .chemistry_reference import element_facts, element_name

    english = language == "EN"
    entities = kg.entities
    incident = defaultdict(list)

    def attach(fact):
        for endpoint in {_node(fact["source"]), _node(fact["target"])}:
            incident[endpoint].append(fact)

    for edge in _edges(kg):
        if (_node(edge["relation"]) not in ALIASES and target_filter(edge["target"])
                and (edge_filter is None or edge_filter(edge))):
            attach(_fact(edge, entities))
    if not english:
        for fact in _definition_passages(None, entities):
            if edge_filter is None or edge_filter(fact):
                attach(fact)

    inventory = {}
    for key in entities:
        reference_name = element_name(key, english)
        if reference_name or _node(key) in incident:
            facts = incident[_node(key)]
            references = element_facts(key, english, reference_name=reference_name) if reference_name else []
            inventory[key] = (*facts, *references)
    return inventory


def topics_with_facts(kg, language, target_filter):
    return set(topic_fact_inventory(kg, language, target_filter))


def _nuclear_proton_count(entity, facts, reference_facts, english=False):
    relation = "has atomic number" if english else "má protónové číslo"
    premise = next((fact for fact in reference_facts if fact["relation"] == relation), None)
    if premise is None:
        return []
    numbers = {fact["target"].strip() for fact in facts
               if _node(fact["source"]) == _node(entity)
               and _node(fact["relation"]) == relation}
    if numbers != {premise["target"]}:
        decision("TECHNIC", "EN" if english else "SK", entity, "conflicting_atomic_numbers",
                 expected=premise, observed=sorted(numbers))
        return []
    number = int(premise["target"])
    unit = "protón" if number == 1 else "protóny" if 2 <= number <= 4 else "protónov"
    if english:
        unit = "proton" if number == 1 else "protons"
    return [{
        "source": entity,
        "relation": "has in its atomic nucleus" if english else "má v jadre atómu",
        "target": f"{number} {unit}",
        "premises": [premise],
        "rule_id": "atomic_number_to_protons",
        "rule": ("The atomic number is the number of protons in an atomic nucleus." if english
                 else "Protónové číslo udáva počet protónov v jadre atómu."),
    }]


def explore(kg, query, language="SK", *, topic_aliases=None, target_filter=None,
            exact_topic=False, edge_filter=None):
    """Return facts and conclusions without ENVOY, graph mutation or file I/O."""
    from .chemistry_reference import element_facts, element_name

    english = str(language).upper().startswith("EN")
    query = str(query or "").strip()
    entities = getattr(kg, "entities", {})
    edges = _edges(kg)
    if target_filter is not None:
        edges = [edge for edge in edges if target_filter(edge["target"])]
    if edge_filter is not None:
        edges = [edge for edge in edges if edge_filter(edge)]
    matches = [query] if exact_topic and query in entities else []
    if not exact_topic:
        matches = _resolve(query, entities, edges, prefer_key=english)
    # Prefer literal names (including punctuation) and preserve ambiguity.
    if not exact_topic and not matches and query.endswith((".", "?", "!")):
        matches = _resolve(query[:-1].rstrip(), entities, edges, prefer_key=english)
    if not exact_topic and english and not matches:
        parts = query.split(maxsplit=1)
        if len(parts) == 2 and parts[0].casefold() in {"a", "an", "the"}:
            without_article = parts[1]
            matches = _resolve(without_article, entities, edges, prefer_key=True)
            if not matches and without_article.endswith((".", "?", "!")):
                matches = _resolve(without_article[:-1].rstrip(), entities, edges, prefer_key=True)
    if topic_aliases and not exact_topic:
        matches = sorted({topic_aliases.get(key, key) for key in matches})
    base = {"action": "TECHNIC_EXPLORE", "query": query}
    reference_name = element_name(query.rstrip(".?!"), english)
    if reference_name and not exact_topic:
        canonical_matches = [
            key for key in matches
            if _node(reference_name) in {_node(key), _node(_label(key, entities))}
        ]
        if len(canonical_matches) == 1:
            matches = canonical_matches
        else:
            matches = [reference_name]
            entities, edges = {}, []
    if not matches:
        message = (f"SIRIUS: The graph does not know '{query}'." if english
                   else f"SIRIUS: Graf nepozná názov '{query}'.")
        return {**base, "status": "NOT_FOUND", "message": message, "options": []}
    if len(matches) > 1:
        options = [{"entity": key, "name": _label(key, entities)} for key in matches]
        choices = ", ".join(f"{item['name']} ({item['entity']})" for item in options)
        prefix = "Ambiguous name. Choose" if english else "Nejednoznačný názov. Vyber"
        return {**base, "status": "AMBIGUOUS", "options": options,
                "message": f"SIRIUS: {prefix}: {choices}."}

    entity = matches[0]
    outgoing = defaultdict(list)
    for edge in edges:
        outgoing[_node(edge["source"])].append(edge)
    facts = []
    for edge in edges:
        if _node(edge["relation"]) in ALIASES:
            continue
        if _node(entity) in (_node(edge["source"]), _node(edge["target"])):
            facts.append(_fact(edge, entities))
    existing = {_sort_fact(fact) for fact in facts}
    reference_facts = element_facts(entity, english, reference_name=reference_name)
    facts.extend(fact for fact in reference_facts if _sort_fact(fact) not in existing)
    if not english:
        for fact in _definition_passages(entity, entities):
            key = _sort_fact(fact)
            if key not in existing and (edge_filter is None or edge_filter(fact)):
                facts.append(fact)
                existing.add(key)
    memberships = {_node(label) for label in MEMBERSHIP}
    known = {_node(key) for key in entities}
    conclusions = _nuclear_proton_count(entity, facts, reference_facts, english)
    seen_conclusions = set()
    for first in outgoing[_node(entity)]:
        middle = _node(first["target"])
        if _node(first["relation"]) not in memberships or middle not in known:
            continue
        for second in outgoing.get(middle, ()):
            end = _node(second["target"])
            if (_node(second["relation"]) not in memberships or end not in known
                    or len({_node(entity), middle, end}) != 3):
                continue
            identity = (_node(entity), end)
            if identity in seen_conclusions:
                continue
            seen_conclusions.add(identity)
            conclusions.append({
                "source": entity, "relation": "belongs to" if english else "patrí medzi",
                "target": second["target"],
                "premises": [_fact(first, entities), _fact(second, entities)],
            })

    context = _context(entity, entities, edges)
    attrs = deepcopy(_attributes(entities.get(entity)))
    attrs = {key: attrs[key] for key in sorted(attrs)}
    title = _label(entity, entities)
    lines = [f"SIRIUS TECHNIC: {title}"]
    summary = (attrs.get("summary") or attrs.get("definition")) if english else None
    summary = summary or attrs.get("zhrnutie")
    if isinstance(summary, str) and summary:
        ref = _provenance({"source": entity}, entities)
        lines.append(summary + " [" + _provenance_text(ref, english, include_keys=False) + "]")
    lines.append("Direct facts:" if english else "Priame fakty:")
    lines.extend("- " + _fact_text(fact, english) for fact in facts)
    if not facts:
        lines.append("- none" if english else "- žiadne")
    lines.append("Conclusions:" if english else "Odvodené závery:")
    for conclusion in conclusions:
        technic_conclusion("EN" if english else "SK", entity, conclusion)
        lines.append(f"- {conclusion['source']} — {conclusion['relation']} → {conclusion['target']}")
        if rule := conclusion.get("rule"):
            lines.append(f"  - {'Rule' if english else 'Pravidlo'}: {rule}")
        lines.extend("  - " + _fact_text(fact, english) for fact in conclusion["premises"])
    if not conclusions:
        lines.append("- none" if english else "- žiadne")
    lines.append("Related context (explicit facts):" if english else "Súvisiaci kontext (doložené vzťahy):")
    lines.extend("- " + _fact_text(item["fact"], english) for item in context if len(item["path"]) > 1)
    return {**base, "status": "ok", "entity": entity, "attributes": attrs,
            "reference_facts": reference_facts,
            "facts": facts, "context": context, "conclusions": conclusions, "message": "\n".join(lines)}
