"""Natural two-topic comparisons, backed by audited local information only."""
import re

_HEAD = {
    "SK": r"(?:(?:ak[yý](?:\s+je)?|[cč]o\s+je|v\s+[cč]om\s+je)\s+)?(?:vlastne\s+)?rozdiel\s+medzi?\b|(?:[cč][ií]m|ako|v\s+[cč]om)\s+sa\s+l[ií][sš][ií]\b",
    "EN": r"(?:(?:what(?:['’]s|s|\s+is))\s+(?:(?:the|a)\s+)?)?(?:(?:the|a)\s+)?difference\s+between\b|how\s+(?:does|do)\b",
}
_SELF = re.compile(r"(?:sirius(?: local ai(?: beta)?)?|you|yourself|ty|tebou|teba)", re.I)


def natural_pair(text, language):
    """None means another intent; an empty tuple means the pair needs clarification."""
    text = text.strip().rstrip("?! .")
    if len(text) > 220:
        return None
    match = re.match(_HEAD[language], text, re.I)
    if not match:
        return None
    terms = text[match.end():].strip()
    if language == "EN" and match[0].lower().startswith("how "):
        ending = re.fullmatch(r"(.+?)\s+differ\s+from\s+(.+)", terms, re.I)
        if ending is None:
            return None
        parts = list(ending.groups())
    else:
        separator = r"\s+and\s+" if language == "EN" else (
            r"\s+od\s+" if re.search(r"\bl[ií][sš][ií]$", match[0], re.I) else r"\s+a\s+")
        parts = re.split(separator, terms, flags=re.I)
    parts = [p.strip(" \"'„“”«»") for p in parts]
    if any(_SELF.fullmatch(p) for p in parts):
        return None  # The existing SIRIUS self-description owns these.
    if len(parts) != 2 or not all(0 < len(p) <= 96 and re.fullmatch(r"[\w\s()'’.,-]+", p)
                                  for p in parts):
        return ()
    return tuple(parts)


def compare(graph, pair, language):
    from .question_answering import answer_question
    from .comparison_profiles import compare_profiles, compare_scope, comparison_view
    en = language == "EN"
    heading = "Comparison using local evidence:" if en else "Porovnanie podľa lokálnych podkladov:"
    clarify = ("Please name the two topics you want to compare." if en else
               "Napíš oba pojmy, ktoré chceš porovnať.")
    status = "NEEDS_CLARIFICATION"
    details = []
    if not pair:
        message = clarify
    else:
        graph = comparison_view(graph, language)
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
            comparison = (compare_profiles(entities, language)
                          or compare_scope(graph, entities, details, language)) if eligible else None
            if comparison is not None:
                conclusion, details = comparison
                message = heading + "\n" + conclusion
                status = "OK"
            elif status == "OK":
                gap = ("I have separate descriptions, but no supported comparison on the same property."
                       if en else "Mám samostatné opisy, ale nie doložené porovnanie tej istej vlastnosti.")
                message = gap + "\n" + "\n".join(rows)
    message = "SIRIUS: " + message
    return {"status": status, "message": message, "response": message,
            "comparison_audit": details,
            "inspektor": {"intent": "LOCAL_COMPARISON", "language": language}}
