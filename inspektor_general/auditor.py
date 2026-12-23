"""Check claims against the original evidence snapshot, not an analyst's text."""
from dataclasses import dataclass
from urllib.parse import urlsplit
from .explanation_contract import (
    ATTRIBUTE, RELATION, NEGATIVE_RELATION, DIRECT_RELATION, TAXONOMY, TAXONOMY_CHAIN, PACK_CLASSIFICATION, RELATED_DESCRIPTION, CLASSIFICATION, CONDITIONAL_CAUSE, LIMIT, Claim, Draft, assertion,
    MIXTURE_COMPONENT, MIXTURE_PRESENT, PRESENCE, PRESENCE_CHAIN, PRESENT,
    condition_matches, definition_relation, key, overview_relation, taxonomy_relation,
)

from .question_types import REVERSE_ASPECTS, MILK_TYPE, COUNT_LABELS, count_value, milk_value
from .topic_resolution import check_topic

ANTI_GRAPH_LIMIT = 128 * 1024


def read_anti_graph(path):
    """Optional private vetoes, read-only. Invalid present data is not ignored."""
    from sirius_knowledge_exchange import strict_json
    try:
        with path.open("rb") as stream:
            raw = stream.read(ANTI_GRAPH_LIMIT + 1)
    except FileNotFoundError:
        return frozenset()
    if len(raw) > ANTI_GRAPH_LIMIT:
        raise ValueError("anti_graph_too_large")
    data = strict_json(raw)
    if (not isinstance(data, dict) or set(data) != {"schema", "denied"}
            or data["schema"] != "sirius.answer-denials.v1" or not isinstance(data["denied"], list)):
        raise ValueError("invalid_anti_graph")
    result = set()
    for entry in data["denied"]:
        if (not isinstance(entry, dict) or set(entry) != {"language", "subject", "predicate", "value"}
                or any(not isinstance(value, str) or not value.strip() for value in entry.values())
                or entry["language"] not in ("SK", "EN")):
            raise ValueError("invalid_anti_graph_entry")
        result.add(assertion(entry["language"], entry["subject"], entry["predicate"], entry["value"]))
    return frozenset(result)


@dataclass(frozen=True)
class Verdict:
    status: str
    claims: tuple = ()
    rejected: tuple = ()
    reasons: tuple = ()


