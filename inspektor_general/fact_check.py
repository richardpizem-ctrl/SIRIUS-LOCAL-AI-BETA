"""Read-only checks of bounded claims against audited local evidence."""
from decimal import Decimal
import re

from . import question_types as types
from .explanation_contract import Request, key
from .general import _result
from .question_answering import answer_question
from .topic_resolution import exact

_QUOTES = '"“”„«»'
_PREFIX = re.compile(r"(?:je pravda\b|is it true\b)", re.I)
_COMPLEMENT = re.compile(r"^\s*,?\s*(?:že|ze|that)\b\s*", re.I)
_NUM = r"[0-9]{1,3}(?:[.,][0-9]{1,4})?"
_ELEMENT = re.compile(
    r"(?P<topic>.+?)\s+(?P<verb>má|ma|nemá|nema|has|does not have)\s+"
    r"(?:(?:protónové číslo|protonove cislo|(?:the )?atomic number)\s+(?P<number>[0-9]{1,3})"
    r"|(?P<count>[0-9]{1,3})\s+(?:protónov|protonov|protóny|protony|protón|proton|protons)"
    r"|(?:chemickú značku|chemicku znacku|značku|znacku|(?:the )?(?:chemical )?symbol)\s+(?P<symbol>[A-Z][a-z]{0,2}))")
_DRY = {
    "SK": re.compile(rf"such[ýy] vzduch (?P<verb>obsahuje|neobsahuje) (?P<approx>pribli[žz]ne |asi |cca )?"
                     rf"(?P<number>{_NUM})\s*%\s*(?:objemu )?(?P<species>dus[íi]ka|kysl[íi]ka|arg[óo]nu)", re.I),
    "EN": re.compile(rf"dry air (?P<verb>contains|does not contain) (?P<approx>about |approximately |roughly )?"
                     rf"(?P<number>{_NUM})\s*%\s*(?:by volume (?:of )?|of )?"
                     r"(?P<species>nitrogen|oxygen|argon)(?: by volume)?", re.I),
}
# Parse only an explicit dry-air, volume-qualified sentence in the audited
# composition field. No numbers from definitions, unrelated gas or mass data.
_DRY_EVIDENCE = {
    "SK": re.compile(rf"v suchom vzduchu tvori priblizne ({_NUM})\s*% objemu dusik,\s*"
                     rf"({_NUM})\s*% kyslik a necele ({_NUM})\s*% argon"),
    "EN": re.compile(rf"by volume, dry air is about ({_NUM})\s*% nitrogen,\s*"
                     rf"({_NUM})\s*% oxygen, and just under ({_NUM})\s*% argon"),
}
_SPECIES = {"dusika": 1, "nitrogen": 1, "kyslika": 2, "oxygen": 2, "argonu": 3, "argon": 3}
_NEGATIVE = {"nema", "neobsahuje", "does not have", "does not contain"}


def extract(text):
    """Distinguish an unsupported claim (empty string) from unrelated input."""
    clean = text.strip().strip(_QUOTES).strip()
    match = _PREFIX.match(clean)
    if match is None:
        return None
    tail = clean[match.end():]
    complement = _COMPLEMENT.match(tail)
    if not complement:
        return ""
    return tail[complement.end():].strip().rstrip("?!. ").strip().strip(_QUOTES).strip()


def _query(graph, lang, topic, aspect, **extra):
    return answer_question(graph, {"topic": topic, "kind": aspect[0], "aspect": aspect[1], **extra},
                           lang, raw_text=topic)


def _usable(result):
    trace = result.get("audit_trace", {})
    return trace.get("verdict") == "audited" and not trace.get("retries") and bool(trace.get("claims"))


def _element(graph, lang, body):
    # Match keywords case-insensitively without folding the element symbol.
    match = re.fullmatch(_ELEMENT.pattern, body, re.I)
    if not match:
        return None
    topic, verb, number, count, symbol = match.groups()
    if (key(verb) in {"has", "does not have"}) != (lang == "EN"):
        return "unknown", {}
    if symbol and not re.fullmatch(r"[A-Z][a-z]{0,2}", symbol):
        return "unknown", {}
    aspect = types.SYMBOL if symbol else types.ATOMIC_NUMBER
    result = _query(graph, lang, topic, aspect)
    if not _usable(result):
        return "unknown", result
    stored = {claim["value"] for claim in result["audit_trace"]["claims"]}
    if len(stored) != 1:
        return "conflict", result
    asked = symbol or str(int(number or count))
    return _compare(asked == next(iter(stored)), key(verb) in _NEGATIVE), result


def _number(text):
    return Decimal(text.replace(",", "."))


