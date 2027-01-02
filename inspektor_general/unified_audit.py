"""Independent validation of unified proof candidates and Professor promotion.

Do not re-run the analyst's proof-search function to validate a proposed proof.
Reconstruct the exact claim from its ordered premises in a fresh inventory.
"""
import re
from .explanation_contract import assertion,key
from .unified_proof import Proof
from .knowledge_index import build, Record
from .auditor import read_anti_graph
from runtime5.kg_quality_review import quarantine_records

# Explicit independent semantic mapping. No generic copula, fuzzy relation or
# arbitrary transitive/reversible relation is allowed.
def role(p):
    p=key(p)
    if p in {'contains','obsahuje','contains_component'}:return 'contains'
    return p

def triple(index,record):
    a=index.resolve(record.subject);b=index.resolve(record.value)
    return (a,role(record.predicate),b) if a and b else None

def canonical_denials(index,denials):
    result=set(denials)
    for lang,a,p,b in denials:
        if lang!=index.language:continue
        for x in index.names(a) or (a,):
            for y in index.names(b) or (b,):
                result.add((lang,key(x),p,key(y)))
    return frozenset(result)

def _veto(index,a,p,b,denials):
    if assertion(index.language,a,p,b) in denials:return True
    if p=='contains':
        return any(assertion(index.language,a,x,b) in denials for x in ('contains','obsahuje','contains_component'))
    if p=='is_a':
        return any(assertion(index.language,a,x,b) in denials for x in ('is_a','taxonomy','patrí medzi','belongs to'))
    return False