def inspect(request, evidence, draft, denials, *, attribute_keys=(), relation_keys=()):
    if (not isinstance(draft, Draft) or draft.request != request or not isinstance(draft.claims, tuple)
            or len(draft.claims) > LIMIT or request.language not in ("SK", "EN")):
        return Verdict("rejected", reasons=("invalid_contract",))
    if reason := check_topic(request):
        return Verdict("rejected", reasons=(reason,))
    indexed = {item.id: item for item in evidence}
    if len(evidence) != len(indexed) or len(evidence) > LIMIT:
        return Verdict("rejected", reasons=("invalid_evidence_snapshot",))
    if request.aspect == DIRECT_RELATION:
        return inspect_direct_relation(request, evidence, draft, denials)
    if request.aspect in COUNT_LABELS:
        def count_candidate(item):
            return (item.kind == "attribute" and item.language == request.language
                    and key(item.subject) == key(request.entity) and key(item.predicate) in attribute_keys
                    and isinstance(item.value, str) and count_value(item.value) == item.value)

        positives = {item.value for item in evidence if count_candidate(item) and not item.negative}
        negatives = {item.value for item in evidence if count_candidate(item) and item.negative}
        if len(positives) > 1 or positives & negatives:
            return Verdict("rejected", rejected=draft.claims, reasons=("contradictory_evidence",))
    if not draft.claims:
        return Verdict("gap", reasons=("missing_evidence",))
    def audit_identity(identity):
        language, subject, predicate, value = identity
        if (request.aspect == CONDITIONAL_CAUSE and language == request.language
                and subject == key(request.entity) and condition_matches(request, predicate)):
            return language, subject, request.condition, value
        return identity

    negatives = {audit_identity(assertion(item.language, item.subject, item.predicate, item.value))
                 for item in evidence if item.negative}
    effective_denials = ({audit_identity(item) for item in denials} if request.aspect == CONDITIONAL_CAUSE else denials)
    blocked = negatives | effective_denials

    def check(claim):
        if (not isinstance(claim, Claim) or not isinstance(claim.evidence_ids, tuple)
                or not all(isinstance(part, str) and part.strip()
                           for part in (claim.rule, claim.subject, claim.predicate, claim.value, *claim.evidence_ids))
                or len(claim.evidence_ids) not in (range(1, 5) if claim.rule == TAXONOMY_CHAIN else (1, 2))):
            return "invalid_claim"
        premises = tuple(indexed.get(eid) for eid in claim.evidence_ids)
        if any(item is None for item in premises):
            return "missing_premise"
        inverse_type = (request.aspect == ("what", "overview") and claim.rule == RELATION
                        and taxonomy_relation(claim.predicate) and key(claim.value) == key(request.entity))
        if claim.rule == RELATED_DESCRIPTION and len(premises) == 2:
            topic = premises[0].value
        else:
            topic = claim.value if inverse_type or (request.aspect in REVERSE_ASPECTS and claim.rule == RELATION) else claim.subject
        if key(topic) != key(request.entity) or any(p.language != request.language for p in premises):
            return "wrong_topic_or_language"
        if any(p.negative for p in premises):
            return "negated_premise"
        for subject, predicate, value in [(claim.subject, claim.predicate, claim.value)] + [
                (p.subject, p.predicate, p.value) for p in premises]:
            ident = audit_identity(assertion(request.language, subject, predicate, value))
            if ident in effective_denials:
                return "denied_by_anti_graph"
            if ident in blocked:
                return "contradictory_evidence"
        if request.aspect == PRESENCE or claim.rule == PRESENCE_CHAIN:
            if (request.aspect != PRESENCE or claim.rule != PRESENCE_CHAIN
                    or claim.predicate != PRESENT or claim.value != request.condition or len(premises) != 2):
                return "invalid_presence_chain"
            first, second = premises
            if (first.predicate != MIXTURE_COMPONENT or second.predicate != MIXTURE_PRESENT
                    or first.subject != claim.subject or first.value != second.subject
                    or second.value != claim.value or len({key(first.subject), key(first.value), key(second.value)}) != 3):
                return "invalid_presence_chain"
            for item in premises:
                source = dict(item.sources)
                url = urlsplit(source.get("source_url", ""))
                if (item.kind != "relation" or not source.get("origin") or not source.get("title")
                        or url.scheme != "https" or not url.hostname or url.username or url.password):
                    return "invalid_presence_chain"
            return None
        if claim.rule == RELATED_DESCRIPTION:
            if request.aspect != ("what", "overview") or len(premises) != 2:
                return "wrong_question_aspect"
            link, desc = premises
            if (link.kind != "relation" or not taxonomy_relation(link.predicate)
                    or desc.kind != "attribute" or link.subject != desc.subject
                    or key(link.subject) == key(request.entity)
                    or key(desc.predicate) not in {"definition_brief", "definition", "zhrnutie", "text"}
                    or (claim.subject, claim.predicate, claim.value) != (desc.subject, desc.predicate, desc.value)):
                return "invalid_related_description"
            return None
        if request.aspect == CONDITIONAL_CAUSE:
            if (claim.rule != ATTRIBUTE or len(premises) != 1 or not request.condition
                    or not condition_matches(request, claim.predicate)):
                return "wrong_question_condition"
            p = premises[0]
            if p.kind != "attribute" or (p.subject, p.predicate, p.value) != (claim.subject, claim.predicate, claim.value):
                return "claim_differs_from_evidence"
            return None
        if claim.rule in (ATTRIBUTE, RELATION):
            if len(premises) != 1:
                return "wrong_number_of_premises"
            p = premises[0]
            if request.aspect in COUNT_LABELS and not count_candidate(p):
                return "wrong_question_aspect"
            if ((claim.subject, claim.predicate, claim.value) != (p.subject, p.predicate, p.value)
                    or (claim.rule == ATTRIBUTE and p.kind != "attribute")
                    or (claim.rule == RELATION and p.kind != "relation")):
                return "claim_differs_from_evidence"
            if request.aspect == CLASSIFICATION:
                if p.kind != "relation" or not taxonomy_relation(p.predicate):
                    return "wrong_question_aspect"
            elif request.aspect in {("what", "definition"), ("what", "overview")} and p.kind == "relation":
                typed_overview = (request.aspect == ("what", "overview") and not inverse_type
                                  and overview_relation(p.predicate, request.language))
                if not definition_relation(p.predicate, p.value, request.language) and not typed_overview:
                    return "wrong_question_aspect"
            else:
                if request.aspect in REVERSE_ASPECTS and p.kind != "relation":
                    return "wrong_question_aspect"
                if request.aspect == MILK_TYPE and p.kind == "relation" and not milk_value(p.predicate, p.value, key):
                    return "wrong_question_aspect"
                allowed = attribute_keys if p.kind == "attribute" else relation_keys
                label = key(p.predicate) if p.kind == "attribute" else key(p.predicate).replace("_", " ")
                if label not in allowed:
                    return "wrong_question_aspect"
            return None
        if claim.rule == TAXONOMY_CHAIN:
            node = claim.subject
            visited = {node}
            if (request.aspect != PACK_CLASSIFICATION or claim.predicate != "taxonomy"
                    or claim.value != request.condition):
                return "wrong_question_aspect"
            for item in premises:
                source = dict(item.sources)
                url = urlsplit(source.get("source_url", ""))
                if (item.kind != "relation" or not taxonomy_relation(item.predicate)
                        or item.subject != node or item.value in visited
                        or not source.get("origin") or not source.get("title")
                        or url.scheme != "https" or not url.hostname or url.username or url.password):
                    return "invalid_taxonomy"
                node = item.value
                visited.add(node)
            return None if node == claim.value else "invalid_taxonomy"
        if claim.rule == TAXONOMY and request.aspect == CLASSIFICATION:
            if len(premises) != 2 or claim.predicate != "taxonomy":
                return "invalid_taxonomy"
            a, b = premises
            if (a.kind != "relation" or b.kind != "relation"
                    or not taxonomy_relation(a.predicate) or not taxonomy_relation(b.predicate)
                    or claim.subject != a.subject or key(a.value) != key(b.subject) or claim.value != b.value
                    or len({key(a.subject), key(a.value), key(b.value)}) != 3):
                return "invalid_taxonomy"
            return None
        return "unsupported_rule"

    passed, rejected, reasons = [], [], []
    for claim in draft.claims:
        reason = check(claim)
        if reason is None:
            if claim not in passed:
                passed.append(claim)
        else:
            rejected.append(claim)
            if reason not in reasons:
                reasons.append(reason)
    if reasons:
        return Verdict("rejected", rejected=tuple(rejected), reasons=tuple(reasons))
    return Verdict("audited", claims=tuple(passed))

