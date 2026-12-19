"""Scoped, read-only cuisine membership from a locally saved article lead."""
from contextlib import nullcontext
import re
from urllib.parse import unquote, urlsplit

from runtime5.TECHNIC import _attributes
from runtime5.envoy_aspects import exact_source
from runtime5.envoy_normalizer_5 import article_lead

from . import auditor
from .explanation_contract import Claim, Evidence, Request, key
from .general import _result


_RULE = "sourced_cuisine_membership"
_REL = "part_of_cuisine"
_ASPECT = ("check", "cuisine_membership")
_SK = re.compile(r"(patri|patria|nepatri|nepatria) (.{2,80}) do ([a-z ]{2,55}) kuchyne")
_SK_STATEMENT = re.compile(r"(.{2,80}) (patri|patria|nepatri|nepatria) do ([a-z ]{2,55}) kuchyne")
_EN = re.compile(r"(?:do|does) (.{2,80}) (belong to|not belong to) (?:the )?([a-z ]{2,55}) cuisine")
_EN_IS = re.compile(r"(?:is|are) (.{2,80}?) (part of|not part of|a dish in) (?:the )?([a-z ]{2,55}) cuisine")
_EN_STATEMENT = re.compile(r"(.{2,80}?) (belongs? to|(?:is|are) (?:not )?part of) (?:the )?([a-z ]{2,55}) cuisine")
_SENTENCE = re.compile(r"[^.!?]+[.!?](?=\s|$)")
_STATUS = {"pending", "proposed", "quarantined", "draft", "rejected"}


def _parse(body, language, wrapped):
    if not wrapped and not body.strip().endswith("?"):
        return None
    if not 0 < len(body) <= 200:
        return None
    norm = key(body.strip().rstrip("?.! "))
    if language == "SK":
        match = (_SK_STATEMENT if wrapped else _SK).fullmatch(norm)
        if not match:
            return None
        a, b, country = match.groups()
        dish, verb = (a, b) if wrapped else (b, a)
        if not country.endswith("ej"):
            return None
        negated = verb.startswith("ne")
        stem = country[:-2]
    else:
        match = (_EN_STATEMENT if wrapped else _EN).fullmatch(norm)
        if not wrapped and match is None:
            match = _EN_IS.fullmatch(norm)
        if not match:
            return None
        dish, verb, stem = match.groups()
        dish = re.sub(r"^(?:an?|the) ", "", dish)
        negated = "not " in verb
    if (re.fullmatch(r"[a-z]+(?:[- ][a-z]+){0,7}", dish) is None
            or dish in {"it", "they", "this", "that", "to", "tie", "ono"}):
        return None
    return dish, stem, negated


def _tagged(sentence, dish, stem, language):
    """Match complete statements, never a keyword co-occurrence or fragment."""
    norm = key(sentence.strip().removesuffix("."))
    d, region = re.escape(dish), re.escape(stem)
    if language == "SK":
        patterns = (
            (True, rf"jedn(?:ym|ou) z(?:o)? {region}ych narodnych jedal (?:je|su) {d}(?:, (?:pri ktor(?:ych|om)|ktore) .+)?"),
            (True, rf"{d} (?:je|su) (?:jedn(?:ym|ou) z(?:o)? {region}ych narodnych jedal|{region}e narodne jedlo)"),
            (True, rf"{d} (?:patri|patria) do {region}ej kuchyne"),
            (False, rf"{d} (?:nepatri|nepatria) do {region}ej kuchyne"),
        )
    else:
        patterns = (
            (True, rf"{d} (?:is|are) (?:a|one of the) {region} national dishes?"),
            (True, rf"(?:one of the|a) {region} national dishes? (?:is|are) {d}"),
            (True, rf"{d} (?:belongs? to|(?:is|are) part of) (?:the )?{region} cuisine"),
            (False, rf"{d} (?:does not belong to|do not belong to|(?:is|are) not part of) (?:the )?{region} cuisine"),
        )
    if not sentence.endswith("."):
        return None
    return next((positive for positive, pattern in patterns if re.fullmatch(pattern, norm)), None)


