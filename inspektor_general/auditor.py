"""Check claims against the original evidence snapshot, not an analyst's text."""
from dataclasses import dataclass
from urllib.parse import urlsplit
from .explanation_contract import (
    ATTRIBUTE, RELATION, NEGATIVE_RELATION, DIRECT_RELATION, TAXONOMY, TAXONOMY_CHAIN, PACK_CLASSIFICATION, RELATED_DESCRIPTION, CLASSIFICATION, CONDITIONAL_CAUSE, LIMIT, Claim, Draft, assertion,
    MIXTURE_COMPONENT, MIXTURE_PRESENT, PRESENCE, PRESENCE_CHAIN, PRESENT,
    condition_matches, definition_relation, key, overview_relation, taxonomy_relation,
)

from .question_types import (REVERSE_ASPECTS, MILK_TYPE, COUNT_LABELS, count_value, milk_value,
                             PROVED_RELATIONS, USERS_OF, CONTENTS, NEGATIVE_RELATIONS)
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

    if request.aspect == ("check", "geometry_identity"):
        return inspect_geometry_dimension(request, evidence, draft, denials)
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
    from .user_definition import USER_DEFINITION, USER_DESCRIPTION, explicit_definition, valid_evidence
    from .definition_context import SHARED_FIELDS, RULES, classify, SUMMARY_DEFINITION, LEGACY_CONTEXT, overview_requires_context
    user_rules = {USER_DEFINITION, USER_DESCRIPTION}
    if request.aspect == ("what", "definition") and any(c.rule in user_rules for c in draft.claims if isinstance(c,Claim)):
        definitions = {(key(e.predicate),key(e.value)) for e in evidence
                       if not e.negative and e.subject == request.entity
                       and valid_evidence(e, request.language)
                       and explicit_definition(e.predicate,e.value,request.language)}
        if len(definitions)>1:
            return Verdict("rejected", rejected=draft.claims, reasons=("ambiguous_user_definition",))
        if any(not e.negative and e.subject == request.entity and
               ((e.kind=="attribute" and key(e.predicate) in attribute_keys
                  and (e.predicate not in SHARED_FIELDS or (classify(e,request.entity,request.language) or (None,))[0]==SUMMARY_DEFINITION))
                or (e.kind=="relation" and definition_relation(e.predicate,e.value,request.language)
                    and not valid_evidence(e,request.language))) for e in evidence):
            return Verdict("rejected", rejected=draft.claims, reasons=("existing_definition_has_priority",))

    def audit_identity(identity):
        language, subject, predicate, value = identity
        if (request.aspect == CONDITIONAL_CAUSE and language == request.language
                and subject == key(request.entity) and condition_matches(request, predicate)):
            return language, subject, request.condition, value
        # Treat spelling/number variants within the same queried predicate
        # as one denial. Generic membership is *not* a transitive type rule.
        if request.aspect in PROVED_RELATIONS | {USERS_OF}:
            label = key(predicate).replace("_", " ")
            if label in set(relation_keys) | NEGATIVE_RELATIONS.get(request.aspect, set()):
                return language, subject, request.aspect[1], value
        return identity

    negatives = {audit_identity(assertion(item.language, item.subject, item.predicate, item.value))
                 for item in evidence if item.negative}
    effective_denials = {audit_identity(item) for item in denials}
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
        from .direct_fact import traceable
        if claim.rule in {RELATION,TAXONOMY,RELATED_DESCRIPTION} and any(p.kind == "relation" and not traceable(dict(p.sources)) for p in premises):
            return "unverified_relation_origin"
        if claim.rule in RULES:
            if len(premises)!=1:
                return "wrong_question_aspect"
            p=premises[0]
            legacy_overview=(request.aspect==("what","overview") and claim.rule==LEGACY_CONTEXT
                             and overview_requires_context(p))
            if request.aspect!=("what","definition") and not legacy_overview:
                return "wrong_question_aspect"
            accepted=classify(p,request.entity,request.language)
            if not accepted or (claim.rule,claim.value)!=accepted or (claim.subject,claim.predicate)!=(p.subject,p.predicate):
                return "invalid_definition_context"
            return None
        if claim.rule in user_rules:
            if request.aspect not in {("what", "definition"),("what","overview")} or len(premises)!=1:
                return "wrong_question_aspect"
            p=premises[0]
            if (not valid_evidence(p, request.language) or p.subject != request.entity
                    or (claim.subject,claim.predicate,claim.value)!=(p.subject,p.predicate,p.value)):
                return "invalid_user_definition"
            expected_rule=USER_DEFINITION if explicit_definition(p.predicate,p.value,request.language) else USER_DESCRIPTION
            if claim.rule!=expected_rule:
                return "invalid_user_definition"
            if claim.rule==USER_DESCRIPTION and request.aspect==("what","definition") and definitions:
                return "existing_definition_has_priority"
            return None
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
                    or overview_requires_context(desc)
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
            if request.aspect==("what","definition") and p.kind=="attribute" and key(p.predicate) in SHARED_FIELDS:
                # A forged stored_attribute claim may not bypass relevance.
                return "invalid_definition_context"
            if request.aspect==("what","overview") and overview_requires_context(p):
                # The analyst cannot upgrade a historical/untraceable
                # description into a verified ordinary attribute.
                return "invalid_definition_context"
            if request.aspect in COUNT_LABELS and not count_candidate(p):
                return "wrong_question_aspect"
            if ((claim.subject, claim.predicate, claim.value) != (p.subject, p.predicate, p.value)
                    or (claim.rule == ATTRIBUTE and p.kind != "attribute")
                    or (claim.rule == RELATION and p.kind != "relation")):
                return "claim_differs_from_evidence"
            if request.aspect in PROVED_RELATIONS:
                from .direct_fact import traceable
                endpoint = p.value if request.aspect in REVERSE_ASPECTS else p.subject
                if ((p.kind != "relation" and request.aspect != CONTENTS)
                        or endpoint != request.entity or not traceable(dict(p.sources))):
                    return "unverified_relation_origin"
            if request.aspect == CLASSIFICATION:
                if p.kind != "relation" or not taxonomy_relation(p.predicate):
                    return "wrong_question_aspect"
            elif request.aspect in {("what", "definition"), ("what", "overview")} and p.kind == "relation":
                if request.aspect == ("what","definition") and valid_evidence(p,request.language):
                    return "invalid_user_definition"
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

