"""Typed, bounded local proof candidates, not an authority to release answers.

Every proof carries original inventory records. The independent audit stage
must re-check provenance, direction, path and denials against a fresh snapshot.
"""
from collections import defaultdict, deque
import re
from dataclasses import dataclass
from .explanation_contract import key

MAX_HOPS=6
MAX_VISITED=256
MAX_PROOFS=16

@dataclass(frozen=True)
class Proof:
    subject: str
    predicate: str
    target: str
    rule: str
    negative: bool
    premises: tuple

# Only explicit equivalent typed predicates. In particular approximate shape,
# purpose, manufacture, part and class membership are never interchangeable.
_CONTAINS={'contains','obsahuje','contains_component'}
_PART={'part_of','component_of_mixture'}
_ALLOWED={'is_a','contains','present_in','approximate_shape','apparent_shape','base_shape','often_approximate_crown_shape','phase_of'}

def semantic(predicate):
    p=key(predicate)
    if p in _CONTAINS:return 'contains'
    if p in _PART:return p
    if p in _ALLOWED or p in {'mixture_present_in','disjoint_with'}:return p
    return None

def analyze(index, subject, predicate, target):
    """Return bounded candidate paths; missing evidence is never a negative."""
    a=index.resolve(subject); b=index.resolve(target)
    if not a or not b or a==b or predicate not in _ALLOWED:return ()
    rels=[]
    for r in index.records:
        if r.kind!='relation' or r.scope:continue
        x=index.resolve(r.subject); y=index.resolve(r.value); p=semantic(r.predicate)
        if not x or not y or x==y or p is None:continue
        rels.append((x,p,y,r))
    usable=[t for t in rels if not t[3].negative and t[3].traceable]
    adjacency=defaultdict(list); outbound=defaultdict(list)
    for x,p,y,r in usable:
        outbound[x].append((p,y,r))
        if p=='is_a':adjacency[x].append((y,r))
    def paths(root):
        found={root:()};todo=deque([root])
        while todo:
            x=todo.popleft()
            if len(found[x])>=MAX_HOPS:continue
            for y,r in adjacency[x]:
                if y in found:continue
                if len(found)>=MAX_VISITED:return None
                found[y]=found[x]+(r,);todo.append(y)
        return found
    out=[]
    def add(rule,negative,records):
        proof=Proof(a,predicate,b,rule,negative,tuple(records))
        if sum(p.negative==negative for p in out)<MAX_PROOFS//2 and proof not in out:out.append(proof)
    for x,p,y,r in rels:
        if (x,p,y)==(a,predicate,b) and r.traceable and r.negative:
            add('explicit_negative',True,(r,))
    for p,y,r in outbound[a]:
        if (p,y)==(predicate,b):
            add('direct',False,(r,))
    if predicate=='is_a':
        left=paths(a);right=paths(b)
        if left is None or right is None:return ()
        if b in left:
            add('membership_chain',False,left[b])
        for x,p,y,r in usable:
            if p!='disjoint_with':continue
            for u,v in ((x,y),(y,x)):
                if u in left and v in right:
                    add('disjoint_classes',True,left[u]+(r,)+right[v])
        # Exact source-backed geometric dimensions are incompatible in a
        # type judgement, not a claim about a view or physical resemblance.
        dims=defaultdict(list)
        for r in index.records:
            if r.layer=='geometry' and r.kind=='attribute' and r.predicate=='dimension' and r.traceable and not r.negative:
                d=index.resolve(r.subject)
                if d and r.value in {'2','3'}:dims[d].append(r)
        for x,lp in left.items():
            for y,rp in right.items():
                for dr in dims[x]:
                    for ds in dims[y]:
                        if dr.value!=ds.value:add('geometry_dimensions',True,lp+(dr,ds)+rp)
    elif predicate=='contains':
        for p,y,r in outbound[b]:
            if y==a and p in _PART:add('inverse_part',False,(r,))
    elif predicate=='present_in':
        for p,y,r in outbound[a]:
            if p!='component_of_mixture':continue
            for q,z,s in outbound[y]:
                if q=='mixture_present_in' and z==b:add('mixture_presence',False,(r,s))
    elif predicate=='phase_of':
        # Only an exact, sourced curated state sentence; not arbitrary prose
        # and never general identity or class equivalence.
        pattern=(r"(.+) je (.+) v (?:tuhom|kvapalnom|plynnom) skupenstve\."
                 if index.language=='SK' else r"(.+) is (.+) in its (?:solid|liquid|gaseous) state\.")
        for r in index.for_topic(a,traceable_only=True):
            if r.layer!='comparison' or r.predicate!='comparison_feature' or r.negative:continue
            match=re.fullmatch(pattern,r.value,re.I)
            if match and index.resolve(match[1])==a and index.resolve(match[2])==b:
                add('documented_phase',False,(r,))
    return tuple(out)