def _dry_air(graph, lang, body):
    match = _DRY[lang].fullmatch(body)
    if not match:
        return None
    asked = _number(match["number"])
    if not 0 <= asked <= 100:
        return "unknown", {}
    species = _SPECIES[key(match["species"])]
    result = _query(graph, lang, "air" if lang == "EN" else "vzduch", types.INGREDIENTS)
    if not _usable(result):
        return "unknown", result
    values = set()
    for claim in result["audit_trace"]["claims"]:
        if claim["predicate"] != "composition":
            if "%" in claim["value"]:
                return "unknown", result
            continue
        lead = re.split(r"\.(?:\s|$)", key(claim["value"]), maxsplit=1)[0].strip()
        match_value = _DRY_EVIDENCE[lang].fullmatch(lead)
        if match_value:
            values.add(_number(match_value[species]))
        else:
            # Do not silently ignore competing composition evidence.
            return "unknown", result
    if len(values) > 1:
        return "conflict", result
    if not values:
        return "unknown", result
    nominal = values.pop()
    delta = abs(asked - nominal)
    if species == 3:
        # "Just under" is an upper bound, not an equality or a rounded point.
        return (_compare(False, key(match["verb"]) in _NEGATIVE), result) if asked > nominal + 1 else ("unknown", result)
    if match["approx"] and delta == 0:
        return _compare(True, key(match["verb"]) in _NEGATIVE), result
    if delta > (5 if match["approx"] else 1):
        return _compare(False, key(match["verb"]) in _NEGATIVE), result
    return "unknown", result


def _use_link(graph, lang, body):
    from runtime5.use_link_learning import parse_use_link
    from runtime5.TECHNIC import _edges
    from .question_answering import _collect_evidence, knowledge_view
    from .topic_resolution import build_resolution, check_topic, has_alias_edge, spelling_equivalent, surface
    from .general import run

    if lang == "SK":
        positive, changes = re.subn(r"\bne(pou[žz][íi]va(?:j[úu])?)\b", r"\1", body, flags=re.I)
    else:
        positive, changes = re.subn(r"\bdoes not use\b|\bdo not use\b", " uses ", body, flags=re.I)
    parsed = parse_use_link(positive)
    if not parsed or parsed[0] != lang or changes > 1:
        return None
    _, source, target = parsed
    entities, edges = knowledge_view(graph, lang), _edges(graph)
    def endpoint(term, *, inflect=False):
        if has_alias_edge(term, edges, lang):
            return None
        found = [name for name in entities if spelling_equivalent(term, name)]
        route = "name"
        if not found and inflect and lang == "SK" and term.endswith("u"):
            # Never infer a different diacritic or trim the noun to a stem.
            found = [name for name in entities if spelling_equivalent(term[:-1] + "a", name)]
            route = "inflection"
        if len(found) != 1 or has_alias_edge(found[0], edges, lang):
            return None
        name = found[0]
        if check_topic(Request(lang, name, types.USERS_OF, build_resolution(term, name, lang, route=route))):
            return None
        from runtime5.TECHNIC import _attributes
        if _attributes(entities[name]).get("type") == "alias":
            return None
        return name, route

    left, right = endpoint(source), endpoint(target, inflect=True)
    if not left or not right:
        return "unknown", {}
    actor, tool = left[0], right[0]
    request = Request(lang, tool, types.USERS_OF, build_resolution(surface(target, lang), tool, lang, route=right[1]))
    evidence = tuple(item for item in _collect_evidence(request, entities, edges) if item.subject == actor)
    if not evidence:
        return "unknown", {}
    if any(item.negative for item in evidence):
        return ("conflict" if any(not item.negative for item in evidence) else "unknown"), {}
    _, trace = run(request, evidence, relation_keys=types.RELATION_KEYS[types.USERS_OF])
    result = {"entity": tool, "evidence": trace["evidence"], "audit_trace": trace}
    return (_compare(True, bool(changes)), result) if _usable(result) else ("unknown", result)


def _compare(matches, negated):
    return "supported" if matches != negated else "contradicted"


def check(graph, lang, body):
    """Compare only audited facts; abstain for out-of-scope formulations."""
    try:
        evaluated = None if len(body) > 240 else (
            _dry_air(graph, lang, body) or _element(graph, lang, body) or _use_link(graph, lang, body))
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        evaluated = None
    disposition, result = evaluated or ("unknown", {})
    trace = result.get("audit_trace")
    if not trace or (disposition in {"unknown", "conflict"} and trace["verdict"] == "audited"):
        _, trace = _result(Request(lang, result.get("entity") or ("claim" if lang == "EN" else "tvrdenie"),
                                    ("check", "claim")), (), (), "rejected" if disposition == "conflict" else "gap",
                           0, ("contradictory_evidence" if disposition == "conflict" else "missing_evidence",))
    en = lang == "EN"
    messages = {
        "supported": ("Áno, tvrdenie má oporu v mojich podkladoch.", "Yes, my local evidence supports that claim."),
        "contradicted": ("Nie, tvrdenie je v rozpore s mojím podkladom.", "No, my local evidence contradicts that claim."),
        "unknown": ("Toto tvrdenie neviem potvrdiť ani vyvrátiť z dostupných podkladov.",
                    "I cannot confirm or refute that claim from the available evidence."),
        "conflict": ("K tomuto tvrdeniu mám rozporné podklady. Nevyberiem jednu odpoveď.",
                     "My evidence conflicts on that claim, so I cannot choose a verdict."),
    }
    message = "SIRIUS: " + messages[disposition][int(en)]
    if disposition in {"supported", "contradicted"}:
        items = trace["evidence"]
        if items:
            message += "\n" + "\n".join(dict.fromkeys(item["text"] for item in items))
    return {"status": "OK", "entity": result.get("entity"), "claim_verdict": disposition,
            "audit_trace": trace, "evidence": trace["evidence"],
            "knowledge_gap": disposition in {"unknown", "conflict"}, "message": message, "response": message,
            "inspektor": {"intent": "FACT_CHECK", "language": lang}}