def inspect_direct_relation(request, evidence, draft, denials):
    """Independently verify direction, exact predicate family, polarity and provenance."""
    from .direct_fact import predicate_role, traceable
    from .topic_resolution import surface
    family = request.condition_auxiliary
    if not request.condition or not family:
        return Verdict("rejected", reasons=("invalid_contract",))
    def relevant(item):
        role = predicate_role(request.language, item.predicate)
        return (item.kind == "relation" and item.language == request.language
                and item.subject == request.entity and role is not None and role[0] == family
                and surface(item.value,request.language) == surface(request.condition,request.language)
                and (not role[1] or item.negative))
    if not all(relevant(i) for i in evidence):
        return Verdict("rejected",rejected=draft.claims,reasons=("wrong_topic_or_language",))
    def denied(item):
        # A denial is a veto, not a negative fact. Compare semantic predicate
        # and both endpoints, including the same assertion's original label.
        for lang,sub,pred,val in denials:
            role=predicate_role(lang,pred)
            if (lang==request.language and sub==key(item.subject)
                    and surface(val,lang)==key(surface(item.value,lang))
                    and (pred==key(item.predicate) or (role and role[0]==family)
                         or (pred=="taxonomy" and family in {"type","membership"}))):
                return True
        return False
    if any(denied(i) for i in evidence):
        return Verdict("rejected",rejected=draft.claims,reasons=("denied_by_anti_graph",))
    if len({i.negative for i in evidence})>1:
        return Verdict("rejected",rejected=draft.claims,reasons=("contradictory_evidence",))
    if not evidence or not draft.claims:
        return Verdict("gap",reasons=("missing_evidence",))
    # Do not publish a verdict on an anonymous legacy relation. Unknown
    # provenance remains visible as a knowledge gap, not as falsehood.
    if not all(traceable(dict(i.sources)) for i in evidence):
        return Verdict("rejected",rejected=draft.claims,reasons=("unverified_relation_origin",))
    expected={Claim(NEGATIVE_RELATION if i.negative else RELATION,i.subject,i.predicate,i.value,(i.id,)) for i in evidence}
    if set(draft.claims)!=expected:
        return Verdict("rejected",rejected=draft.claims,reasons=("claim_differs_from_evidence",))
    return Verdict("audited",claims=draft.claims)


