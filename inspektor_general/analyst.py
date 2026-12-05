"""Propose structured claims, without side effects or rendering."""
from .explanation_contract import (
    ATTRIBUTE, RELATION, TAXONOMY, CLASSIFICATION, LIMIT, Claim, Draft, key, taxonomy_relation,
)

from .question_types import PRODUCTS_FROM

def propose(request, evidence, *, excluded=(), direct_only=False):
    blocked = set(excluded)
    positive = tuple(item for item in evidence if not item.negative)
    if request.aspect == PRODUCTS_FROM:
        direct = [item for item in positive if item.kind == "relation" and key(item.value) == key(request.entity)]
    else:
        direct = [item for item in positive if key(item.subject) == key(request.entity)]
    claims = []

    def add(claim):
        if claim not in blocked and claim not in claims and len(claims) < LIMIT:
            claims.append(claim)

    for item in direct:
        if request.aspect != CLASSIFICATION or (item.kind == "relation" and taxonomy_relation(item.predicate)):
            add(Claim(ATTRIBUTE if item.kind == "attribute" else RELATION,
                      item.subject, item.predicate, item.value, (item.id,)))
    if request.aspect == CLASSIFICATION and not direct_only:
        for first in direct:
            if not taxonomy_relation(first.predicate):
                continue
            for second in positive:
                if (taxonomy_relation(second.predicate) and key(first.value) == key(second.subject)
                        and len({key(first.subject), key(first.value), key(second.value)}) == 3):
                    add(Claim(TAXONOMY, first.subject, "taxonomy", second.value, (first.id, second.id)))
    return Draft(request, tuple(claims), () if claims else ("missing_evidence",))