def verify(index,proof,denials,quarantine=()):
    if not isinstance(proof,Proof) or not isinstance(proof.premises,tuple) or not 1<=len(proof.premises)<=15:
        return 'invalid_proof'
    a,p,b=proof.subject,proof.predicate,proof.target
    if p not in {'is_a','contains','present_in','approximate_shape','apparent_shape','base_shape','often_approximate_crown_shape','phase_of'} or not all(isinstance(r,Record) for r in proof.premises):return 'invalid_proof'
    if index.resolve(a)!=a or index.resolve(b)!=b or a==b or denials is None:
        return 'ambiguous_or_unavailable'
    denials=canonical_denials(index,denials)
    if _veto(index,a,p,b,denials) or p=='phase_of' and _veto(index,a,'is_a',b,denials):return 'denied_by_anti_graph'
    snapshot=set(index.records)
    premises=proof.premises
    if len(set(premises))!=len(premises):return 'duplicate_premise'
    aliases={key(r.subject) for r in index.records if r.layer=='kg' and r.kind=='alias'}
    if key(a) in aliases or key(b) in aliases:return 'alias_topic_mismatch'
    # Quarantine must veto the same semantic assertion even if a different
    # provider could offer it again. A denial is not negative evidence.
    quarantine_keys=set()
    for item in quarantine:
        if item['kind']=='relation':
            row=item['record']
            if all(isinstance(row.get(k),str) for k in ('source','relation','target')):
                for x in index.names(row['source']) or (row['source'],):
                    for y in index.names(row['target']) or (row['target'],):
                        quarantine_keys.add((key(x),role(row['relation']),key(y)))
                        if role(row['relation'])=='disjoint_with':quarantine_keys.add((key(y),'disjoint_with',key(x)))
    if (key(a),p,key(b)) in quarantine_keys:return 'quarantined_assertion'
    related={}
    for r in index.records:
        if r.kind=='relation' and (t:=triple(index,r)):related.setdefault(t,[]).append(r)
    for r in premises:
        if r not in snapshot or r.language!=index.language:return 'missing_or_changed_premise'
        if not r.traceable or not dict(r.sources).get('title'):return 'unverified_relation_origin'
        if r.kind=='relation':
            t=triple(index,r)
            if t is None:return 'ambiguous_or_unavailable'
            x,k,y=t
            if key(x) in aliases or key(y) in aliases:return 'alias_topic_mismatch'
            if (key(x),k,key(y)) in quarantine_keys:return 'quarantined_assertion'
            if _veto(index,x,k,y,denials) or (k=='disjoint_with' and _veto(index,y,k,x,denials)):
                return 'denied_by_anti_graph'
            if any(other.negative!=r.negative for other in related[t]):
                return 'contradictory_evidence'
            if k=='disjoint_with' and any(v.negative for v in related.get((y,k,x),())):
                return 'contradictory_evidence'
        elif r.kind=='attribute':
            if _veto(index,r.subject,r.predicate,r.value,denials):return 'denied_by_anti_graph'
        else:return 'invalid_premise_kind'
    if any(r.negative!=proof.negative for r in related.get((a,p,b),())):
        return 'contradictory_evidence'
    if p == 'contains':
        # The same exact component relation is also documented as a
        # component/part-to-container edge. Neither orientation may hide
        # a contradictory polarity or a denied inverse assertion.
        for k in ('part_of', 'component_of_mixture'):
            if _veto(index,b,k,a,denials):
                return 'denied_by_anti_graph'
            if (key(b),k,key(a)) in quarantine_keys:
                return 'quarantined_assertion'
            if any(r.negative!=proof.negative for r in related.get((b,k,a),())):
                return 'contradictory_evidence'

    # A positive conclusion cannot contain a negated premise. Negative
    # inference from disjointness/dimensions uses positive premises only.
    if proof.rule!='explicit_negative' and any(r.negative for r in premises):return 'invalid_polarity'

    def rel(r,x,k,y):
        return r.kind=='relation' and not r.scope and triple(index,r)==(x,k,y)
    def chain(start,finish,rows):
        if len(rows)>6:return False
        current=start;seen={start}
        for r in rows:
            t=triple(index,r)
            if not t or not rel(r,current,'is_a',t[2]) or t[2] in seen:return False
            if _veto(index,start,'is_a',t[2],denials):return False
            if any(v.negative for v in related.get((start,'is_a',t[2]),())):return False
            current=t[2];seen.add(current)
        return current==finish
    ok=False
    if proof.rule=='direct':
        ok=not proof.negative and len(premises)==1 and rel(premises[0],a,p,b)
    elif proof.rule=='explicit_negative':
        ok=proof.negative and len(premises)==1 and premises[0].negative and rel(premises[0],a,p,b)
    elif proof.rule=='membership_chain':
        ok=p=='is_a' and not proof.negative and chain(a,b,premises)
    elif proof.rule=='inverse_part':
        ok=p=='contains' and not proof.negative and len(premises)==1 and any(rel(premises[0],b,k,a) for k in ('part_of','component_of_mixture'))
    elif proof.rule=='mixture_presence':
        if len(premises)==2 and p=='present_in' and not proof.negative:
            t=triple(index,premises[0])
            ok=bool(t and rel(premises[0],a,'component_of_mixture',t[2]) and rel(premises[1],t[2],'mixture_present_in',b))
    elif proof.rule=='disjoint_classes':
        if p=='is_a' and proof.negative:
            for i,r in enumerate(premises):
                t=triple(index,r)
                if t and t[1]=='disjoint_with' and not r.scope:
                    x,_,y=t
                    for u,v in ((x,y),(y,x)):
                        if chain(a,u,premises[:i]) and chain(b,v,premises[i+1:]):ok=True
    elif proof.rule=='geometry_dimensions':
        if p=='is_a' and proof.negative:
            for i in range(len(premises)-1):
                r,s=premises[i:i+2]
                if not all(t.kind=='attribute' and t.layer=='geometry' and t.predicate=='dimension' for t in (r,s)):
                    continue
                x,y=index.resolve(r.subject),index.resolve(s.subject)
                if x and y and {r.value,s.value}=={'2','3'} and chain(a,x,premises[:i]) and chain(b,y,premises[i+2:]):
                    for node,row in ((x,r),(y,s)):
                        if any(v.kind=='attribute' and v.predicate=='dimension' and v.value!=row.value for v in index.for_topic(node)):
                            return 'contradictory_evidence'
                    ok=True
    elif proof.rule=='documented_phase':
        if p=='phase_of' and not proof.negative and len(premises)==1:
            r=premises[0]
            if r.layer=='comparison' and r.kind=='attribute' and r.predicate=='comparison_feature' and index.resolve(r.subject)==a:
                if index.language=='SK':
                    m=re.fullmatch(r'(.+?) je (.+?) v (tuhom|kvapalnom|plynnom) skupenstve\.',r.value,re.I)
                else:
                    m=re.fullmatch(r'(.+?) is (.+?) in its (solid|liquid|gaseous) state\.',r.value,re.I)
                ok=bool(m and index.resolve(m[1])==a and index.resolve(m[2])==b)
    return 'audited' if ok else 'invalid_proof'


def registries(graph):
    from sirius_paths import DATA_ROOT
    return (read_anti_graph(DATA_ROOT/'anti_graph.json'),
            quarantine_records({'quality_quarantine':getattr(graph,'quality_quarantine',[])}))


def approve_reference(graph,language,proposal,candidate):
    """Second gate: reconstruct the identity and audit exact source again.

    Reject cross-reference conflicts and any withheld/ambiguous proposition.
    New identity metadata alone is stored; no unrelated pack facts imported.
    """
    from .professor_reference import discover
    from .unified_proof import analyze
    try:
        denials,quarantine=registries(graph)
        fresh=discover(graph,language,proposal)
        if fresh is None or fresh!=candidate:return False
        label,anchor,edge=fresh
        index=build(graph,language)
        if not anchor.traceable or not dict(anchor.sources).get('title'):return False
        if index.resolve(edge['source'])!=edge['source'] or index.resolve(label)!=label:return False
        denials=canonical_denials(index,denials)
        p=role(edge['relation'])
        # Explicit source assertion has already passed the independent
        # sentence audit. Veto any separately known negative/collision.
        if _veto(index,edge['source'],p,label,denials):return False
        if p in {'is_a','contains','present_in'}:
            if any(x.negative for x in analyze(index,edge['source'],p,label)):return False
            if any(r.negative for r in index.records
                   if r.kind=='relation' and triple(index,r)==(edge['source'],p,label)):return False
        return True
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return False
