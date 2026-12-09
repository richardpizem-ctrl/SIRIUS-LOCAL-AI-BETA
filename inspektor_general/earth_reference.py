"""Read-only, source-backed Earth definition and order from the Sun."""
from contextlib import nullcontext
import re

from .explanation_contract import Evidence, Request, key
from .general import _result, run


SOURCE = (
    ("origin", "NASA Science"),
    ("title", "Facts About Earth"),
    ("source_url", "https://science.nasa.gov/earth/facts/"),
)
LANGUAGE = {
    "SK": {
        "definition": "Zem je kamenná planéta Slnečnej sústavy, na ktorej žijeme.",
        "order": "Zem je tretia planéta od Slnka.",
        "clarify": "Myslíš planétu Zem alebo pôdu? Skús „Čo je planéta Zem?“ alebo „Čo je pôda?“.",
        "conflict": "V lokálnom grafe je aj starší rozporný údaj bez doloženého zdroja, ktorý som nepoužil",
        "blocked": "Poradie Zeme od Slnka neviem potvrdiť: podklady si odporujú",
        "gap": "Nemám bezpečne použiteľný podklad na odpoveď o Zemi.",
    },
    "EN": {
        "definition": "Earth is the rocky planet in the Solar System that we live on.",
        "order": "Earth is the third planet from the Sun.",
        "clarify": "Do you mean the planet Earth or soil? Try “What is planet Earth?” or “What is soil?”.",
        "conflict": "The local graph also contains an older conflicting record without a documented source, which I did not use",
        "blocked": "I cannot confirm Earth's order from the Sun: the evidence conflicts",
        "gap": "I do not have evidence I can safely use to answer about Earth.",
    },
}

_SK_SUBJECT = r"(?:planeta )?zem"
_EN_SUBJECT = r"(?:the )?(?:planet )?earth"
_ORDER = {
    "SK": re.compile(
        rf"(?:(?:ktora|kolkata|kolka|aka) planeta (?:od slnka je {_SK_SUBJECT}|je {_SK_SUBJECT} od slnka)"
        rf"|(?:ake|ktore) poradie ma (?:planeta )?zem od slnka"
        rf"|(?:na kolkatom|na ktorom) mieste od slnka je {_SK_SUBJECT})"
    ),
    "EN": re.compile(
        rf"(?:(?:what|which) (?:number )?planet (?:from the sun is {_EN_SUBJECT}|is {_EN_SUBJECT} from the sun)"
        rf"|what (?:is the position of {_EN_SUBJECT}|position does {_EN_SUBJECT} occupy) (?:from the sun|in order from the sun))"
    ),
}
_DEFINITION = {
    "SK": re.compile(r"(?:čo|co)\s+je\s+(?P<term>(?:plan[eé]ta\s+)?zem)", re.I),
    "EN": re.compile(r"what\s+is\s+(?P<term>(?:the\s+)?(?:planet\s+)?earth)", re.I),
}

_OLD_ORDER = re.compile(
    r"(?:(?:not|nie) )?(?P<rank>prv\w*|druh\w*|tret\w*|stvrt\w*|piat\w*|siest\w*|siedm\w*|osm\w*"
    r"|first|second|third|fourth|fifth|sixth|seventh|eighth|[1-8](?:st|nd|rd|th|\.)?)"
    r" plan(?:eta|etou|et)(?: (?:(?:from the sun|od slnka|slnka|slnecnej sustavy|in the solar system)))?"
)
_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}


def _query(body, language):
    clean = body.strip().rstrip("?.! ").strip()
    if _ORDER[language].fullmatch(key(clean)):
        return "order"
    match = _DEFINITION[language].fullmatch(clean)
    if not match:
        return None
    term = match["term"]
    explicit = " " in term and key(term).startswith(("planet", "the planet"))
    proper = term == ("Earth" if language == "EN" else "Zem")
    return "definition" if explicit or proper else "clarify"


def _conflicts(graph, language):
    """Match only known ordinal assertions, not arbitrary mentions of planets."""
    from runtime5.TECHNIC import _edges

    labels = {"SK": {"zem", "planeta zem"}, "EN": {"earth", "planet earth", "the earth"}}
    conflict = {}
    with getattr(graph, "write_lock", nullcontext()):
        for edge in _edges(graph):
            if (key(edge["source"]) not in labels[language]
                    or key(edge["relation"]) not in {"je", "is", "is_a", "nie je", "is not"}
                    or edge.get("status") in _INACTIVE):
                continue
            value = key(edge["target"]).removeprefix("the ")
            match = _OLD_ORDER.fullmatch(value)
            if not match:
                continue
            third = match["rank"].startswith("tret") or match["rank"] in {"third", "3", "3rd", "3."}
            negated = (edge.get("negated") is True or edge.get("polarity") == "negative"
                       or key(edge["relation"]) in {"nie je", "is not"} or value.startswith(("not ", "nie ")))
            if third != negated:
                continue
            provenance = edge.get("provenance")
            provenance = provenance if isinstance(provenance, dict) else {}
            documented = any(isinstance(c, str) and c.startswith("https://")
                             for c in (edge.get("source_url"), edge.get("envoy_source_url"),
                                       provenance.get("source_url"), provenance.get("envoy_source_url")))
            record = (edge["target"], negated)
            conflict[record] = conflict.get(record, False) or documented
    return conflict


def reply(graph, language, body, *, wrapped=False):
    """Match only Earth definition/order; do not capture soil or unrelated facts."""
    if wrapped or not isinstance(body, str) or len(body) > 160:
        return None
    query = _query(body, language)
    if not query:
        return None
    details = LANGUAGE[language]
    subject = "Earth" if language == "EN" else "Zem"
    if query == "clarify":
        message = details["clarify"]
        return {"entity": subject, "status": "AMBIGUOUS", "message": message, "response": message,
                "inspektor": {"intent": "EARTH_CLARIFICATION", "language": language}}

    predicate = "definition" if query == "definition" else "planet_order_from_sun"
    aspect = ("what", "definition") if query == "definition" else ("what", predicate)
    request = Request(language, subject, aspect)
    evidence = Evidence("E1", language, subject, "attribute", predicate, details[query], SOURCE)
    lines, trace = run(request, (evidence,), attribute_keys={predicate})
    output = "\n".join(lines)
    if query == "order":
        conflicts = _conflicts(graph, language)
        if conflicts:
            dismiss = any(conflicts.values())
            # Keep raw graph text out of the panel message; titles can be user data.
            facts = [{"value": value, "negated": negative, "documented": documented}
                     for (value, negative), documented in sorted(conflicts.items())]
            if dismiss:
                _, trace = _result(request, (evidence,), (), "rejected", 0, ("contradictory_evidence",))
                output = details["blocked"] + "."
            elif trace["verdict"] == "audited":
                output = f"{output}\n{details['conflict']}."
            trace["conflicting_local_records"] = facts
    if trace["verdict"] != "audited" and output != details["blocked"] + ".":
        output = details["gap"]
    return {"entity": subject, "status": "OK", "message": output, "response": output, "audit_trace": trace,
            "evidence": trace["evidence"], "knowledge_gap": trace["verdict"] != "audited",
            "inspektor": {"intent": "EARTH_ORDER" if query == "order" else "EARTH_DEFINITION", "language": language}}