def inspect_geometry_dimension(request, evidence, draft, denials):
    """Different ambient spatial dimensions disprove exact geometric identity.

    This is not a rule for appearance, projection, similarity, or subclassing
    arbitrary non-geometric concepts. Both distinct, sourced dimensions are
    required, and a negative/denied premise vetoes the conclusion.
    """
    from .direct_fact import traceable
    if not request.condition or request.entity == request.condition or len(evidence) != 2 or len(draft.claims) != 1:
        return Verdict("rejected",reasons=("invalid_contract",))
    rows = {e.subject:e for e in evidence}
    if set(rows) != {request.entity,request.condition}:
        return Verdict("rejected",reasons=("wrong_topic_or_language",))
    a,b=rows[request.entity],rows[request.condition]
    if any(e.language!=request.language or e.kind!="attribute" or e.predicate!="dimension" or e.value not in {"2","3"}
           or e.negative or not traceable(dict(e.sources)) for e in (a,b)):
        return Verdict("rejected",reasons=("wrong_question_aspect",))
    # Match the exact bundled reference rows (including the recorded source),
    # not a caller-provided dimension or a substituted evidence identifier.
    from .geometry_reference import load, snapshot
    pack=load()
    if pack is None:return Verdict("rejected",reasons=("missing_evidence",))
    _,trusted=snapshot(pack,request.language)
    if any(e not in trusted for e in (a,b)):
        return Verdict("rejected",reasons=("unverified_relation_origin",))
    if a.value==b.value:return Verdict("gap",reasons=("missing_evidence",))
    expected=Claim("geometry_dimension_distinction",request.entity,"different_spatial_dimension",request.condition,(a.id,b.id))
    if draft.claims!=(expected,):return Verdict("rejected",reasons=("claim_differs_from_evidence",))
    if any(assertion(e.language,e.subject,e.predicate,e.value) in denials for e in (a,b)) or assertion(request.language,expected.subject,expected.predicate,expected.value) in denials:
        return Verdict("rejected",reasons=("denied_by_anti_graph",))
    return Verdict("audited",claims=(expected,))


