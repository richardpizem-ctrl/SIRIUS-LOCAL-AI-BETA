"""Read-only question routing; names and question intent are separate.

Only explicitly labelled causes/mechanisms are evidence. Definitions and
associations must never stand in for an explanation of a different question.
"""
import re
import unicodedata


def normalize(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                           if not unicodedata.combining(c)).split()).rstrip("?!. ")


def parse_question(text, language):
    """Return the supported aspect without discarding the question's predicate."""
    norm = normalize(text)
    en = language == "EN"
    patterns = (
        (r"why (?:do|does) (.+?) form", "why", "formation"),
        (r"how (?:do|does) (.+?) form", "how", "formation"),
        (r"what causes (?:the )?formation of (.+)", "why", "formation"),
    ) if en else (
        (r"preco (?:vznika|vznikaju) (.+)", "why", "formation"),
        (r"ako (?:vznika|vznikaju) (.+)", "how", "formation"),
        (r"co sposobuje vznik (.+)", "why", "formation"),
    )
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
    ("why", "formation"): {"formation_causes", "priciny_vzniku"},
    ("how", "formation"): {"formation", "formation_process", "vznik", "proces_vzniku"},
    ("why", "general"): {"cause", "causes", "reason", "pricina", "priciny"},
}
RELATIONS = {
    ("why", "formation"): {"vznika v dosledku", "vznika pretoze", "is formed because of"},
    ("how", "formation"): {"vznika procesom", "forms through", "formation process"},
    ("why", "general"): {"ma pricinu", "is caused by", "caused by"},
}


def answer_question(graph, question, language):
    from runtime5.TECHNIC import _resolve, _edges, _attributes, _provenance

    en = language == "EN"
    entities = graph.entities
    edges = _edges(graph)
    matches = _resolve(question["topic"], entities, edges, prefer_key=en)
    if en and not matches:
        without_article = re.sub(r"^(?:a|an|the)\s+", "", question["topic"])
        matches = _resolve(without_article, entities, edges, prefer_key=True)
    base = {"action": "QUESTION_ANSWER", "question": dict(question), "evidence": []}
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
    for key, value in attrs.items():
        if normalize(key) not in ATTRIBUTES.get(aspect, set()):
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            if isinstance(item, str) and item.strip():
                evidence.append({"text": item.strip(), "attribute": key,
                                 "provenance": _provenance({"source": entity}, entities)})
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
        requested = ("formation causes" if en else "príčiny vzniku") if aspect == ("why", "formation") else (
            ("formation process" if en else "priebeh vzniku") if aspect == ("how", "formation") else ("causes" if en else "príčiny"))
        message = (f"For '{entity}' I have no separately stored evidence for: {requested}." if en else
                   f"Pre pojem „{entity}“ nemám samostatný uložený podklad pre: {requested}.")
    else:
        message = "\n".join(lines)
    return {**base, "status": "OK", "entity": entity, "evidence": evidence,
            "knowledge_gap": not bool(lines), "message": "SIRIUS: " + message,
            "response": "SIRIUS: " + message}
