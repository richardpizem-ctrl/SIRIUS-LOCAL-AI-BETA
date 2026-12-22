"""Read-only checks of bounded claims against audited local evidence."""
from decimal import Decimal
import re

from . import question_types as types
from .explanation_contract import Request, key
from .general import _result
from .question_answering import answer_question
from .topic_resolution import exact

_QUOTES = '"“”„«»'
_PREFIX = re.compile(r"(?:je (?:to )?pravda\b|is it true\b)", re.I)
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


def _compare(matches, negated):
    return "supported" if matches != negated else "contradicted"



# Earth-specific ordinal claims use the same NASA-backed audited reference as
# "which planet" questions, never legacy text matching or arbitrary graph rank.
_RANKS = {
    "SK": {"prva":1,"druha":2,"tretia":3,"stvrta":4,"piata":5,"siesta":6,"siedma":7,"osma":8,
           "prvou":1,"druhou":2,"tretou":3,"stvrtou":4,"piatou":5,"siestou":6,"siedmou":7,"osmou":8},
    "EN": {"first":1,"second":2,"third":3,"fourth":4,"fifth":5,"sixth":6,"seventh":7,"eighth":8},
}
def _earth(graph,lang,body,direct):
    from .earth_reference import reply, LANGUAGE
    from .direct_fact import clean
    text=key(clean(body))
    if lang=="SK":
        subj=r"(?:planeta )?zem"
        rank=r"(?P<rank>[a-z]+|[1-8]\.?) planet(?:a|ou) (?:od slnka|slnecnej sustavy)"
        pat=rf"(?P<verb>je|nie je) {subj} {rank}" if direct else rf"{subj} (?P<verb>je|nie je) {rank}"
        match=re.fullmatch(pat,text)
        negative=bool(match and match["verb"]=="nie je")
    else:
        subj=r"(?:the )?(?:planet )?earth"
        rank=r"(?:the )?(?P<rank>[a-z]+|[1-8](?:st|nd|rd|th)?) planet (?:from the sun|in the solar system)"
        pat=rf"(?P<verb>is|isn't) {subj} (?P<not>not )?{rank}" if direct else rf"{subj} (?P<verb>is|isn't) (?P<not>not )?{rank}"
        match=re.fullmatch(pat,text)
        if match and match["verb"]=="isn't" and match["not"]:
            return "unknown",{}
        negative=bool(match and (match["verb"]=="isn't" or match["not"]))
    if not match:
        return None
    item=match["rank"]
    number=_RANKS[lang].get(item)
    if number is None and re.fullmatch(r"[1-8](?:[.]|st|nd|rd|th)?",item):
        number=int(item[0])
    if number is None:
        return "unknown",{}
    # The query is internal and does not go through the legacy router.
    result=reply(graph,lang,"Which planet from the Sun is Earth?" if lang=="EN" else "Ktorá planéta od Slnka je Zem?")
    trace=result.get("audit_trace",{})
    if trace.get("verdict")!="audited":
        return ("conflict" if "contradictory_evidence" in trace.get("gaps",[]) else "unknown"),result
    if not _usable(result):
        return "unknown",result
    result["reference_note"]=LANGUAGE[lang]["conflict"]+"."
    values=set()
    declared=re.compile(rf"{subj} (?:je|is) {rank}")
    for c in trace["claims"]:
        ref=declared.fullmatch(key(c["value"]).rstrip("."))
        if ref and ref["rank"] in _RANKS[lang]:
            values.add(_RANKS[lang][ref["rank"]])
    if len(values)!=1:
        return "unknown",result
    return _compare(number==values.pop(),negative),result

_COUNT_CLAIM = {
    "SK": re.compile(r"(?P<topic>.+?)\s+(?P<verb>má|ma|nemá|nema|majú|maju|nemajú|nemaju)\s+(?P<number>[0-9]{1,6})\s+(?P<unit>nôh|noh|kolies|sedadiel)",re.I),
    "EN": re.compile(r"(?P<topic>.+?)\s+(?P<verb>has|have|does not have|do not have)\s+(?P<number>[0-9]{1,6})\s+(?P<unit>legs|wheels|seats)",re.I),
}
def _count_claim(graph,lang,body):
    match=_COUNT_CLAIM[lang].fullmatch(body)
    if not match:
        return None
    from .topic_resolution import surface
    aspect={"noh":"leg_count","kolies":"wheel_count","sedadiel":"seat_count",
            "legs":"leg_count","wheels":"wheel_count","seats":"seat_count"}[key(match["unit"])]
    result=_query(graph,lang,surface(match["topic"],lang),("what",aspect))
    if not _usable(result):
        return "unknown",result
    claims=result["audit_trace"]["claims"]
    # A typical or otherwise scoped property is not an exact universal count.
    if any(c["predicate"]==types.TYPICAL_ROAD_WHEEL_COUNT for c in claims):
        return "unknown",result
    values={types.count_value(c["value"]) for c in claims}
    if len(values)!=1 or None in values:
        return "conflict",result
    negative=key(match["verb"]).startswith(("ne","do"))
    return _compare(str(int(match["number"]))==values.pop(),negative),result