def inspect_direct_relation(request, evidence, draft, denials):
    """Independently verify direction, exact predicate family, polarity and provenance."""
    from .direct_fact import predicate_role, traceable
    from .topic_resolution import surface
    family = request.condition_auxiliary
    if not request.condition or not family:
        return Verdict("rejected", reasons=("invalid_contract",))
    def relevant(item):
        role = predicate_role(request.language, item.predicate, family)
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
            role=predicate_role(lang,pred,family)
            if (lang==request.language and sub==key(item.subject)
                    and surface(val,lang)==key(surface(item.value,lang))
                    and (pred==key(item.predicate) or (role and role[0]==family)
                         or (pred=="taxonomy" and family in {"type","membership","taxonomy"}))):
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
            or len(draft.claims) != 1 or len(evidence) > 512 or denials is None):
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
    if not used or len(used)>LIMIT or any(e is None for e in used):
        return reject("missing_premise")
    negative = {assertion(e.language,e.subject,e.predicate,e.value) for e in evidence if e.negative}
    blocked = negative | denials
    for e in used:
        src = dict(e.sources)
        url = urlsplit(src.get("source_url", ""))
        if (e.language != request.language or e.kind != "relation" or (e.negative and (claim.predicate != "not_all_members" or not taxonomy_relation(e.predicate)))
                or key(src.get("verification_status","")) in {"user_asserted","unverified_input","unverified","unknown"}
                or not src.get("origin") or not src.get("title") or url.scheme != "https"
                or not url.hostname or url.username or url.password):
            return reject("unverified_relation_origin")
        if assertion(e.language,e.subject,e.predicate,e.value) in (denials if e.negative else blocked):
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
                if e.negative or e.subject != node or e.value in visited: continue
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
        if claim.predicate=="not_all_members" and w and w not in {a,b}:
            for e in used:
                if e.negative and taxonomy_relation(e.predicate) and (e.subject,e.value)==(w,b):
                    if any(ids|{e.id}==expected for ids in paths(w,a)):valid=True
                if not e.negative and e.predicate=="distinct_individual_from" and {e.subject,e.value}=={w,b}:
                    if assertion(e.language,e.value,e.predicate,e.subject) in blocked:continue
                    if any(x|y|{e.id}==expected for x in paths(w,a) for y in paths(b,a)):valid=True
        for e in used:
            if e.negative or e.predicate != "disjoint_with": continue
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
    # Reject an explicitly incompatible positive path. Do not interpret
    # unrelated categories or absent reverse edges as exclusion.
    from runtime5.TECHNIC import taxonomy_path
    from functools import lru_cache
    @lru_cache(maxsize=4096)
    def reaches(x,y):
        return x==y or bool(taxonomy_path(x,y,evidence))
    def belongs(x,y):
        return reaches(x,y) or any(e.subject==x and e.predicate=="diet_class" and e.value==y and not e.negative for e in evidence)
    for endpoint in {a,b,w} - {None}:
        for e in evidence:
            if e.negative and taxonomy_relation(e.predicate) and reaches(endpoint,e.subject) and reaches(endpoint,e.value):
                return reject("contradictory_evidence")
            if e.predicate=="disjoint_with" and not e.negative and belongs(endpoint,e.subject) and belongs(endpoint,e.value):
                return reject("contradictory_evidence")
    if claim.predicate=="all_members":
        for e in evidence:
            if e.predicate=="disjoint_with" and not e.negative and ((reaches(a,e.subject) and reaches(b,e.value)) or (reaches(a,e.value) and reaches(b,e.subject))):
                return reject("contradictory_evidence")
            # A descendant explicitly excluded from the target defeats a
            # universal, not merely the search for that descendant's path.
            if e.negative and taxonomy_relation(e.predicate) and reaches(e.subject,a) and reaches(b,e.value):
                return reject("contradictory_evidence")
            if e.predicate=="distinct_individual_from" and not e.negative and b in {e.subject,e.value}:
                other=e.value if b==e.subject else e.subject
                if reaches(other,a) and reaches(b,a):
                    return reject("contradictory_evidence")
        # A contrary descendant with a documented exclusion cannot be hidden
        # by a newly asserted universal superclass edge.
        for exclusion in (e for e in evidence if e.predicate=="disjoint_with" and not e.negative):
            for left,right in ((exclusion.subject,exclusion.value),(exclusion.value,exclusion.subject)):
                if not reaches(b,right):continue
                for candidate in {e.subject for e in evidence if taxonomy_relation(e.predicate) and not e.negative}:
                    if reaches(candidate,a) and reaches(candidate,left):
                        return reject("contradictory_evidence")
    return Verdict("audited", claims=(claim,))


