"""Propose structured claims, without side effects or rendering."""
from .explanation_contract import (
    ATTRIBUTE, RELATION, NEGATIVE_RELATION, DIRECT_RELATION, TAXONOMY, RELATED_DESCRIPTION, CLASSIFICATION, LIMIT, Claim, Draft, key, taxonomy_relation,
)

from .question_types import REVERSE_ASPECTS

def propose(request, evidence, *, excluded=(), direct_only=False):
    blocked = set(excluded)
    if request.aspect == DIRECT_RELATION:
        claims=tuple(Claim(NEGATIVE_RELATION if item.negative else RELATION, item.subject, item.predicate, item.value, (item.id,))
                     for item in evidence if item.kind == "relation"
                     and Claim(NEGATIVE_RELATION if item.negative else RELATION, item.subject, item.predicate, item.value, (item.id,)) not in blocked)
        return Draft(request, claims, () if claims else ("missing_evidence",))
    from .direct_fact import traceable
    positive = tuple(item for item in evidence if not item.negative and
                     (item.kind != "relation" or traceable(dict(item.sources))))
    if request.aspect in REVERSE_ASPECTS:
        direct = [item for item in positive if item.kind == "relation" and key(item.value) == key(request.entity)]
    else:
        direct = [item for item in positive if key(item.subject) == key(request.entity)
                  or (request.aspect == ("what", "overview") and item.kind == "relation"
                      and key(item.value) == key(request.entity) and taxonomy_relation(item.predicate))]
    claims = []

    def add(claim):
        if claim not in blocked and claim not in claims and len(claims) < LIMIT:
            claims.append(claim)

    if request.aspect == ("what", "definition"):
        from .user_definition import USER_DEFINITION, USER_DESCRIPTION, explicit_definition, valid_evidence
        from .definition_context import SHARED_FIELDS, classify, SUMMARY_DEFINITION, LEGACY_CONTEXT
        local = [item for item in direct if valid_evidence(item, request.language)]
        definitions = [item for item in local if explicit_definition(item.predicate,item.value,request.language)]
        shared=[(item,classified) for item in direct if (classified:=classify(item,request.entity,request.language))]
        explicit=[item for item in direct if item not in local and item.predicate not in SHARED_FIELDS]
        sourced=[(item,classified) for item,classified in shared if classified[0]==SUMMARY_DEFINITION]
        # An explicit audited definition/typed relation takes precedence.
        # Keep a labelled historic context beside a type fact when available.
        if sourced:
            from .direct_fact import traceable
            verified=[item for item in explicit if item.kind=="attribute" or
                      (traceable(dict(item.sources)) and key(dict(item.sources).get("origin","")) not in {"user","pouzivatel"}
                       and dict(item.sources).get("verification_status") not in {"user_asserted","unverified_input","unverified"})]
            explicit=verified
        if explicit:
            for item in explicit:
                add(Claim(ATTRIBUTE if item.kind=="attribute" else RELATION,item.subject,item.predicate,item.value,(item.id,)))
            for item,classified in shared:
                if classified[0]==LEGACY_CONTEXT:
                    add(Claim(classified[0],item.subject,item.predicate,classified[1],(item.id,)))
        elif sourced:
            for item,classified in sourced:
                add(Claim(classified[0],item.subject,item.predicate,classified[1],(item.id,)))
        elif local:
            for item in definitions or local:
                add(Claim(USER_DEFINITION if definitions else USER_DESCRIPTION,
                          item.subject,item.predicate,item.value,(item.id,)))
        else:
            for item,classified in shared:
                add(Claim(classified[0],item.subject,item.predicate,classified[1],(item.id,)))
        return Draft(request,tuple(claims),() if claims else ("missing_evidence",))

    for item in direct:
        if request.aspect==("what","overview"):
            from .user_definition import USER_DEFINITION, USER_DESCRIPTION, explicit_definition, valid_evidence
            if valid_evidence(item,request.language):
                add(Claim(USER_DEFINITION if explicit_definition(item.predicate,item.value,request.language) else USER_DESCRIPTION,item.subject,item.predicate,item.value,(item.id,)))
                continue
            from .definition_context import overview_requires_context, classify, LEGACY_CONTEXT
            if overview_requires_context(item):
                accepted=classify(item,request.entity,request.language)
                if accepted and accepted[0]==LEGACY_CONTEXT:
                    add(Claim(LEGACY_CONTEXT,item.subject,item.predicate,accepted[1],(item.id,)))
                # Missing or rejected provenance is never upgraded through
                # the ordinary attribute path.
                continue
        if request.aspect != CLASSIFICATION or (item.kind == "relation" and taxonomy_relation(item.predicate)):
            add(Claim(ATTRIBUTE if item.kind == "attribute" else RELATION,
                      item.subject, item.predicate, item.value, (item.id,)))
    if request.aspect == ("what", "overview"):
        for link in direct:
            if (link.kind != "relation" or not taxonomy_relation(link.predicate)
                    or key(link.value) != key(request.entity) or key(link.subject) == key(request.entity)):
                continue
            relation_claim = Claim(RELATION, link.subject, link.predicate, link.value, (link.id,))
            if relation_claim not in claims:
                continue
            for desc in positive:
                if desc.kind == "attribute" and desc.subject == link.subject:
                    from .definition_context import overview_requires_context
                    if overview_requires_context(desc):
                        continue
                    add(Claim(RELATED_DESCRIPTION, desc.subject, desc.predicate, desc.value, (link.id, desc.id)))
    if request.aspect == CLASSIFICATION and not direct_only:
        for first in direct:
            if not taxonomy_relation(first.predicate):
                continue
            for second in positive:
                if (taxonomy_relation(second.predicate) and key(first.value) == key(second.subject)
                        and len({key(first.subject), key(first.value), key(second.value)}) == 3):
                    add(Claim(TAXONOMY, first.subject, "taxonomy", second.value, (first.id, second.id)))
    return Draft(request, tuple(claims), () if claims else ("missing_evidence",))
