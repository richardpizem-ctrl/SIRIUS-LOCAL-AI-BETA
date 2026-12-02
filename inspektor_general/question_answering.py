"""Read-only question routing; names and question intent are separate.

Only explicitly labelled causes/mechanisms are evidence. Definitions and
associations must never stand in for an explanation of a different question.
"""
import re
import unicodedata
import json
from pathlib import Path


def knowledge_view(graph, language):
    """Read an explicit local supplement without modifying either saved graph."""
    entities = dict(graph.entities)
    path = Path(__file__).resolve().parents[1] / 'knowledge_packs' / 'question_aspects_v1.json'
    if path.is_file():
        pack = json.loads(path.read_text(encoding='utf-8'))
        if pack.get('schema') != 'sirius.question-aspects.v1':
            raise ValueError('Unsupported question-aspects pack')
        for key, record in pack.get('languages', {}).get(language, {}).items():
            if not isinstance(record, dict) or not isinstance(record.get('attributes'), dict):
                raise ValueError('Invalid question-aspects entity')
            # Keep current graph attributes authoritative. Only fill absent aspects.
            current = entities.get(key, {})
            attrs = dict(record['attributes'])
            attrs.update(current.get('attributes', current) if isinstance(current, dict) else {})
            entities[key] = {'attributes': attrs}
    return entities


def normalize(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                           if not unicodedata.combining(c)).split()).rstrip("?!. ")