# Professor's write gate. Unlike an explanation audit this checks an actual
# proposed new edge against the currently stored original article. It does
# not call Professor's extraction routine or accept its interpretation.
_PROFESSOR_VERBS = {
    "SK": {
        "is_a": r"je (?:druh|typ)",
        "patrí medzi": r"patr(?:í|ia) medzi",
        "obsahuje": r"obsahuj(?:e|ú)",
        "používa": r"použív(?:a|ajú)",
        "vytvára": r"vytvár(?:a|ajú)",
        "potrebuje": r"potrebuj(?:e|ú)",
        "žije v": r"ži(?:je|jú) v",
        "vyrába sa z": r"sa vyráb(?:a|ajú) z",
        "vyrába sa pomocou": r"sa vyráb(?:a|ajú) pomocou",
        "používa sa na": r"(?:sa (?:použív|využív)(?:a|ajú)|slúži(?:a)?) na",
        "vzniká procesom": r"vznik(?:á|ajú)(?: procesom)?",
    },
    "EN": {
        "is_a": r"(?:is|are) (?:a|an)(?: (?:type|kind|species) of)?",
        "contains": r"contains?",
        "uses": r"uses?",
        "produces": r"produces?",
        "requires": r"requires?",
        "lives in": r"lives? in",
        "made from": r"(?:is|are) made from",
        "made of": r"(?:is|are) made of",
        "produced using": r"(?:is|are) produced using",
        "used for": r"(?:is|are) used for",
        "forms through": r"(?:forms?|(?:is|are) formed) (?:by|through)",
    },
}
_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}
_PROFESSOR_FIELDS = {"formation", "zhrnutie", "definition", "definition_brief", "summary"}
_PROFESSOR_REL_FAMILIES = (
    {"is_a", "je druh", "is a type of", "is a kind of"},
    {"patri medzi", "belongs to"},
    {"obsahuje", "contains", "sklada sa z", "consists of"},
    {"vyraba sa z", "made from", "vyrobene z"},
    {"made of", "material of", "material"},
    {"vyraba sa pomocou", "produced using"},
    {"pouziva sa na", "pouziva sa", "vyuziva sa na", "used for", "is used for", "has use"},
    {"vznika procesom", "forms through", "formation process"},
    {"pouziva", "pouzivaju", "uses", "use"},
    {"vytvara", "produces"},
    {"potrebuje", "vyzaduje", "requires", "needs"},
    {"zije v", "lives in", "vyskytuje sa v", "found in"},
)


def _professor_family(relation):
    norm = key(relation)
    return next((family for family in _PROFESSOR_REL_FAMILIES if norm in family), {norm})


def _professor_material_member(body, subject_pattern, literal, relation, language):
    """Reconstruct the asserted list independently, including its scope.
    A process aid is never evidence that it is an ingredient or material.
    """
    import re
    if re.search(r"\b(?:not|never|may|might|usually|sometimes|only|or|nie|nikdy|môže|môžu|niekedy|najčastejšie|obvykle|bežne|iba|alebo)\b",body):
        return False
    if language=="SK":
        m=re.fullmatch(subject_pattern+r" (?:je (?:[^.!?;]{1,100}? )?)?"
                       r"(?:sa vyráb(?:a|ajú)|vyrában[ýáéí]|vyroben[ýáéí]) z (.+)",body)
        if not m:return False
        split=re.split(r"\s+(?:pomocou|s použitím)\s+",m[1],maxsplit=1)
        role,aid="vyrába sa z","vyrába sa pomocou"
        divider=r",\s*|\s+a\s+"
    else:
        m=re.fullmatch(subject_pattern+r" (?:is|are) (?:[^.!?;]{1,100}? )?"
                       r"(?:made|produced|brewed) (from|of) (.+)",body)
        if not m:return False
        split=re.split(r"\s+(?:using|with the aid of)\s+",m[2],maxsplit=1)
        role,aid="made "+m[1],"produced using"
        divider=r",\s*(?:and\s+)?|\s+and\s+"
    rows=[(role,s.strip()) for s in re.split(divider,split[0])]
    if len(split)==2:rows.extend((aid,s.strip()) for s in re.split(divider,split[1]))
    if language=="EN":
        rows=[(r,re.sub(r"^(?:a|an|the)\s+","",s)) for r,s in rows]
    if len(rows)>8 or any(not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,6}",s,re.UNICODE)
                          for _,s in rows):
        return False
    return len({name for role_name,name in rows if role_name == relation}) if (relation,literal) in rows else 0



