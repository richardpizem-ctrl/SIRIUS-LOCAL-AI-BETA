"""Natural two-topic comparisons, backed by audited local information only."""
import re

_HEAD = {
    "SK": r"(?:(?:ak[yý](?:\s+je)?|[cč]o\s+je|v\s+[cč]om\s+je)\s+)?(?:vlastne\s+)?rozdiel\s+medzi?\b|(?:[cč][ií]m|ako|v\s+[cč]om)\s+sa\s+l[ií][sš][ií]\b",
    "EN": r"(?:(?:what(?:['’]s|s|\s+is))\s+(?:(?:the|a)\s+)?)?(?:(?:the|a)\s+)?difference\s+between\b|how\s+(?:does|do)\b",
}
_SELF = re.compile(r"(?:sirius(?: local ai(?: beta)?)?|you|yourself|ty|tebou|teba)", re.I)


def common_followup(text, language):
    from .explanation_contract import key
    phrase = key(text.strip().rstrip("?! ."))
    return bool(re.fullmatch({
        "SK": r"(?:a )?(?:co maju spolocne|ktore (?:vlastnosti|znaky) maju spolocne|ake (?:vlastnosti|znaky) maju spolocne|v com su si podobne|co ich spaja|ake su ich spolocne vlastnosti)",
        "EN": r"(?:and )?(?:what (?:properties|features|characteristics) do they have in common|what do they have in common|how are they alike|what are their similarities|what is common to them)",
    }[language], phrase))


def natural_pair(text, language):
    """None means another intent; an empty tuple requests two explicit topics."""
    text = text.strip().rstrip("?! .")
    if len(text) > 220:
        return None
    # These are explicit comparison commands, not ordinary conjunctions.
    command = re.match({"SK": r"(?:porovnaj(?:te)?(?: mi)?|porovnanie(?: medzi)?|a medzi)\b",
                        "EN": r"(?:compare(?: me)?|comparison(?: between)?|and between)\b"}[language], text, re.I)
    match = re.match(_HEAD[language], text, re.I) if not command else None
    if command:
        terms = text[command.end():].strip()
    elif match:
        terms = text[match.end():].strip()
    elif re.search(r"\s+vs\.?\s+", text, re.I):
        terms = text
    else:
        return None
    if match and language == "EN" and match[0].lower().startswith("how "):
        ending = re.fullmatch(r"(.+?)\s+differ\s+from\s+(.+)", terms, re.I)
        if ending is None:
            return None
        parts = list(ending.groups())
    else:
        separator = r"\s+(?:and|with|vs\.?)\s+" if language == "EN" else (
            r"\s+od\s+" if match and re.search(r"\bl[ií][sš][ií]$", match[0], re.I)
            else r"\s+(?:a|s|so|vs\.?)\s+")
        parts = re.split(separator, terms, flags=re.I)
    parts = [p.strip(" \"'„“”«»") for p in parts]
    if any(_SELF.fullmatch(p) for p in parts):
        return None  # The existing SIRIUS self-description owns these.
    if len(parts) != 2 or not all(0 < len(p) <= 96 and re.fullmatch(r"[\w\s()'’.,-]+", p)
                                  for p in parts):
        return ()
    return tuple(parts)


def compare(graph, pair, language, *, common_only=False):
    from .question_answering import answer_question
    from .comparison_profiles import compare_profiles, compare_scope, comparison_view
    from .comparison_facts import compare_reference, compare_structured
    en = language == "EN"
    heading = "Comparison using local evidence:" if en else "Porovnanie podľa lokálnych podkladov:"
    clarify = ("Please name the two topics you want to compare." if en else
               "Napíš oba pojmy, ktoré chceš porovnať.")
    status = "NEEDS_CLARIFICATION"
    details = []
    knowledge_gap = True
    if not pair:
        message = clarify
    else:
        graph = comparison_view(graph, language)
        reference = compare_reference(graph, pair, language, common_only=common_only)
        if reference is not None:
            conclusion, details = reference
            message = "SIRIUS: " + heading + "\n" + conclusion
            return {"status": "OK" if details else "PARTIAL", "message": message, "response": message,
                    "comparison_audit": details, "comparison_terms": list(pair),
                    "knowledge_gap": not details, "inspektor": {"intent": "LOCAL_COMPARISON", "language": language}}
        rows, entities, eligible = [], [], True
        for term in pair:
            row = answer_question(graph, {"topic": term, "kind": "what", "aspect": "definition"},
                                  language, raw_text=term, strict_topic=True)
            label = row.get("entity") or term
            entities.append(row.get("entity"))
            trace = row.get("audit_trace") or {}
            eligible &= row["status"] == "OK" and trace.get("verdict") in {"audited", "gap"}
            eligible &= not trace.get("retries")
            if row["status"] == "OK" and not row.get("knowledge_gap"):
                rows.append(row["message"].removeprefix("SIRIUS: "))
            elif row["status"] in {"AMBIGUOUS", "NEEDS_CLARIFICATION"} and row.get("audit_trace"):
                rows.append(row["message"].removeprefix("SIRIUS: "))
            elif row["status"] == "AMBIGUOUS":
                rows.append(row["message"].removeprefix("SIRIUS: "))
            else:
                rows.append(f"I have no local evidence for '{term}'." if en else
                            f"Pre pojem „{term}“ nemám použiteľný lokálny podklad.")
            details.append({"label": label, "audit_trace": row.get("audit_trace")})
        if entities[0] and entities[0] == entities[1]:
            message = clarify
            details = []
        else:
            supported = sum((part.get("audit_trace") or {}).get("verdict") == "audited"
                            for part in details)
            status = ("NOT_FOUND", "PARTIAL", "OK")[supported]
            message = heading + "\n" + "\n".join(rows)
            profile = compare_profiles(entities, language) if eligible else None
            if profile and common_only:
                conclusion, parts = profile
                profile = (conclusion.split("\n", 1)[0], [common_profile(part) for part in parts])
            comparison = (profile or compare_structured(graph, entities, language, common_only=common_only)
                          or (None if common_only else compare_scope(graph, entities, details, language))) if eligible else None
            if comparison is not None:
                conclusion, details = comparison
                message = heading + "\n" + conclusion
                status = "OK"
                knowledge_gap = not bool(details)
            elif common_only:
                status = "PARTIAL" if status == "OK" else status
                details = []
                message = ("I have no supported common property for these two topics." if en else
                           "Pre tieto dva pojmy nemám doloženú spoločnú vlastnosť.")
            elif status == "OK":
                gap = ("I have separate descriptions, but no supported comparison on the same property."
                       if en else "Mám samostatné opisy, ale nie doložené porovnanie tej istej vlastnosti.")
                message = gap + "\n" + "\n".join(rows)
    message = "SIRIUS: " + message
    return {"status": status, "message": message, "response": message,
            "comparison_audit": details, "comparison_terms": list(pair) if pair and len(pair) == 2 and status != "NEEDS_CLARIFICATION" else [],
            "knowledge_gap": knowledge_gap,
            "inspektor": {"intent": "LOCAL_COMPARISON", "language": language}}


def common_profile(part):
    # The source window must contain the premises actually used in this answer.
    trace = dict(part["audit_trace"])
    claims = [c for c in trace["claims"] if c["predicate"] == "comparison_common"]
    ids = {eid for c in claims for eid in c["evidence_ids"]}
    trace["claims"] = claims
    trace["evidence"] = [e for e in trace["evidence"] if e["evidence_id"] in ids]
    return {**part, "audit_trace": trace}