def parse_question(text, language):
    """Return the supported aspect without discarding the question's predicate."""
    norm = normalize(text)
    en = language == "EN"
    norm = re.sub(r"^and " if en else r"^a ", "", norm)
    # Keep WHAT, products, existence, cause and mechanism as separate contracts.
    aspects = (
        (r'(?:what is|who is) (.+)', 'what', 'definition'),
        (r'(?:tell me about|general overview of) (.+)', 'what', 'overview'),
        (r'what (?:do|does) (.+?) (?:produce|release)', 'what', 'products'),
        (r'why (?:do|does|did) (.+?) exist', 'why', 'existence'),
    ) if en else (
        (r'(?:co je|kto je) (.+)', 'what', 'definition'),
        (r'(?:povedz mi o|vseobecny prehlad o) (.+)', 'what', 'overview'),
        (r'co sa (?:zo|z) (.+?) (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'co (?:vytvara|uvolnuje) (.+)', 'what', 'products'),
        (r'co (.+?) (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'preco (?:existuje|existuju) (.+)', 'why', 'existence'),
        (r'preco (.+?) (?:existuje|existuju)', 'why', 'existence'),
    )
    contextual_aspects = (
        (r'what (?:do|does) (?:it|they|this|that) (?:produce|release)', 'what', 'products'),
        (r'why (?:do|does|did) (?:it|they|this|that) exist', 'why', 'existence'),
    ) if en else (
        (r'co (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'co sa (?:z nej|z neho|z toho|z nich) (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'preco (?:existuje|existuju)(?: (?:ona|on|ono|to|tie))?', 'why', 'existence'),
    )
    for pattern, kind, aspect in contextual_aspects:
        if re.fullmatch(pattern, norm):
            return {'topic': None, 'kind': kind, 'aspect': aspect}
    for pattern, kind, aspect in aspects:
        match = re.fullmatch(pattern, norm)
        if match:
            return {'topic': match[1], 'kind': kind, 'aspect': aspect}
    sk_formation = r"(?:vznika|vznikaju|vznikol|vznikla|vzniklo|vznikli)"
    patterns = (
        (r"why (?:do|does|did) (.+?) form", "why", "formation"),
        (r"how (?:do|does|did) (.+?) form", "how", "formation"),
        (r"what causes (?:the )?formation of (.+)", "why", "formation"),
    ) if en else (
        (rf"preco {sk_formation} (.+)", "why", "formation"),
        (rf"ako {sk_formation} (.+)", "how", "formation"),
        (r"co sposobuje vznik (.+)", "why", "formation"),
        (rf"preco (.+?) {sk_formation}", "why", "formation"),
        (rf"ako (.+?) {sk_formation}", "how", "formation"),
    )
    if en:
        reference = r"(?:do|does|did) (?:it|they|this|that|these|those) form"
        contextual = r"(why|how) " + reference
    else:
        pronoun = r"(?:to|ten|ta|ona|on|ono|ony|oni|tie)"
        contextual = rf"(preco|ako) (?:{pronoun} {sk_formation}|{sk_formation}(?: {pronoun})?)"
    match = re.fullmatch(contextual, norm)
    if match:
        return {"topic": None, "kind": "why" if match[1] in {"why", "preco"} else "how",
                "aspect": "formation"}
    generic_followup = (
        r"why(?: (?:do|does|did) (?:it|they|this|that) (?:happen|occur))?" if en else
        r"preco(?: sa (?:to|tak) (?:deje|stalo))?"
    )
    if re.fullmatch(generic_followup, norm):
        return {"topic": None, "kind": "why", "aspect": "general"}
    for pattern, kind, aspect in patterns:
        match = re.fullmatch(pattern, norm)
        if match:
            return {"topic": match[1], "kind": kind, "aspect": aspect}
    # Other WHY requests must not fall through to a definition lookup. Do not
    # guess the predicate: only an exact graph name supports generic causes.
    prefix = "why " if en else "preco "
    if norm.startswith(prefix):
        return {"topic": norm[len(prefix):], "kind": "why", "aspect": "general"}
    return None


# Attribute names are explicit contracts, not keywords searched in a summary.
ATTRIBUTES = {
    ('what', 'definition'): {'definition_brief', 'definition', 'zhrnutie', 'text'},
    ('what', 'overview'): {'zhrnutie', 'overview', 'definition', 'text'},
    ('what', 'products'): {'products', 'produces', 'produkty', 'vytvara'},
    ('why', 'existence'): {'existence_causes', 'priciny_existencie'},
    ("why", "formation"): {"formation_causes", "priciny_vzniku"},
    ("how", "formation"): {"formation", "formation_process", "vznik", "proces_vzniku"},
    ("why", "general"): {"cause", "causes", "reason", "pricina", "priciny"},
}
RELATIONS = {
    ('what', 'products'): {'vytvara', 'uvolnuje', 'produces', 'releases'},
    ('why', 'existence'): {'existuje v dosledku', 'exists because of'},
    ("why", "formation"): {"vznika v dosledku", "vznika pretoze", "is formed because of"},
    ("how", "formation"): {"vznika procesom", "forms through", "formation process"},
    ("why", "general"): {"ma pricinu", "is caused by", "caused by"},
}


def resolve_topic(topic, entities, edges, language):
    from runtime5.TECHNIC import _resolve

    matches = _resolve(topic, entities, edges, prefer_key=language == "EN")
    if language == "EN" and not matches:
        without_article = re.sub(r"^(?:a|an|the)\s+", "", topic)
        if without_article != topic:
            matches = _resolve(without_article, entities, edges, prefer_key=True)
            topic = without_article
    if not matches:
        from runtime5.TECHNIC import _attributes
        matches = sorted(key for key, record in entities.items()
                         if any(normalize(alias) == normalize(topic)
                                for alias in _attributes(record).get('aliases', [])
                                if isinstance(alias, str)))
    return matches


def answer_question(graph, question, language, *, context_entity=None):
    from runtime5.TECHNIC import _edges, _attributes, _provenance

    en = language == "EN"
    base = {"action": "QUESTION_ANSWER", "question": dict(question), "evidence": []}
    topic = question["topic"]
    entities = knowledge_view(graph, language)
    edges = _edges(graph)
    if topic is None:
        matches = [context_entity] if context_entity in entities else []
        if matches:
            base["question"]["topic"] = context_entity
    else:
        matches = resolve_topic(topic, entities, edges, language)
    if len(matches) != 1:
        if matches:
            message = ("Ambiguous name. Please specify: " if en else "Nejednoznačný názov. Spresni: ") + ", ".join(matches) + "."
        else:
            message = ("I cannot identify the topic and requested cause. Please specify the topic and what you want explained."
                       if en else "Neviem spoľahlivo určiť pojem a požadovanú príčinu. Spresni pojem a čo chceš vysvetliť.")
        return {**base, "status": "AMBIGUOUS" if matches else "NEEDS_CLARIFICATION", "message": "SIRIUS: " + message}
    entity = matches[0]
    attrs = _attributes(entities[entity])
    aspect = question["kind"], question["aspect"]
    evidence = []
    items = list(attrs.items())
    if aspect == ('what', 'definition'):
        preferred = next((k for k in ('definition_brief', 'definition', 'zhrnutie', 'text') if attrs.get(k)), None)
        items = [(k, v) for k, v in items if k == preferred]
    elif aspect == ('what', 'overview'):
        preferred = next((k for k in ('zhrnutie', 'overview', 'definition', 'text') if attrs.get(k)), None)
        items = [(k, v) for k, v in items if k == preferred]
    elif aspect == ('how', 'formation'):
        # A specific process record supersedes the older broad formation summary.
        # Combining both reintroduces the full report into a focused answer.
        preferred = next((k for k in ('formation_process', 'proces_vzniku', 'formation', 'vznik') if attrs.get(k)), None)
        items = [(k, v) for k, v in items if k == preferred]
    for key, value in items:
        if normalize(key) not in ATTRIBUTES.get(aspect, set()):
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            record = item if isinstance(item, dict) else {"text": item}
            text = record.get("text")
            if isinstance(text, str) and text.strip():
                provenance = _provenance(record, {})
                if provenance == {"origin": "neznámy"}:
                    provenance = _provenance({"source": entity}, entities)
                evidence.append({"text": text.strip(), "attribute": key, "provenance": provenance})
    for edge in edges:
        if (normalize(edge["source"]) == normalize(entity)
                and normalize(edge["relation"]).replace("_", " ") in RELATIONS.get(aspect, set())):
            evidence.append({"text": f"{edge['source']} — {edge['relation']} → {edge['target']}.",
                             "relation": dict(edge), "provenance": _provenance(edge, entities)})
    lines = []
    for item in evidence:
        sources = list(dict.fromkeys(item["provenance"].values()))
        sources = ["unknown source" if en and s == "neznámy" else s for s in sources]
        line = f"{item['text']} [{', '.join(sources)}]"
        if line not in lines:
            lines.append(line)
    if not lines:
        names = {'products': ('produkty alebo uvoľňované látky', 'products or released materials'),
                 'existence': ('príčiny existencie', 'causes of existence'),
                 'definition': ('definíciu', 'a definition'), 'overview': ('všeobecný prehľad', 'a general overview')}
        requested = names[question['aspect']][int(en)] if question['aspect'] in names else (("formation causes" if en else "príčiny vzniku") if aspect == ("why", "formation") else (
            ("formation process" if en else "priebeh vzniku") if aspect == ("how", "formation") else ("causes" if en else "príčiny"))
        )
        message = (f"For '{entity}' I have no separately stored evidence for: {requested}." if en else
                   f"Pre pojem „{entity}“ nemám samostatný uložený podklad pre: {requested}.")
    else:
        message = "\n".join(lines)
    return {**base, "status": "OK", "entity": entity, "evidence": evidence,
            "knowledge_gap": not bool(lines), "message": "SIRIUS: " + message,
            "response": "SIRIUS: " + message}