def _professor_definition_claims(body, subject_pattern, language):
    """Independently reconstruct the class and use claims from the full
    stored sentence. Do not rely on Professor's proposed split.
    """
    import re
    # Delimit the explicit copula and the use modifier before validating
    # the constituent names. A prepositional class can change the referent
    # (a drawing OF a device), so it is held for review.
    if language == "SK":
        prefix = re.match(subject_pattern + r" (?:je|sú) ", body)
        modifier = r"(?: slúžiac[iae] na | použív(?:aný|aná|ané|aní) na |, (?:ktorý|ktorá|ktoré|ktorí) (?:slúž(?:i|ia)|sa použív(?:a|ajú)) na )"
        use = "používa sa na"
        unsafe = set("a i aj alebo nie nikdy nijaký žiadny žiadna každý každá iný iná iné nemôže môže môžu mohol mohli zvyčajne obvykle bežne najčastejšie niekedy iba len výlučne ak keď pokiaľ pretože hoci ale pričom ktorý ktorá ktoré ktorí ktorého ktorých sa je sú má majú nemusí musia môžeš určené používané používaný používaná slúžiace slúžiaca slúžiaci podľa predtým býva".split())
        class_extra = set("na v vo z zo od do pre pri po k ku s so bez podľa môj moja moje tvoj tvoja tvoje jeho jej ich názov pomenovanie označenie symbol skratka".split())
    else:
        prefix = re.match(subject_pattern + r" (?:is (?:a|an)|are) (?:(?:type|kind|species) of )?", body)
        modifier = r"(?: used for |,? (?:which|that) (?:is|are) used for )"
        use = "used for"
        unsafe = set("and or not never no none neither either all every each any another other cannot may might can could usually sometimes typically normally only solely if when unless because although but while that which who is are was were has have must should used intended designed formerly perhaps possibly based".split())
        class_extra = set("of for in on at from to with by without as a an the my your our their his her name term label symbol abbreviation".split())
    if not prefix:
        return None
    remainder = body[prefix.end():]
    split = re.split(modifier, remainder)
    if len(split) == 1:
        return None
    if len(split) != 2:
        return ()
    kind, purpose = split
    if (not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,3}", kind)
            or not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,7}", purpose)
            or set(kind.split()) & (unsafe | class_extra)
            or set(purpose.split()) & unsafe
            or kind in {"druh","typ","type","kind","species"}):
        return ()
    return (("is_a", kind), (use, purpose))

