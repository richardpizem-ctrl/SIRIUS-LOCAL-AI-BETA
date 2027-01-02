"""Read-only, basis-qualified component percentages, never mass/volume conversion.

A typed predicate names a component and a measurement basis:
    <component>_volume_percent or <component>_mass_percent.
The subject is the exact mixture/material from the active knowledge inventory.
No percentages are mined from prose or inferred from another basis.
"""
from contextlib import nullcontext
from dataclasses import dataclass
from decimal import Decimal
import re

from .explanation_contract import Request, Claim, assertion, key
from .general import _result
from .knowledge_index import build
from .unified_audit import registries, canonical_denials

ASPECT = ("what", "component_percentage")
RULE = "scoped_component_percent"
_NUM = re.compile(r"(?:[0-9]{1,3})(?:[.,][0-9]{1,8})?")


@dataclass(frozen=True)
class FractionQuestion:
    mixture: str | None
    component: str | None
    basis: str | None


def parse(text, language):
    if not isinstance(text, str) or len(text) > 220 or re.search(r"[;:\r\n]", text):
        return None
    t = " ".join(text.strip().rstrip("?! .").split())
    if language == "EN":
        rows = (
            (r"what (?:percentage|percent) of (.+?) is (.+?) by (volume|mass)", (1, 2, 3)),
            (r"what (?:percentage|percent) by (volume|mass) of (.+?) is (.+)", (2, 3, 1)),
            (r"what is the (volume|mass) percentage of (.+?) in (.+)", (3, 2, 1)),
        )
        short = r"(?:and )?what (?:percentage|percent) by (volume|mass)"
        unspecified = r"what (?:percentage|percent) of (.+?) is (.+)"
    else:
        rows = (
            (r"k[oó][lľ]ko percent (objemu|hmotnosti) (.+?) tvor[ií] (.+)", (2, 3, 1)),
            (r"ak[yý] je (objemov[yý]|hmotnostn[yý]) podiel (.+?) v (.+)", (3, 2, 1)),
        )
        short = r"(?:a )?k[oó][lľ]ko percent (objemu|hmotnosti)"
        unspecified = r"k[oó][lľ]ko percent (.+?) (?:je|sa nach[aá]dza) v (.+)"
    if match := re.fullmatch(short, t, re.I):
        return FractionQuestion(None, None, _basis(match[1]))
    for pattern, order in rows:
        if match := re.fullmatch(pattern, t, re.I):
            mixture, component, basis = (match[i] for i in order)
            # Refuse compound, qualified or unbounded noun phrases.
            from .direct_fact import clean_endpoint
            if clean_endpoint(mixture, language) and clean_endpoint(component, language):
                return FractionQuestion(mixture, component, _basis(basis))
            return FractionQuestion("", "", None)
    if match := re.fullmatch(unspecified, t, re.I):
        mixture, component = match.groups() if language == "EN" else (match[2], match[1])
        from .direct_fact import clean_endpoint
        if clean_endpoint(mixture, language) and clean_endpoint(component, language):
            return FractionQuestion(mixture, component, None)
        return FractionQuestion("", "", None)
    return None


def _basis(value):
    return "volume" if key(value) in {"volume", "objemu", "objemovy"} else "mass"


def resolve(index, term, *, genitive=False):
    """Match exact labels first; case forms are generated from existing names."""
    from .topic_resolution import surface
    from .grammar_forms import grammatical_forms
    if not term:
        return None
    from .documented_names import lookup, notation_warning
    notation = lookup(term, index.language, ("what", "definition"), include_elements=True)
    # This route accepts names, not chemical notations. Do not lose the
    # distinctions CO/Co or H₂O/H2O through case/accent folding.
    if ((notation and notation.match in {"formula", "element_symbol"})
            or notation_warning(term, index.language, ("what", "definition"))
            or re.fullmatch(r"[A-Za-z0-9]{1,3}",term.strip()) and term.strip() != term.strip().lower()):
        return None
    token = key(surface(term, index.language))
    hits = set(index.names(token))
    if not hits and genitive and index.language == "SK":
        labels = {n for names in index._aliases.values() for n in names}
        # Both genitive (suchého vzduchu) and locative (v suchom vzduchu).
        hits = {n for n in labels if token in
                {key(f) for relation in ("vyrába sa z", "žije v")
                 for f in grammatical_forms(n, index.language, relation)}}
    if len(hits) != 1:
        return None
    result = next(iter(hits))
    if any(r.kind == "alias" and r.layer == "kg" and key(r.subject) in {token, key(result)}
           for r in index.records):
        return None
    return result


def _predicate(component, basis, language):
    # Reference predicates are language independent. IUPAC names provide a
    # documented SK/EN name correspondence, not a per-topic hardcoded table.
    from runtime5.chemistry_reference import _elements
    component_key = key(component)
    field = "nazov" if language == "SK" else "name_en"
    names = {key(r["name_en"]) for r in _elements().values() if key(r[field]) == component_key}
    if len(names) == 1:
        component_key = next(iter(names))
    return component_key.replace(" ", "_") + "_" + basis + "_percent"


def _number(value):
    if not isinstance(value, str) or not _NUM.fullmatch(value):
        return None
    number = Decimal(value.replace(",", "."))
    return number if 0 <= number <= 100 else None


def _matching(index, mixture, predicate):
    return tuple(r for r in index.for_topic(mixture)
                 if r.subject == mixture and r.predicate == predicate
                 and r.language == index.language and r.kind == "relation" and not r.scope)


def _sourced(record):
    src = dict(record.sources)
    return (record.traceable and key(src.get("origin", "")) not in {"user", "pouzivatel", "unknown", "neznamy"}
            and src.get("verification_status") not in {"user_asserted", "unverified_input", "unverified", "unknown"})