def _article_source(source, article, language):
    if not exact_source(source, article, language):
        return False
    # Canonical article path or stable page id, never a differently named page.
    parts = urlsplit(source["source_url"])
    if parts.path == "/w/index.php":
        return re.fullmatch(r"curid=[1-9][0-9]*", parts.query) is not None
    title = unquote(parts.path[len("/wiki/"):]).replace("_", " ")
    return title.casefold() == article.casefold() and not parts.query and not parts.fragment


def _evidence(graph, language, dish, stem, article_key):
    with getattr(graph, "write_lock", nullcontext()):
        entries = [(name, dict(_attributes(row))) for name, row in graph.entities.items()
                   if isinstance(name, str) and key(name) == article_key]
    result = []
    for name, attrs in entries:
        source, summary = attrs.get("zhrnutie_provenance"), attrs.get("zhrnutie")
        if (not isinstance(summary, str) or len(summary) > 4000
                or attrs.get("stav") != "obohatené_cez_envoy" or not _article_source(source, name, language)
                or source.get("status") in _STATUS or source.get("negated") is True
                or source.get("polarity") == "negative"):
            continue
        provenance = tuple((k, source[k]) for k in ("origin", "article_title", "source_url")
                           if isinstance(source.get(k), str) and source[k].strip())
        for token in _SENTENCE.finditer(article_lead(summary)):
            sentence = token[0].strip()
            positive = _tagged(sentence, dish, stem, language)
            if positive is not None:
                result.append(Evidence(f"E{len(result) + 1}", language, name, "attribute",
                                       "article_excerpt", sentence, provenance, not positive))
    return tuple(result)


def _audit(request, evidence, stem):
    from sirius_paths import DATA_ROOT
    if len(evidence) > 64:
        return "rejected", (), ("evidence_limit",)
    try:
        denials = auditor.read_anti_graph(DATA_ROOT / "anti_graph.json")
    except (OSError, ValueError):
        return "rejected", (), ("anti_graph_unavailable",)
    denied = auditor.assertion(request.language, request.entity, _REL, request.condition)
    if denied in denials:
        return "rejected", (), ("denied_by_anti_graph",)
    support = []
    opposing = False
    for item in evidence:
        if (item.language != request.language or key(item.subject) != request.condition
                or not _article_source(dict(item.sources), item.subject, item.language)
                or auditor.assertion(item.language, item.subject, item.predicate, item.value) in denials):
            return "rejected", (), ("unusable_cuisine_evidence",)
        tagged = _tagged(item.value, request.entity, stem, request.language)
        if tagged is True and not item.negative:
            support.append(item.id)
        elif tagged is False and item.negative:
            opposing = True
        else:
            return "rejected", (), ("unusable_cuisine_evidence",)
    if opposing and support:
        return "rejected", (), ("contradictory_evidence",)
    if not support:
        return "gap", (), ("missing_evidence",)
    return "audited", (Claim(_RULE, request.entity, _REL, request.condition, (support[0],)),), ()


def reply(graph, language, body, *, wrapped=False):
    parsed = _parse(body, language, wrapped)
    if not parsed:
        return None
    dish, stem, negated = parsed
    en = language == "EN"
    target = f"{stem} cuisine" if en else f"{stem}a kuchyna"
    request = Request(language, dish, _ASPECT, condition=target)
    evidence = _evidence(graph, language, dish, stem, target)
    decision, claims, gaps = _audit(request, evidence, stem)
    _, trace = _result(request, evidence, claims, decision, 0, gaps)
    if claims:
        message = ("No, the source supports the opposite." if negated else
                   "Yes, I found support in the locally stored article.") if en else (
                   "Nie, uložený článok podporuje opak." if negated else
                   "Áno, našiel som oporu v článku uloženom lokálne.")
        message += "\n" + trace["evidence"][0]["text"]
    else:
        message = ("I cannot confirm this from the locally stored sources." if en else
                   "Z lokálne uložených podkladov to neviem potvrdiť.")
    result = {"entity": dish, "status": "OK", "message": message, "response": message,
              "audit_trace": trace, "evidence": trace["evidence"], "knowledge_gap": not bool(claims),
              "inspektor": {"intent": "FACT_CHECK" if wrapped else "CUISINE_MEMBERSHIP_CHECK",
                             "language": language}}
    if wrapped:
        result["claim_verdict"] = ("contradicted" if negated else "supported") if claims else "unknown"
    return result
