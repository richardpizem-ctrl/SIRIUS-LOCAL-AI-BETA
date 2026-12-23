"""Case-sensitive chemical identity comparison, grounded in reviewed names."""
import re
from .documented_names import lookup, notation_warning
from .question_answering import answer_question
from .explanation_contract import Evidence, Claim, Request
from .general import _result

_ASPECT = ("what", "definition")
_RULE = "documented_chemical_identity_comparison"
_PATTERNS = {
    "SK": (
        r"(?P<verb>je|nie je) (?P<a>.+?) to ist[ée] (?:ako|čo|co) (?P<b>.+)",
        r"(?P<a>.+?) (?P<verb>je|nie je) to ist[ée] (?:ako|čo|co) (?P<b>.+)",
    ),
    "EN": (
        r"(?P<verb>is|isn't|is not) (?P<a>.+?) (?:the )?same as (?P<b>.+)",
        r"(?P<a>.+?) (?P<verb>is|isn't|is not) (?:the )?same as (?P<b>.+)",
    ),
}

def reply(graph, language, body, *, wrapped=False):
    """Compare two independently sourced identities; never use a KG alias edge."""
    if len(body) > 160:
        return None
    raw = body.strip().rstrip("?! .")
    match = next((m for pattern in _PATTERNS[language]
                  if (m := re.fullmatch(pattern, raw, re.I))), None)
    if match is None:
        return None
    terms = [match[x].strip().strip('"„“”') for x in ("a", "b")]
    rows = [lookup(term, language, _ASPECT, include_elements=True) for term in terms]
    # Ordinary linguistic equivalence belongs to the normal fact checker.
    if not any(row and row.match in {"formula", "element_symbol"} for row in rows):
        if not any(notation_warning(term, language, _ASPECT) for term in terms):
            return None
    en = language == "EN"
    def gap():
        msg = ("SIRIUS: Specify both chemical notations exactly; letter case matters." if en else
               "SIRIUS: Spresni oba chemické zápisy. Veľkosť písmen rozhoduje.")
        return {"status": "NEEDS_CLARIFICATION", "message": msg, "response": msg,
                "claim_verdict": "unknown", "knowledge_gap": True, "evidence": [],
                "inspektor": {"intent": "CHEMICAL_IDENTITY", "language": language}}
    if any(row is None or row.match not in {"formula", "element_symbol"} for row in rows):
        return gap()
    # Both names must first resolve through the same independent audited
    # definition path, including any existing graph conflict / Anti-Graph veto.
    results = [answer_question(graph, {"topic": term, "kind": "what", "aspect": "definition"},
                               language, raw_text=term) for term in terms]
    for row, result in zip(rows, results):
        trace = result.get("audit_trace", {})
        if (result.get("status") != "OK" or trace.get("verdict") != "audited"
                or trace.get("name_evidence") != row.evidence() or trace.get("retries")):
            return gap()
    # A periodic-table symbol identifies one element; the reviewed formula
    # rows identify named compounds. Distinction follows from both references.
    from runtime5.chemistry_reference import _elements
    symbols = {r["znacka"]: r["protonove_cislo"] for r in _elements().values()}
    identities = [("element", symbols[row.alias]) if row.alias in symbols
                  else ("compound", row.source_url, row.canonical) for row in rows]
    same = identities[0] == identities[1]
    neg = match["verb"].casefold() in {"nie je", "isn't", "is not"}
    supported = same != neg
    evidence = tuple(Evidence(f"E{i}", language, term, "attribute", "documented_chemical_name",
                             f"{term} → {row.canonical}",
                             (("origin", row.source_title), ("source_url", row.source_url)))
                     for i, (term, row) in enumerate(zip(terms, rows), 1))
    # The outcome is produced only from the two validated independent name
    # references above, not inferred from absence or from spelling alone.
    request = Request(language, terms[0], ("check", "chemical_identity"))
    claim = Claim(_RULE, terms[0], "same_chemical_identity" if same else "different_chemical_identity",
                  terms[1], ("E1", "E2"))
    _, trace = _result(request, evidence, (claim,), "audited", 0, ())
    trace["requested_terms"] = terms
    trace["identity_comparison"] = {"same": same, "left": rows[0].evidence(), "right": rows[1].evidence()}
    lead = ("Yes. " if supported else "No. ") if en else ("Áno. " if supported else "Nie. ")
    detail = (f"{terms[0]} and {terms[1]} identify {'the same' if same else 'different'} chemical entities."
              if en else f"{terms[0]} a {terms[1]} označujú {'rovnakú chemickú identitu' if same else 'odlišné chemické pojmy'}.")
    message = "SIRIUS: " + lead + detail + "\n" + "\n".join(item.value for item in evidence)
    return {"status": "OK", "message": message, "response": message,
            "claim_verdict": "supported" if supported else "contradicted",
            "knowledge_gap": False, "audit_trace": trace, "evidence": trace["evidence"],
            "inspektor": {"intent": "CHEMICAL_IDENTITY", "language": language}}