def snapshot(graph, language, question):
    index = build(graph, language)
    mixture = resolve(index, question.mixture, genitive=True)
    component = resolve(index, question.component, genitive=True)
    if not mixture or not component or mixture == component:
        return index, mixture, component, (), "missing_evidence"
    predicate = _predicate(component, question.basis, language)
    records = _matching(index, mixture, predicate)
    # The inventory preserves the typed predicate but older graph adapters
    # can omit per-edge qualifiers. Veto a scoped competing local row
    # rather than misrepresent its value as unconditional.
    from runtime5.TECHNIC import _edges
    for edge in _edges(graph):
        if (edge.get("status") not in {"pending", "proposed", "quarantined", "draft", "rejected"}
                and key(edge["source"]) == key(mixture) and edge["relation"] == predicate
                and any(edge.get(k) for k in ("scope", "unit", "qualifier", "condition", "quantifier"))):
            return index, mixture, component, records, "missing_evidence"
    # A typed conflict is unsafe even when one side has no recorded source.
    numeric = {_number(r.value) for r in records}
    if records and (None in numeric or len(numeric) > 1 or any(r.negative for r in records)):
        return index, mixture, component, records, "contradictory_evidence"
    if not records or not any(_sourced(r) for r in records):
        return index, mixture, component, records, "missing_evidence"
    return index, mixture, component, records, None


def audit(graph, language, question, expected_records, claim):
    """Fresh read and independent reconstruction of exact scope and value."""
    index, mixture, component, actual, problem = snapshot(graph, language, question)
    if problem or actual != expected_records or not isinstance(claim, Claim):
        return False
    denials, quarantine = registries(graph)
    denials = canonical_denials(index, denials)
    predicate = _predicate(component, question.basis, language)
    if any(item["kind"] == "relation" and key(str(item["record"].get("source", ""))) == key(mixture)
           and item["record"].get("relation") == predicate for item in quarantine):
        return False
    # Every active matching typed premise participates in conflict checking.
    if any(assertion(language, mixture, predicate, r.value) in denials for r in actual):
        return False
    # A proposed claim may cite only the independently selected documented row.
    source = next((r for r in actual if _sourced(r)), None)
    if not source or _number(source.value) is None:
        return False
    expected = Claim(RULE, mixture, predicate, source.value, ("E1",))
    return claim == expected


def reply(graph, language, body, previous=None):
    question = parse(body, language)
    if question is None:
        return None
    en = language == "EN"
    if question.mixture == "" or question.component == "":
        message = ("Specify two exact names and an explicit percentage basis." if en else
                   "Spresni dva jednoznačné názvy a druh percentuálneho podielu.")
        return {"status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                "message": message, "response": message,
                "inspektor": {"intent": "CONTEXT_REQUIRED", "language": language}}
    if question.basis is None:
        message = ("Do you mean percentage by volume or by mass?" if en else
                   "Myslíš percentuálny podiel podľa objemu alebo podľa hmotnosti?")
        return {"status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                "message": message, "response": message,
                "inspektor": {"intent": "CONTEXT_REQUIRED", "language": language}}
    if question.mixture is None:
        if previous is None or previous.mode != RULE or not previous.condition:
            message = "Name the material and component first." if en else "Najprv pomenuj látku aj jej zložku."
            return {"status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                    "message": message, "response": message,
                    "inspektor": {"intent": "CONTEXT_REQUIRED", "language": language}}
        question = FractionQuestion(previous.entity, previous.condition, question.basis)
    mixture = question.mixture
    component = question.component
    records, evidence, claim = (), (), None
    try:
        with getattr(graph, "write_lock", nullcontext()):
            _, m, c, records, problem = snapshot(graph, language, question)
            mixture, component = m or mixture, c or component
            if not problem:
                row = next(r for r in records if _sourced(r))
                claim = Claim(RULE, mixture, _predicate(component, question.basis, language), row.value, ("E1",))
                if audit(graph, language, question, records, claim):
                    evidence = (row.evidence("E1"),)
                else:
                    problem = "missing_evidence"
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        problem = "anti_graph_unavailable"
    if not evidence:
        if problem == "contradictory_evidence":
            evidence = tuple(r.evidence(f"E{i}") for i, r in enumerate(records, 1))[:64]
        claim = None
    request = Request(language, mixture, ASPECT, condition=component)
    trace = _result(request, evidence, (claim,) if claim else (),
                    "audited" if claim else "rejected" if problem in {"contradictory_evidence", "anti_graph_unavailable"} else "gap",
                    0, () if claim else (problem or "missing_evidence",))[1]
    trace["requested_quantity_basis"] = question.basis
    basis_label = ("by volume" if question.basis == "volume" else "by mass") if en else ("podľa objemu" if question.basis == "volume" else "podľa hmotnosti")
    if claim:
        trace["quantity_basis"] = question.basis
        msg = (f"Documented percentage of {component} in {mixture} {basis_label}: {claim.value} %." if en else
               f"Doložený percentuálny podiel zložky {component} v látke {mixture} {basis_label}: {claim.value.replace('.', ',')} %.")
    else:
        msg = ("I do not have consistent evidence for that component and requested percentage basis." if en else
               "Nemám dostatočné, vzájomne súladné podklady pre túto zložku a požadovaný druh percentuálneho podielu.")
    return {"entity": mixture, "status": "OK" if claim else "PARTIAL", "message": "SIRIUS: " + msg,
            "response": "SIRIUS: " + msg, "audit_trace": trace, "evidence": trace["evidence"],
            "knowledge_gap": not bool(claim), "inspektor": {"intent": "SCOPED_COMPOSITION", "language": language}}
