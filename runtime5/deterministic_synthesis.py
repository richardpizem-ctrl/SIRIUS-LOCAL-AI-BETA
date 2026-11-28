"""Build a source-preserving answer from TECHNIC facts."""


USE_RELATIONS = {
    "používa sa na", "využíva sa na", "slúži na", "used for", "has use",
    "prechádza cez",
}


def _identity(fact):
    return tuple(" ".join(fact[key].casefold().split()) for key in ("source", "relation", "target"))


def build_payload(result, language, *, uses_only=False):
    from .TECHNIC import fact_display_target

    claims = {}
    candidates = list(result.get("facts", ()))
    candidates.extend(item["fact"] for item in result.get("context", ()))
    for fact in candidates:
        key = _identity(fact)
        if uses_only and key[1] not in USE_RELATIONS:
            continue
        provenance = {k: v for k, v in fact.get("provenance", {}).items() if v != "neznámy"}
        if not provenance:
            continue
        claim = claims.setdefault(key, {
            "subject": fact["source"], "relation": fact["relation"], "object": fact["target"],
            "evidence": [],
            "display_object": fact_display_target(fact),
        })
        evidence = {"provenance": provenance}
        if fact.get("evidence"):
            evidence["sentence"] = fact["evidence"]
        if evidence not in claim["evidence"]:
            claim["evidence"].append(evidence)

    statements = []
    for number, claim in enumerate(claims.values(), 1):
        claim["id"] = number
        sentence = next((ref["sentence"] for ref in claim["evidence"] if "sentence" in ref), None)
        claim["sentence"] = sentence or (
            f"{claim['subject']} — {claim['relation']} → {claim['display_object']}."
        )
        statements.append(claim)
    return {"language": language, "entity": result.get("entity"), "claims": statements}


def render(payload, order=None):
    """Accept a model's ordering only if every original claim occurs exactly once."""
    claims = {claim["id"]: claim for claim in payload["claims"]}
    if not isinstance(order, list) or any(type(item) is not int for item in order):
        order = list(claims)
    if len(order) != len(claims) or set(order) != claims.keys():
        order = list(claims)
    lines = []
    for claim_id in order:
        claim = claims[claim_id]
        sources = dict.fromkeys(
            value for evidence in claim["evidence"] for value in evidence["provenance"].values()
        )
        if payload.get("language", "").upper().startswith("EN"):
            from .TECHNIC import _EN_PROVENANCE_VALUES
            sources = dict.fromkeys(_EN_PROVENANCE_VALUES.get(value, value) for value in sources)
        lines.append(f"{claim['sentence']} [{', '.join(sources)}]")
    return "\n".join(lines)


def _join_slovak_copulas(claims):
    """Realize two compatible, source-identical claims with a shared subject."""
    if len(claims) != 2:
        return None
    first, second = claims
    if (first["subject"] != second["subject"]
            or any(claim["relation"] != "je" for claim in claims)
            or first["evidence"] != second["evidence"]
            or len(first["evidence"]) != 1
            or "sentence" in first["evidence"][0]):
        return None
    targets = [claim["object"] for claim in claims]
    if not all(target.islower() and all(word.isalpha() for word in target.split())
               for target in targets):
        return None
    location, membership = targets
    if not location.startswith("na ") or not membership.startswith(("súčasťou ", "sucastou ")):
        return None
    if membership.startswith("sucastou "):
        membership = "súčasťou " + membership.removeprefix("sucastou ")
    subject = first["subject"]
    sources = dict.fromkeys(first["evidence"][0]["provenance"].values())
    return f"{subject[:1].upper()}{subject[1:]} je {location} a je {membership}. [{', '.join(sources)}]"


def _rephrase(payload, order):
    if order is None or payload.get("language", "").upper() != "SK":
        return None
    by_id = {claim["id"]: claim for claim in payload["claims"]}
    if len(order) != len(by_id) or set(order) != by_id.keys():
        return None
    return _join_slovak_copulas([by_id[key] for key in order])


def rephrase_explanation(record, entity):
    """Rephrase only when the complete saved explanation is covered by two premises."""
    premises = record.get("premises", [])
    if len(premises) != 2 or any(fact["source"] != entity for fact in premises):
        return None
    payload = build_payload({"entity": entity, "facts": premises}, record["language"])
    if len(payload["claims"]) != len(premises):
        return None
    from .neural_surface import presentation_order

    return _rephrase(payload, presentation_order(payload, USE_RELATIONS))


def render_surface(payload):
    from .neural_surface import presentation_order

    order = presentation_order(payload, USE_RELATIONS)
    return _rephrase(payload, order) or render(payload, order)


def append_panel_summary(result, message, language):
    """Show the same grounded claims even when the panel selects another text field."""
    if result.get("action") != "TECHNIC_EXPLORE" or result.get("status") != "ok":
        return message
    payload = result.get("structured_payload")
    if payload is None:
        payload = build_payload(result, language)
    heading = "Evidence synthesis:" if str(language).upper().startswith("EN") else "Súhrn doložených faktov:"
    summary = render_surface(payload)
    if not summary or heading in message.splitlines():
        return message
    text, separator, metric = message.partition("\n---\n[METRIKA]")
    if not separator:
        text, separator, metric = message.partition("\n---\n[METRIC]")
    return f"{text}\n{heading}\n{summary}{separator}{metric}"
