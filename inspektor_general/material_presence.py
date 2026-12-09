"""Local, sourced checks of constituent presence in Earth's atmosphere.

Only a documented mixture at a location is composable. The result is existential;
it says nothing about every layer, concentrations, or chemically bound elements.
"""
from contextlib import nullcontext
import re

from runtime5.TECHNIC import ALIASES, material_presence_path
from . import auditor
from .explanation_contract import (
    MIXTURE_COMPONENT, MIXTURE_PRESENT, PRESENCE, PRESENCE_CHAIN, PRESENT,
    Claim, Draft, Evidence, Request, key,
)
from .general import _result
from .element_classification import exact_element_name


_COMPOSITION = ("NASA", "The Atmosphere: Getting a Handle on Carbon Dioxide",
                "https://science.nasa.gov/earth/climate-change/greenhouse-gases/the-atmosphere-getting-a-handle-on-carbon-dioxide/")
_LOCATION = ("NOAA", "The Atmosphere", "https://www.noaa.gov/jetstream/atmosphere")
_GASES = {"SK": {"kyslik": "kyslík", "dusik": "dusík", "argon": "argón"},
          "EN": {"oxygen": "oxygen", "nitrogen": "nitrogen", "argon": "argon"}}
_ATMOSPHERE = {"SK": r"(?:(?:zemska|zemskej) atmosfer[aeu]|atmosfer[aeu] zeme)",
               "EN": r"(?:the )?(?:earth'?s atmosphere|earth atmosphere|atmosphere of (?:the )?earth)"}
_ATMOSPHERE_LABEL = {"SK": "zemská atmosféra", "EN": "Earth's atmosphere"}
_MIXTURE_LABEL = {"SK": "suchý vzduch", "EN": "dry air"}
_GAS = r"([a-z][a-z -]{0,42}?)"


def _patterns():
    sk, en = _ATMOSPHERE["SK"], _ATMOSPHERE["EN"]
    return {
        "SK": (
            (rf"(?:je|nachadza sa|vyskytuje sa) v {sk} {_GAS}", False, False),
            (rf"(?:nie je|nenachadza sa|nevyskytuje sa) v {sk} {_GAS}", True, False),
            (rf"v {sk} (?:je|sa nachadza|sa vyskytuje) {_GAS}", False, True),
            (rf"v {sk} (?:nie je|sa nenachadza|sa nevyskytuje) {_GAS}", True, True),
            (rf"(?:nachadza sa|je|vyskytuje sa) {_GAS} v {sk}|(?:obsahuje|ma) {sk} {_GAS}", False, False),
            (rf"{_GAS} (?:sa nachadza|sa vyskytuje|je) v {sk}|{sk} (?:obsahuje|ma) {_GAS}", False, True),
            (rf"(?:nenachadza sa|nie je|nevyskytuje sa) {_GAS} v {sk}|(?:neobsahuje|nema) {sk} {_GAS}", True, False),
            (rf"{_GAS} (?:sa nenachadza|sa nevyskytuje|nie je) v {sk}|{sk} (?:neobsahuje|nema) {_GAS}", True, True),
        ),
        "EN": (
            (rf"is (?:there )?{_GAS} (?:present )?in {en}|does {en} (?:contain|have) {_GAS}", False, False),
            (rf"{_GAS} is (?:present )?in {en}|{en} (?:contains|has) {_GAS}", False, True),
            (rf"is {_GAS} (?:not present|not) in {en}|does {en} not (?:contain|have) {_GAS}", True, False),
            (rf"{_GAS} is (?:not present|not) in {en}|{en} (?:does not contain|does not have) {_GAS}", True, True),
        ),
    }


_PATTERNS = {lang: [(re.compile(v), neg, statement) for v, neg, statement in rows]
             for lang, rows in _patterns().items()}


def _parse(body, language, wrapped):
    if len(body) > 160:
        return None
    raw = body.strip().strip('„“”"').strip()
    normalized = key(raw.rstrip("?! .").replace("’", "'")) if language == "EN" else key(raw.rstrip("?! ."))
    for pattern, neg, statement in _PATTERNS[language]:
        if wrapped and not statement:
            continue
        if statement and not wrapped and not raw.endswith("?"):
            continue
        if match := pattern.fullmatch(normalized):
            gas = next(part for part in match.groups() if part is not None)
            # Recognize the presence question independently of available facts.
            # Known element names without a supported presence path are gaps, not
            # disproofs or whole-sentence Wikipedia titles.
            term = gas.removesuffix(" present") if language == "EN" else gas
            label = _GASES[language].get(term) or exact_element_name(term, language)
            if label:
                return label, neg
    return None


def _snapshot(language):
    def evidence(id_, subject, predicate, target, source):
        return Evidence(id_, language, subject, "relation", predicate, target,
                        tuple(zip(("origin", "title", "source_url"), source)))

    air, target = _MIXTURE_LABEL[language], _ATMOSPHERE_LABEL[language]
    return tuple(evidence(f"E{i}", gas, MIXTURE_COMPONENT, air, _COMPOSITION)
                 for i, gas in enumerate(_GASES[language].values(), 1)) + (
                     evidence("E4", air, MIXTURE_PRESENT, target, _LOCATION),)