def _direct_reference(graph,lang,body):
    """Reuse the existing independent audited checks for direct question inversions."""
    from .direct_fact import candidates
    parsed=[]
    for a,f,b,neg in candidates(body,lang,direct=True):
        if f=="possession":
            v=("does not have" if neg else "has") if lang=="EN" else ("nemá" if neg else "má")
            statement=f"{a} {v} {b}"
            if re.fullmatch(_ELEMENT.pattern,statement,re.I):
                parsed.append((_element,statement))
            elif _COUNT_CLAIM[lang].fullmatch(statement):
                parsed.append((_count_claim,statement))
        if f=="component":
            v=("does not contain" if neg else "contains") if lang=="EN" else ("neobsahuje" if neg else "obsahuje")
            statement=f"{a} {v} {b}"
            if _DRY[lang].fullmatch(statement):
                parsed.append((_dry_air,statement))
    if len(parsed)==1:
        fn,statement=parsed[0]
        return fn(graph,lang,statement)
    return None


def check(graph, lang, body, *, direct=False):
    """Compare only audited facts; abstain for out-of-scope formulations."""
    from .direct_fact import verify
    try:
        evaluated = None if len(body) > 240 else (_earth(graph,lang,body,direct)
            or (_direct_reference(graph,lang,body) if direct else (_dry_air(graph,lang,body) or _element(graph,lang,body) or _count_claim(graph,lang,body)))
            or verify(graph,lang,body,direct=direct))
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        evaluated = None
    disposition, result = evaluated or ("unknown", {})
    trace = result.get("audit_trace")
    if disposition=="unknown" and trace and "contradictory_evidence" in trace.get("gaps",[]):
        disposition="conflict"
    prior_trace=trace
    if not trace or (disposition in {"unknown", "conflict"} and trace["verdict"] == "audited"):
        _, trace = _result(Request(lang, result.get("entity") or ("claim" if lang == "EN" else "tvrdenie"),
                                    ("check", "claim")), (), (), "rejected" if disposition == "conflict" else "gap",
                           0, ("contradictory_evidence" if disposition == "conflict" else "missing_evidence",))
    if disposition=="conflict" and prior_trace and prior_trace.get("evidence") and not trace.get("conflict_evidence"):
        trace["conflict_evidence"]=prior_trace["evidence"]
    en = lang == "EN"
    messages = {
        "supported": ("Áno, tvrdenie má oporu v mojich podkladoch.", "Yes, my local evidence supports that claim."),
        "contradicted": ("Nie, tvrdenie je v rozpore s mojím podkladom.", "No, my local evidence contradicts that claim."),
        "unknown": ("Toto tvrdenie neviem potvrdiť ani vyvrátiť z dostupných podkladov.",
                    "I cannot confirm or refute that claim from the available evidence."),
        "conflict": ("K tomuto tvrdeniu mám rozporné podklady. Nevyberiem jednu odpoveď.",
                     "My evidence conflicts on that claim, so I cannot choose a verdict."),
    }
    message = "SIRIUS: " + (result.get("message_hint") if disposition=="unknown" and result.get("message_hint") else messages[disposition][int(en)])
    if disposition in {"supported", "contradicted"}:
        items = trace["evidence"]
        if items:
            message += "\n" + "\n".join(dict.fromkeys(item["text"] for item in items))
        if result.get("reference_note") and trace.get("conflicting_local_records"):
            message += "\n" + result["reference_note"]
    return {"status": result.get("status_override", "NOT_FOUND" if direct and disposition in {"unknown","conflict"} else "OK"), "entity": result.get("entity"), "claim_verdict": disposition,
            "audit_trace": trace, "evidence": trace["evidence"],
            "knowledge_gap": disposition in {"unknown", "conflict"}, "message": message, "response": message,
            **{k:result[k] for k in ("fact_question_family","fact_question_negated") if k in result},
            "inspektor": {"intent": "FACT_CHECK", "language": lang}}