def inspect_quantified(request, evidence, draft, denials):
    """Independently verify one quantified proposition from exact typed premises.

    Paths must be directed. A counterexample needs a documented witness,
    two applicable properties and an explicit exclusion, never a missing edge.
    Diet is separate from type-of and cannot propagate through taxonomy.
    """
    def reject(reason):
        return Verdict("rejected", reasons=(reason,))
    if (not isinstance(draft,Draft) or draft.request != request or request.aspect != ("check", "quantifier")
            or len(draft.claims) != 1 or len(evidence) > LIMIT or denials is None):
        return reject("invalid_contract")
    claim = draft.claims[0]
    if (not isinstance(claim,Claim) or claim.rule != "quantified_membership" or claim.subject != request.entity
            or claim.value != request.condition or claim.subject == claim.value
            or claim.predicate not in {"all_members", "not_all_members", "some_members", "no_members"}):
        return reject("invalid_claim")
    indexed = {e.id: e for e in evidence}
    if len(indexed) != len(evidence) or len(set(claim.evidence_ids)) != len(claim.evidence_ids):
        return reject("invalid_evidence_snapshot")
    used = [indexed.get(i) for i in claim.evidence_ids]
    if not used or any(e is None for e in used):
        return reject("missing_premise")
    negative = {assertion(e.language,e.subject,e.predicate,e.value) for e in evidence if e.negative}
    blocked = negative | denials
    for e in used:
        src = dict(e.sources)
        url = urlsplit(src.get("source_url", ""))
        if (e.language != request.language or e.kind != "relation" or e.negative
                or not src.get("origin") or not src.get("title") or url.scheme != "https"
                or not url.hostname or url.username or url.password):
            return reject("unverified_relation_origin")
        if assertion(e.language,e.subject,e.predicate,e.value) in blocked:
            return reject("contradictory_evidence")
    if assertion(request.language,claim.subject,claim.predicate,claim.value) in denials:
        return reject("denied_by_anti_graph")
    if claim.predicate == "all_members" and assertion(request.language,claim.subject,"taxonomy",claim.value) in blocked:
        return reject("contradictory_evidence")
    # Derive reachability independently of TECHNIC's proposal and only from
    # the stated premises. Return the exact evidence IDs used by the proof.
    def paths(start, finish, *, diet=False, reflexive=False):
        if start == finish:
            return [frozenset()] if reflexive else []
        if assertion(request.language,start,"taxonomy",finish) in blocked:
            return []
        result=[]; frontier=[(start,frozenset(),frozenset({start}))]
        while frontier:
            node, ids, visited = frontier.pop()
            if len(ids) == 4: continue
            for e in used:
                if e.subject != node or e.value in visited: continue
                if not taxonomy_relation(e.predicate) and not (diet and not ids and e.predicate == "diet_class" and e.value == finish):
                    continue
                next_ids=ids | {e.id}
                if e.value == finish: result.append(next_ids)
                elif taxonomy_relation(e.predicate): frontier.append((e.value,next_ids,visited | {e.value}))
        return result
    a,b,w=claim.subject,claim.value,request.condition_auxiliary
    expected=set(claim.evidence_ids)
    valid=False
    if claim.predicate == "all_members":
        valid=not w and any(ids==expected for ids in paths(a,b))
    elif claim.predicate == "some_members":
        valid=bool(w and w not in {a,b} and any(x|y==expected for x in paths(w,a) for y in paths(w,b,diet=True)))
    else:
        for e in used:
            if e.predicate != "disjoint_with": continue
            if assertion(e.language,e.value,e.predicate,e.subject) in blocked: continue
            for left,right in ((e.subject,e.value),(e.value,e.subject)):
                if claim.predicate == "no_members":
                    first=paths(a,left,reflexive=True)
                else:
                    if not w or w in {a,b}: continue
                    first=[x|y for x in paths(w,a) for y in paths(w,left,diet=True,reflexive=True)]
                second=paths(b,right,reflexive=True)
                if any(x|y|{e.id}==expected for x in first for y in second): valid=True
    if not valid:
        return reject("invalid_quantified_proof")
    # A directly asserted opposite membership of the witness or a proof of
    # the opposite conclusion invalidates the counterexample; not absence.
    if w and claim.predicate == "not_all_members":
        from runtime5.TECHNIC import taxonomy_path
        if taxonomy_path(w,b,evidence) or any(e.subject==w and e.value==b and not e.negative and e.predicate=="diet_class" for e in evidence):
            return reject("contradictory_evidence")
    return Verdict("audited", claims=(claim,))
