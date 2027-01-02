"""Natural two-topic comparisons, backed by audited local information only."""
import re

_HEAD = {
    "SK": r"(?:(?:ak[yý](?:\s+je)?|[cč]o\s+je|v\s+[cč]om\s+je)\s+)?(?:vlastne\s+)?rozdiel\s+medzi?\b|(?:[cč][ií]m|ako|v\s+[cč]om)\s+sa\s+(?:l[ií][sš][ií](?:a)?|odli[sš]uje|odli[sš]uj[uú])\b",
    "EN": r"(?:(?:what(?:['’]s|s|\s+is))\s+(?:(?:the|a)\s+)?)?(?:(?:the|a)\s+)?difference\s+between\b|how\s+(?:does|do)\b",
}
_SELF = re.compile(r"(?:sirius(?: local ai(?: beta)?)?|you|yourself|ty|tebou|teba)", re.I)



# Recognize a request to compare separately from a question about the ability.
# These are bounded grammatical heads, not a catalog of entity names.
_MODAL_COMPARE = {
    "SK": r"(?:(?:(?:vie[sš]|m[oô][zž]e[sš]|dok[aá][zž]e[sš]|vedel by si|mohol by si)\s+|(?:vie|m[oô][zž]e|dok[aá][zž]e)\s+sirius(?: local ai(?: beta)?)?\s+)(?:(?:mi|pros[ií]m(?: ta| ťa)?)\s+)*)(?:porovna[tť]|porovn[aá]va[tť]|zisti[tť]\s+rozdiel\s+medzi)\b",
    "EN": r"(?:(?:(?:can|could|would)\s+(?:you|sirius(?: local ai(?: beta)?)?)|are you able to|is sirius(?: local ai(?: beta)?)? able to)\s+(?:(?:please)\s+)*)(?:compare|find\s+the\s+difference\s+between)\b",
}
_METHOD_CONDITION = {
    "SK": r"\b(?:bez|aj ked|ked|ak|pokial|hoci|napriek|ci|aby|podla|medzi tym|a potom|a teraz)\b",
    "EN": r"\b(?:without|even if|if|when|although|unless|whether|based on|and then|in terms of|despite)\b",
}
_METHOD_GENERIC = {
    "SK": r"(?:nezn[aá]me\s+)?(?:pojmy|veci|entity|asistentov|predmety|zvierat[aá]|dva|dve|dvoch|toto|tamto|ich|to)(?:\s+(?:pojmy|veci|entity|asistentov|predmety|zvierat[aá]))?",
    "EN": r"(?:unknown\s+)?(?:(?:two|different)\s+)?(?:concepts|things|entities|assistants|objects|animals|them|this|that|it|these|those)",
}


def modal_comparison(text, language):
    """Return original two operands only for a complete uncomplicated request."""
    from .controller import normalize

    text = text.strip().rstrip("?! .")
    text = re.sub(r"^(?:(?:sirius(?: local ai(?: beta)?)?|pros[ií]m(?: ta| ťa)?|please)[,: ]+)+",
                  "", text, flags=re.I)
    match = re.match(_MODAL_COMPARE[language], text, re.I)
    if not match:
        return None
    tail = text[match.end():].strip()
    if not tail or len(tail) > 192 or re.search(_METHOD_CONDITION[language], normalize(tail)):
        return None
    # Do not silently drop qualifiers, third operands, or the user's name spelling.
    if re.search(r"[,;:\\/\r\n?!]", tail):
        return None
    if language == "EN":
        tail = re.sub(r"^between\s+", "", tail, flags=re.I)
    parts = re.split(r"\s+(?:and|with|vs\.?)\s+" if language == "EN"
                     else r"\s+(?:a|s|so|vs\.?)\s+", tail, flags=re.I)
    if len(parts) != 2 or not all(0 < len(part) <= 96 and
            re.fullmatch(r"[\w\s()'’.-]+", part) and
            not re.fullmatch(_METHOD_GENERIC[language], part, re.I) and
            not _SELF.fullmatch(part) and
            not re.fullmatch(r"(?:samého |sameho |sám |sam )?seba", part, re.I) for part in parts):
        return None
    return tuple(parts)


def common_followup(text, language):
    from .explanation_contract import key
    phrase = key(text.strip().rstrip("?! ."))
    return bool(re.fullmatch({
        "SK": r"(?:a )?(?:co maju spolocne|ktore (?:vlastnosti|znaky) maju spolocne|ake (?:vlastnosti|znaky) maju spolocne|v com su si podobne|co ich spaja|ake su ich spolocne vlastnosti)",
        "EN": r"(?:and )?(?:what (?:properties|features|characteristics) do they have in common|what do they have in common|how are they alike|what are their similarities|what is common to them)",
    }[language], phrase))


def contextual_pair(text,language):
    """Explicit deictic comparison, not a vague command or named operand."""
    from .explanation_contract import key
    phrase=key(text.strip().rstrip("?! ."))
    pattern={
        "SK": r"(?:a |teraz )?(?:porovnaj(?: mi)? (?:ich|obie|oba|obidva|obidve|tieto dva pojmy|tieto dve veci)|(?:mozes|vies|dokazes) (?:mi )?(?:ich porovnat|porovnat ich)|aky je (?:medzi nimi rozdiel|rozdiel medzi nimi)|v com sa lisia|cim sa lisia)",
        "EN": r"(?:and |now )?(?:compare (?:them|both|the two|these two|those two)|(?:can|could|would) you (?:please )?compare (?:them|both|the two)|what is the difference between them|how do they differ|how are they different)",
    }[language]
    return bool(re.fullmatch(pattern,phrase)) or common_followup(text,language)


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
            r"\s+od\s+" if match and re.search(r"\b(?:l[ií][sš][ií](?:a)?|odli[sš]uje|odli[sš]uj[uú])$", match[0], re.I)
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
        original_graph = graph
        graph = comparison_view(graph, language)
        reference = compare_reference(graph, pair, language, common_only=common_only)
        if reference is not None:
            conclusion, details = reference
            message = "SIRIUS: " + heading + "\n" + conclusion
            return {"status": "OK" if details else "PARTIAL", "message": message, "response": message,
                    "comparison_audit": details, "comparison_terms": list(pair),
                    "knowledge_gap": not details, "inspektor": {"intent": "LOCAL_COMPARISON", "language": language}}
        from .measurement_purpose import compare as compare_measurements
        measured = compare_measurements(original_graph, pair, language, common_only=common_only)
        if measured is not None:
            conclusion, details = measured
            message = "SIRIUS: " + heading + "\n" + conclusion
            return {"status": "OK", "message": message, "response": message,
                    "comparison_audit": details, "comparison_terms": list(pair),
                    "knowledge_gap": False, "inspektor": {"intent": "LOCAL_COMPARISON", "language": language}}
        rows, entities, eligible = [], [], True
        for term in pair:
            row = answer_question(graph, {"topic": term, "kind": "what", "aspect": "definition"},
                                  language, raw_text=term, strict_topic=True, comparison_operand=True)
            label = row.get("entity") or term
            entities.append(row.get("entity"))
            trace = row.get("audit_trace") or {}
            # Partial descriptions cannot establish comparison facts; a
            # separately audited profile/typed scope may still do so.
            eligible &= row["status"] in {"OK","PARTIAL"} and trace.get("verdict") in {"audited", "gap"}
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
