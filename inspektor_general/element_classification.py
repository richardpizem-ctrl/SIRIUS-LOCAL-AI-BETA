"""Read-only chemical-element classification from the bundled IUPAC table."""
from contextlib import nullcontext
import re

from runtime5 import chemistry_reference
from . import auditor
from .explanation_contract import (
    PACK_CLASSIFICATION, TAXONOMY_CHAIN, Claim, Draft, Evidence, Request,
    definition_relation, key,
)
from .general import _result


_SOURCE = (("origin", "IUPAC"), ("title", "Periodic Table of Elements"),
           ("source_url", "https://iupac.org/what-we-do/periodic-table-of-elements/"))
_TARGET = {"SK": "chemický prvok", "EN": "chemical element"}
_SK_MEMBER = r"medzi (?:chemicke prvky|prvky periodickej tabulky)|k chemickym prvkom"
_SK_KIND = r"chemick(?:y prvok|ym prvkom)"
_EN_MEMBER = r"(?:among |(?:one of |in )the )chemical elements"
_EN_KIND = r"(?:(?:a|the) )?chemical element"
_EN_SUBJECT = r"(?:(?:a|an|the) )?(?P<term>.+?)"
_DIRECT = {
    "SK": (
        rf"(?P<verb>patri|patril|nepatri) (?P<term>.+?) (?:{_SK_MEMBER})",
        rf"(?P<verb>je|nie je) (?P<term>.+?) (?:{_SK_KIND})",
    ),
    "EN": (
        rf"(?P<verb>is|isn't|is not) {_EN_SUBJECT} (?:{_EN_KIND}|{_EN_MEMBER})",
        rf"(?P<verb>does|doesn't) {_EN_SUBJECT} belong (?:to the chemical elements|among (?:the )?chemical elements)",
    ),
}
_STATEMENT = {
    "SK": (
        rf"(?P<term>.+?) (?P<verb>patri|nepatri) (?:{_SK_MEMBER})",
        rf"(?P<term>.+?) (?P<verb>je|nie je) (?:{_SK_KIND})",
    ),
    "EN": (
        rf"{_EN_SUBJECT} (?P<verb>is not|isn't|is) (?:{_EN_KIND}|{_EN_MEMBER})",
        rf"{_EN_SUBJECT} (?P<verb>belongs|does not belong|doesn't belong) (?:to the chemical elements|among (?:the )?chemical elements)",
    ),
}
_NEG = {"nepatri", "nie je", "isn't", "is not", "doesn't", "does not belong", "doesn't belong"}
_TARGET_NAMES = {
    "SK": {"chemicky prvok", "chemicke prvky", "chemickym prvkom"},
    "EN": {"chemical element", "a chemical element", "chemical elements"},
}


def exact_element_name(term, language):
    """Match a periodic-table name only. Never infer identity from a symbol or typo."""
    term = key(term)
    if language == "EN":
        return chemistry_reference.element_name(term, english=True)
    row = chemistry_reference._elements().get(term)
    return row["nazov"] if row else None


def _parse(body, language, wrapped):
    if len(body) > 160:
        return None
    raw = body.strip().strip("\"'„“”«»")
    normalized = key(raw.rstrip("?! .").replace("’", "'"))
    patterns = _STATEMENT[language] if wrapped else (
        _DIRECT[language] + (_STATEMENT[language] if raw.endswith("?") else ()))
    for pattern in patterns:
        if match := re.fullmatch(pattern, normalized):
            term = match["term"]
            # The topic is a short name, not a clause, count or compound question.
            interrogative = {"co", "kto", "ktory", "ktora", "ktore", "aky", "aka", "ake",
                             "what", "who", "which", "how", "why", "where", "when"}
            if re.fullmatch(r"[\w -]{1,48}", term) and term.split()[0] not in interrogative:
                return term, match["verb"] in _NEG
    return None


def _negative(graph, language, entity, target):
    with getattr(graph, "write_lock", nullcontext()):
        for edge in getattr(graph, "relations", ()):
            if (not isinstance(edge, dict)
                    or not all(isinstance(edge.get(k), str) for k in ("source", "relation", "target"))
                    or edge.get("status") in {"pending", "proposed", "quarantined", "draft", "rejected"}
                    or not (edge.get("negated") is True or edge.get("polarity") == "negative")
                    or key(edge["source"]) != key(entity)):
                continue
            relation, value = edge["relation"], edge["target"]
            if ((definition_relation(relation, value, language) and key(relation) in {"je", "is"})
                    or (key(value) in _TARGET_NAMES[language]
                        and key(relation) in {"is_a", "is a type of", "is a kind of", "je druh", "taxonomy"})):
                return (Evidence("N1", language, entity, "relation", "is_a", target, (), True),)
    return ()


def reply(graph, language, body, *, wrapped=False):
    parsed = _parse(body, language, wrapped)
    if parsed is None:
        return None
    term, negated = parsed
    target = _TARGET[language]
    entity = exact_element_name(term, language)
    request = Request(language, entity or term, PACK_CLASSIFICATION, condition=target)
    evidence = ()
    if entity is None:
        verdict = auditor.Verdict("gap", reasons=("missing_periodic_table_entry",))
    else:
        from sirius_paths import DATA_ROOT
        try:
            denied = auditor.read_anti_graph(DATA_ROOT / "anti_graph.json")
        except (OSError, ValueError):
            denied = None
        if denied is None:
            verdict = auditor.Verdict("rejected", reasons=("anti_graph_unavailable",))
        else:
            denials = denied | {
                (lang, subject, predicate, key(target))
                for lang, subject, predicate, value in denied
                if lang == language and predicate == "taxonomy" and value in _TARGET_NAMES[language]
            }
            evidence = (Evidence("E1", language, entity, "relation", "is_a", target, _SOURCE),
                        *_negative(graph, language, entity, target))
            claim = Claim(TAXONOMY_CHAIN, entity, "taxonomy", target, ("E1",))
            verdict = auditor.inspect(request, evidence, Draft(request, (claim,)), denials)
    _, trace = _result(request, evidence, verdict.claims, verdict.status, 0, verdict.reasons)
    en = language == "EN"
    if verdict.status == "audited":
        disposition = "contradicted" if negated else "supported"
        lead = ("No. " if negated else "Yes. ") if en else ("Nie. " if negated else "Áno. ")
        message = lead + (f"{entity.capitalize()} is a chemical element listed in the local periodic table."
                          if en else f"{entity.capitalize()} je chemický prvok uvedený v miestnej periodickej tabuľke.")
    else:
        disposition = "unknown"
        message = ("I cannot verify that classification from the local periodic table."
                   if en else "Toto zaradenie neviem potvrdiť z miestnej periodickej tabuľky.")
    result = {"entity": request.entity, "status": "OK", "message": message, "response": message,
              "audit_trace": trace, "evidence": trace["evidence"], "knowledge_gap": disposition == "unknown",
              "inspektor": {"intent": "FACT_CHECK" if wrapped else "ELEMENT_CLASSIFICATION_CHECK",
                            "language": language}}
    if wrapped:
        result["claim_verdict"] = disposition
    return result