def audit_professor_relationship(graph, language, proposal, *, anti_graph_path=None):
    """Return (reason, edge_or_none). Only explicit sourced assertions with
    safe identity and no known conflict become graph edges.

    This proves support in a saved article, not independent factual truth.
    Never create new topic identities, waive denial or accept an ambiguous
    label merely because a proposal repeated.
    """
    import re
    from urllib.parse import unquote
    from .topic_resolution import exact, exact_label_matches, qualified_candidates, spelling_equivalent
    from runtime5.TECHNIC import _attributes, _edges
    from runtime5.kg_quality_review import quarantine_records
    from runtime5.envoy_normalizer_5 import article_lead, complete_article_excerpt, disambiguation_intro
    required = {"language", "source", "relation", "target", "literal_target",
                "attribute", "evidence", "condition", "provenance"}
    if (language not in _PROFESSOR_VERBS or not isinstance(proposal, dict)
            or set(proposal) != required or proposal.get("language") != language
            or not all(isinstance(proposal[k], str) for k in required - {"provenance"})
            or not isinstance(proposal["provenance"], dict)):
        return "invalid_contract", None
    subject, relation, target = (proposal[k] for k in ("source", "relation", "target"))
    verb = _PROFESSOR_VERBS[language].get(relation)
    field = proposal["attribute"]
    if relation in {"je","is"}:
        return "copula_needs_review", None
    if not verb or field not in _PROFESSOR_FIELDS or subject not in graph.entities:
        return "invalid_contract", None
    # Short chemical notation is case-sensitive and cannot safely use this casefolded grammar.
    if any(re.fullmatch(r"[a-z]{1,2}", exact(name)) for name in (subject, target)):
        return "notation_needs_typed_reference", None
    edges = _edges(graph)
    source_attrs = _attributes(graph.entities[subject])
    source_name = source_attrs.get("nazov") or source_attrs.get("name") or subject
    if not isinstance(source_name, str) or not spelling_equivalent(subject, source_name):
        return "ambiguous_source", None
    if exact_label_matches(source_name, graph.entities, edges, language) != [subject]:
        return "ambiguous_source", None
    if qualified_candidates(source_name, graph.entities, language):
        return "ambiguous_source", None
    stored = source_attrs.get(field)
    if isinstance(stored, dict):
        text = stored.get("text")
        metadata = stored
    else:
        text = stored
        metadata = source_attrs.get(field + "_provenance")
    if (not isinstance(text, str) or not 0 < len(text) <= 4000
            or not isinstance(metadata, dict)
            or metadata.get("status") in tuple(_INACTIVE) or metadata.get("negated") is True
            or metadata.get("polarity") == "negative"):
        return "missing_source", None
    source = {k: metadata.get(k) for k in ("origin", "article_title", "source_url")}
    if (source != proposal["provenance"] or not all(isinstance(v, str) and v.strip() for v in source.values())
            or key(source["origin"]) not in {"wikipedia", "wikipedia / envoy", "wikipedia/envoy"}
            or exact(source["article_title"]) not in {exact(subject), exact(source_name)}):
        return "missing_or_changed_source", None
    try:
        parts = urlsplit(source["source_url"])
    except (TypeError, ValueError):
        return "invalid_source_url", None
    if (parts.scheme != "https" or parts.netloc != language.lower() + ".wikipedia.org"
            or parts.fragment or parts.username or parts.password):
        return "invalid_source_url", None
    if parts.path.startswith("/wiki/"):
        if parts.query or exact(unquote(parts.path[6:]).replace("_", " ")) != exact(source["article_title"]):
            return "source_topic_mismatch", None
    elif parts.path != "/w/index.php" or not re.fullmatch(r"curid=[1-9][0-9]*", parts.query):
        return "invalid_source_url", None
    if field == "zhrnutie" and not isinstance(stored, dict) and source_attrs.get("stav") != "obohatené_cez_envoy":
        return "unscoped_source", None
    lead = article_lead(text)
    if disambiguation_intro(lead) or complete_article_excerpt(lead, len(lead)) != lead:
        return "incomplete_or_ambiguous_source", None
    sentences = tuple(s.strip() for s in re.split(r"(?<=[.!?])\s+", lead.strip()))
    evidence = proposal["evidence"]
    if evidence not in sentences or not evidence.endswith(".") or len(evidence) > 300:
        return "evidence_changed", None
    if proposal["condition"]:
        return "conditional_needs_review", None
    # Match exact identities first; a one-hop alias needs independent
    # source support and must preserve the literal grammatical form.
    material_relation = relation in {"vyrába sa z","vyrába sa pomocou","made from","made of","produced using"}
    literal = exact(proposal["literal_target"])
    from .grammar_forms import known_matches, literal_matches, material_hint
    matches = known_matches(literal,graph.entities,edges,language,relation)
    alias_proof = {}
    if not matches:
        from .professor_aliases import resolve_alias
        from runtime5.TECHNIC import ALIASES, _node
        names = {e["source"] for e in edges if _node(e["relation"]) in ALIASES
                 and literal_matches(literal,e["source"],language,relation)}
        candidates = [result for name in sorted(names)
                      if (result := resolve_alias(graph.entities, edges, language, subject, relation, name))]
        if len(candidates)==1:
            target_key, alias_proof = candidates[0]
            matches = [target_key]
    if len(matches) != 1 or qualified_candidates(target, graph.entities, language):
        return "unbound_target", None
    target_key = matches[0]
    target_label = _attributes(graph.entities[target_key]).get("nazov") or _attributes(graph.entities[target_key]).get("name") or target_key
    if not isinstance(target_label,str) or qualified_candidates(target_label,graph.entities,language):
        return "unbound_target", None
    # The proposal name may retain the literal or legacy display hint.
    # An arbitrary different target cannot vouch for a real entity.
    hints={literal,exact(target_key),exact(target_label)}
    if alias_proof:
        hints.add(exact(alias_proof["alias_name"]))
    if material_relation:
        hints.add(exact(material_hint(literal,language)))
    if relation=="vzniká procesom" and language=="SK":
        first,sep,rest=literal.partition(" ")
        if first.endswith("ciou"):hints.add(first[:-4]+"cia"+sep+rest)
        elif first.endswith("cie"):hints.add(first[:-3]+"cia"+sep+rest)
    if exact(target) not in hints:
        return "proposed_target_mismatch", None
    from professor.content_quality import classify_content
    from professor.technic_explanation import is_topic_fragment
    kinds = classify_content(graph,language)
    if (subject in kinds or target_key in kinds or is_topic_fragment(target_key,language)):
        return "non_topic_endpoint", None
    if subject == target_key:
        return "self_relation", None
    literal = exact(proposal["literal_target"])
    if not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,7}", literal, re.UNICODE):
        return "invalid_target", None
    target_attrs = _attributes(graph.entities[target_key])
    target_label = target_attrs.get("nazov") or target_attrs.get("name") or target_key
    if not isinstance(target_label, str) or not spelling_equivalent(target_key, target_label):
        return "unbound_target", None
    permitted = {exact(alias_proof["alias_name"])} if alias_proof else {exact(target_key), exact(target_label)}
    if not any(literal_matches(literal,label,language,relation) for label in permitted):
        return "unbound_literal_target", None
    subject_pattern = "(?:" + "|".join(re.escape(x) for x in {exact(subject), exact(source_name)}) + ")"
    if language=="EN":
        subject_pattern = r"(?:(?:a|an|the) )?" + subject_pattern
    target_pattern = re.escape(literal)
    if language == "EN":
        target_pattern = r"(?:(?:a|an|the) )?" + target_pattern
    body = exact(evidence[:-1])
    relative = (r"(?:, (?:ktorý|ktorá|ktoré|ktorí|ktorej|ktorého|ktorých) [^.!?]+)?" if language == "SK"
                else r"(?:, (?:which|who|that) [^.!?]+)?")
    member_count = _professor_material_member(body,subject_pattern,literal,relation,language) if material_relation else 0
    definition_claims = _professor_definition_claims(body, subject_pattern, language)
    if definition_claims is not None:
        # A recognized compound may only prove its two independently parsed
        # endpoints, not an arbitrary suffix or the entire definition.
        if (relation,literal) not in definition_claims:
            return "claim_differs_from_evidence", None
    elif not (member_count
              or re.fullmatch(subject_pattern + r" (?:" + verb + r") " + target_pattern + relative, body)):
        return "claim_differs_from_evidence", None
    if any(w in literal.split() for w in {"a","alebo","and","or","not","never","nie","nikdy","môže","may","might","usually","sometimes","iba","only"}):
        return "ambiguous_target", None
    if language == "SK" and relation == "vzniká procesom" and " procesom " not in body and not literal.split()[0].endswith("ciou"):
        return "claim_differs_from_evidence", None
    # Opposing statements may use a different grammatical form of the same
    # name. Check all bounded forms, not just the first literal spelling.
    from .grammar_forms import grammatical_forms
    conflicting_forms={literal}
    for label in permitted | {exact(target_key),exact(target_label)}:
        conflicting_forms.update(grammatical_forms(label,language,relation))
    conflict_pattern=r"(?<!\w)(?:" + "|".join(re.escape(word) for word in sorted(conflicting_forms)) + r")(?!\w)"
    # Alternate stored passages can support a candidate, but cannot be used
    # to evade a contradictory/modally qualified statement in another
    # active field. Treat such a conflict as a review gap, never as proof.
    conflict_sentences = [(sentence, False) for sentence in sentences]
    for other_field in sorted(_PROFESSOR_FIELDS - {field}):
        record = source_attrs.get(other_field)
        other_text = record.get("text") if isinstance(record, dict) else record
        other_meta = record if isinstance(record, dict) else source_attrs.get(other_field+"_provenance")
        if (not isinstance(other_text, str) or not 0 < len(other_text) <= 4000
                or (isinstance(other_meta, dict) and other_meta.get("status") in tuple(_INACTIVE))):
            continue
        other_lead = article_lead(other_text)
        if disambiguation_intro(other_lead):
            continue
        negative_meta = isinstance(other_meta, dict) and (
            other_meta.get("negated") is True or other_meta.get("polarity") == "negative")
        conflict_sentences.extend((s.strip(), negative_meta)
                                  for s in re.split(r"(?<=[.!?])\s+", other_lead.strip())
                                  if s.strip().endswith("."))
    for sentence, negative_meta in conflict_sentences:
        s = exact(sentence)
        if not re.match(subject_pattern + r" ", s):
            continue
        if relation in {"vzniká procesom", "forms through"} and re.search(
                r"\b(?:vtedy, keď|len keď|iba ak|when|only if|only when)\b", s):
            return "conditional_needs_review", None
        if negative_meta and re.search(conflict_pattern, s):
            return "contradictory_or_modal_source", None
        if definition_claims and re.search(conflict_pattern, s) and re.search(
                r"\b(?:neslúžiac[iae]|nepoužívan[ýáéí]|iba|len|výlučne|zvyčajne|obvykle|bežne|najčastejšie|niekedy|ak|keď|only|solely|usually|sometimes|typically|normally|if|when|unless)\b",s):
            return "contradictory_or_modal_source", None
        if (re.search(conflict_pattern, s)
                and re.search(r"\b(?:not|never|cannot|may|might|nie|nikdy|neobsahuje|nepatrí|nevzniká|nepoužíva|nežije|nevyrába|nepotrebuje|nevytvára|neslúži|môže|nemôže)\b", s)):
            return "contradictory_or_modal_source", None
    family = _professor_family(relation)
    from sirius_paths import DATA_ROOT
    try:
        denials = read_anti_graph(anti_graph_path or DATA_ROOT / "anti_graph.json")
        quarantined = quarantine_records({"quality_quarantine": getattr(graph, "quality_quarantine", [])})
    except (OSError, ValueError, TypeError):
        return "denial_registry_unavailable", None
    identities = {target_key}
    if alias_proof:
        identities.add(alias_proof["alias_name"])
        alias_name = alias_proof["alias_name"]
        alias_kinds = {"alias", "synonymum", "canonical"}
        if any(assertion(language, alias_name, label, target_key) in denials for label in alias_kinds):
            return "denied_by_anti_graph", None
        if any(item["kind"] == "relation" and
               all(isinstance(item["record"].get(k),str) for k in ("source","target","relation")) and
               key(item["record"].get("source","")) == key(alias_name) and
               key(item["record"].get("target","")) == key(target_key) and
               key(item["record"].get("relation","")) in alias_kinds for item in quarantined):
            return "quarantined_assertion", None
    if any(assertion(language, subject, label, identity) in denials for label in family for identity in identities):
        return "denied_by_anti_graph", None
    def same(edge):
        return (all(isinstance(edge.get(k),str) for k in ("source","relation","target"))
                and key(edge["source"]) == key(subject)
                and key(edge["target"]) in {key(identity) for identity in identities}
                and key(edge["relation"]) in family)
    if any(item["kind"] == "relation" and same(item["record"]) for item in quarantined):
        return "quarantined_assertion", None
    matching = [e for e in edges if same(e)]
    if any(e.get("negated") is True or e.get("polarity") == "negative"
           or e.get("status") in tuple(_INACTIVE) for e in matching):
        return "conflicting_record", None
    if any(key(e["target"]) == key(target_key) for e in matching):
        return "already_stored", None
    # An asserted class cannot be its own descendant.
    if relation in {"is_a", "patrí medzi"}:
        todo, visited = [target_key], set()
        while todo:
            node = todo.pop()
            if key(node) == key(subject):
                return "membership_cycle", None
            if node in visited:
                continue
            visited.add(node)
            if len(visited)>256:
                return "membership_path_limit", None
            todo.extend(e["target"] for e in edges
                        if e["source"] == node and key(e["relation"]) in ({"is_a","je druh","is a type of","is a kind of","patri medzi","belongs to"})
                        and e.get("status") not in tuple(_INACTIVE) and not e.get("negated")
                        and e.get("polarity") != "negative")
    return "audited", {
        "source": subject, "relation": relation, "target": target_key,
        **source, "evidence": evidence, "source_attribute": field,
        "verification_status": "supported_by_stored_source",
        "professor_rule": "explicit_stored_sentence_v1",
        **alias_proof,
        **({"source_list_size": str(member_count)} if member_count > 1 else {}),
    }