def _identity(language, term):
    term = key(term.replace("’", "'"))
    if re.fullmatch(_ATMOSPHERE[language], term):
        return _ATMOSPHERE_LABEL[language]
    if term == key(_MIXTURE_LABEL[language]):
        return _MIXTURE_LABEL[language]
    return _GASES[language].get(term, term)


def _local_vetoes(graph, language, evidence, denied):
    if denied is None:
        return (), None
    denied = {(lang, key(_identity(language, a)), pred, key(_identity(language, b)))
              for lang, a, pred, b in denied if lang == language}
    gas_labels = set(_GASES[language].values())
    names = gas_labels | {_MIXTURE_LABEL[language], _ATMOSPHERE_LABEL[language]}
    allowed = {(e.subject, e.predicate, e.value) for e in evidence} | {
        (gas, PRESENT, _ATMOSPHERE_LABEL[language]) for gas in gas_labels}
    negatives = set()
    with getattr(graph, "write_lock", nullcontext()):
        for edge in getattr(graph, "relations", ()):
            if (not isinstance(edge, dict)
                    or not all(isinstance(edge.get(k), str) for k in ("source", "relation", "target"))
                    or edge.get("status") in {"pending", "proposed", "quarantined", "draft", "rejected"}):
                continue
            a, b = (_identity(language, edge[k]) for k in ("source", "target"))
            pred = key(edge["relation"])
            if pred in ALIASES and a in names and key(a) != key(b):
                for ident in allowed:
                    if a in (ident[0], ident[2]):
                        denied.add((language, key(ident[0]), ident[1], key(ident[2])))
            if (a, pred, b) in allowed and (edge.get("negated") is True or edge.get("polarity") == "negative"):
                negatives.add((a, pred, b))
    return tuple(Evidence(f"N{i}", language, a, "relation", p, b, (), True)
                 for i, (a, p, b) in enumerate(sorted(negatives), 1)), denied


def reply(graph, language, body, *, wrapped=False):
    parsed = _parse(body, language, wrapped)
    if not parsed:
        return None
    gas, negated = parsed
    target, air = _ATMOSPHERE_LABEL[language], _MIXTURE_LABEL[language]
    request = Request(language, gas, PRESENCE, condition=target)
    en = language == "EN"
    from sirius_paths import DATA_ROOT
    try:
        denied = auditor.read_anti_graph(DATA_ROOT / "anti_graph.json")
    except (OSError, ValueError):
        denied = None
    evidence = _snapshot(language)
    negative, denied = _local_vetoes(graph, language, evidence, denied)
    path = material_presence_path(gas, target, evidence)
    if denied is None:
        verdict = auditor.Verdict("rejected", reasons=("anti_graph_unavailable",))
    elif not path and gas not in _GASES[language].values():
        verdict = auditor.Verdict("gap", reasons=("missing_material_presence_evidence",))
    elif not path:
        have = {(e.subject, e.predicate, e.value) for e in evidence if not e.negative}
        gaps = tuple(reason for triple, reason in (
            ((gas, MIXTURE_COMPONENT, air), "missing_mixture_component"),
            ((air, MIXTURE_PRESENT, target), "missing_mixture_location")) if triple not in have)
        verdict = auditor.Verdict("gap", reasons=gaps or ("missing_evidence",))
    else:
        claim = Claim(PRESENCE_CHAIN, gas, PRESENT, target, path)
        verdict = auditor.inspect(request, evidence + negative, Draft(request, (claim,)), denied)
    _, trace = _result(request, evidence + negative, verdict.claims, verdict.status, 0, verdict.reasons)
    disposition = "unknown"
    if verdict.status == "audited":
        disposition = "contradicted" if negated else "supported"
        if en:
            prefix = "No, that is not correct. " if negated else "Yes. "
            msg = prefix + f"{gas.capitalize()} is present in Earth's atmosphere: it is a component of dry air, which is found in the atmosphere."
        else:
            prefix = "Nie, to neplatí. " if negated else "Áno. "
            msg = prefix + f"{gas.capitalize()} sa nachádza v zemskej atmosfére: je súčasťou suchého vzduchu, ktorý sa v nej nachádza."
    else:
        msg = ("I cannot verify this from local evidence." if en else "Z miestnych podkladov to neviem potvrdiť.")
        for reason, words in {
            "missing_mixture_component": ("Chýba podklad, že látka je súčasťou suchého vzduchu.",
                                          "Evidence that the substance is a component of dry air is missing."),
            "missing_mixture_location": ("Chýba podklad, že suchý vzduch sa nachádza v zemskej atmosfére.",
                                         "Evidence that dry air is present in Earth's atmosphere is missing."),
        }.items():
            if reason in verdict.reasons:
                msg += " " + words[int(en)]
    result = {"entity": gas, "status": "OK", "message": msg, "response": msg,
              "audit_trace": trace, "evidence": trace["evidence"], "knowledge_gap": disposition == "unknown",
              "inspektor": {"intent": "FACT_CHECK" if wrapped else "MATERIAL_PRESENCE_CHECK", "language": language}}
    if wrapped:
        result["claim_verdict"] = disposition
    return result