def _reviewed_membership_alias(index, token, names):
    """Allow a reviewed grammatical alias over an inert legacy homograph.

    A populated/typed local homograph or competing reviewed identity remains
    ambiguous. Old unsourced prose-fragment rows cannot prevent the reference
    alias from being used, and are never merged into its proof.
    """
    from . import classification_pack, geometry_reference, quantifier_reference
    from .grammar_forms import entity_form_matches
    from .topic_resolution import exact
    reviewed=set()
    for load in (classification_pack._load,geometry_reference.load,quantifier_reference.load):
        data=load()
        if data:
            for row in data[0].values():
                labels=row[index.language]
                if any(key(alias)==key(token) for alias in labels[1:]):
                    reviewed.add(labels[0])
    if len(reviewed)!=1:return None
    canonical=next(iter(reviewed))
    if canonical not in names or not entity_form_matches(token,canonical,index.language,"membership"):
        return None
    shadows=names-{canonical}
    if not shadows or any(exact(n)!=exact(token) for n in shadows):return None
    from .direct_fact import predicate_role
    shadow_keys={key(n) for n in shadows}
    for r in index.records:
        if r.layer!="kg" or not (key(r.subject) in shadow_keys or r.kind in {"relation","alias"} and key(r.value) in shadow_keys):
            continue
        if (r.traceable or r.negative or r.kind in {"alias","attribute"} or semantic(r.predicate)
                or predicate_role(index.language,r.predicate)):
            return None
    return canonical


def query(index, text, *, wrapped=False):
    """Recognize a bounded operator and exactly two unambiguous endpoints."""
    from .direct_fact import candidates, clean, clean_endpoint
    from .grammar_forms import resolve_entity_form
    lang=index.language
    raw=clean(text)
    if not raw or len(raw)>240:return None
    opts=set()
    rows=list(candidates(raw,lang,direct=not wrapped))
    # Explicit inverse component relation, not identity or class membership.
    # The containing subject may appear in the Slovak genitive.
    if lang == "SK":
        inverse = (r"(.+?) (nie je|je) (?:s[uú][cč]as[tť]ou|zlo[zž]kou|[cč]as[tť]ou) (.+)" if wrapped
                   else r"(nie je|je) (.+?) (?:s[uú][cč]as[tť]ou|zlo[zž]kou|[cč]as[tť]ou) (.+)")
        match = re.fullmatch(inverse, raw, re.I)
        if match:
            a, neg, b = match.groups() if wrapped else (match[2], match[1], match[3])
    else:
        inverse = (r"(.+?) (?:is|are) (not )?(?:a )?(?:component|part) of (.+)" if wrapped
                   else r"(?:is|are) (.+?) (not )?(?:a )?(?:component|part) of (.+)")
        match = re.fullmatch(inverse, raw, re.I)
        if match:
            a, neg, b = match.groups()
    if match:
        from .scoped_composition import resolve
        from .direct_fact import clean_endpoint
        if not (clean_endpoint(a,lang) and clean_endpoint(b,lang)):
            return None
        component, mixture = resolve(index,a), resolve(index,b,genitive=True)
        if component and mixture and component != mixture:
            negative = key(neg) == "nie je" if lang == "SK" else bool(neg)
            return mixture, "contains", component, negative, False
        return None

    if lang=='SK':
        pattern=(r"(.+) (ne)?nachádza sa v (.+)" if wrapped
                 else r"(ne)?nachádza sa (.+?) v (.+)")
        match=re.fullmatch(pattern,raw,re.I)
        if match:
            a,neg,b=match.groups() if wrapped else (match[2],match[1],match[3])
            rows.append((a,'presence',b,bool(neg)))
    else:
        pattern=(r"(.+) is (not )?present in (.+)" if wrapped
                 else r"is (.+?) (not )?present in (.+)")
        match=re.fullmatch(pattern,raw,re.I)
        if match:rows.append((match[1],'presence',match[3],bool(match[2])))
    from functools import lru_cache
    labels=None
    @lru_cache(maxsize=256)
    def resolve(term,role=None):
        nonlocal labels
        token=clean_endpoint(term,lang)
        if not token:return None
        raw_term=term.strip()
        if re.fullmatch(r'[A-Za-z0-9]{1,3}',raw_term) and raw_term!=raw_term.lower():return None
        names=set(index.names(token))
        if names or not role:
            if len(names)==1:return next(iter(names))
            if role=="membership" and len(names)>1:
                return _reviewed_membership_alias(index,token,names)
            return None
        if labels is None:
            labels={n:n for values in index._aliases.values() for n in values}
        _,hits=resolve_entity_form(term,lang,labels,role=role,include_exact=False)
        return hits[0] if len(hits)==1 else None
    for a,f,b,neg in rows:
        predicate={'type':'is_a','membership':'is_a','taxonomy':'is_a','component':'contains','presence':'present_in'}.get(f)
        if predicate is None:continue
        left=resolve(a,"membership" if predicate=="is_a" else None)
        right=resolve(b,"membership" if predicate=="is_a" else
                      {'component':'obsahuje','presence':'žije v'}.get(f))
        if left and right and left!=right:opts.add((left,predicate,right,neg,f=='type'))
    return next(iter(opts)) if len(opts)==1 else None
