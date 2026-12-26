"""Material classification through existing typed proof search and independent audit.

Only explicit material-kind fields and reviewed class relations are adapted.
The four labels are not a partition: alloys are mixtures, not disjoint from them.
No answer is inferred from absence in the periodic table.
"""
from contextlib import nullcontext
from dataclasses import replace
import re
from .explanation_contract import key, Claim, Request, Evidence
from .knowledge_index import build, Record, KnowledgeIndex
from .unified_proof import analyze
from .unified_audit import verify, registries
from .general import _result

_CLASSES = {
    "SK": ("chemick\u00fd prvok", "chemick\u00e1 zl\u00fa\u010denina", "zmes", "zliatina"),
    "EN": ("chemical element", "chemical compound", "mixture", "alloy"),
}
_OPENSTAX = (("origin", "OpenStax"), ("title", "Chemistry 2e, 1.2 Phases and Classification of Matter"),
             ("source_url", "https://openstax.org/books/chemistry-2e/pages/1-2-phases-and-classification-of-matter"))
_ALLOY = (("origin", "World Steel Association"), ("title", "Glossary: Alloy"),
          ("source_url", "https://worldsteel.org/about-steel/glossary/"))
_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}
_USER = {"user", "pouzivatel", "unknown", "neznamy"}

def category(value, language, *, field=False):
    """Recognize only class labels; structured fields also allow explicit 'of' complements."""
    n=key(value)
    rules = (("chemicky prvok", "chemicke prvky", "chemickym prvkom"),
             ("chemicka zlucenina", "chemicke zluceniny", "chemickou zluceninou"),
             ("zmes", "zmesi", "zmesou"), ("zliatina", "zliatiny", "zliatinou")) if language=="SK" else (
             ("chemical element", "chemical elements"), ("chemical compound", "chemical compounds", "compound", "compounds"),
             ("mixture", "mixtures"), ("alloy", "alloys"))
    if language=="EN":
        n=re.sub(r"^(?:a|an|the) ", "", n)
    for i, labels in enumerate(rules):
        if n in labels:return i
        if field and not (set(n.split()) & {"nie", "not", "may", "maybe", "possible", "suspected", "asi", "mozno", "pravdepodobne"}):
            # Closed material_kind vocabulary, not arbitrary definition sentences.
            prefix=labels[0]
            tail=n[len(prefix):] if n.startswith(prefix+" ") else ""
            if language=="EN" and re.fullmatch(r" of [\w -]{1,100}",tail):return i
            if language=="SK" and re.fullmatch(r" [\w -]{1,100}",tail):return i
    return None

def _trusted(r):
    s=dict(r.sources)
    return (r.traceable and bool(s.get("title")) and key(s.get("origin","")) not in _USER
            and s.get("verification_status") not in {"user_asserted","unverified_input","unknown","unverified"})

def material_index(graph, language):
    original=build(graph,language)
    aliases={k:set(v) for k,v in original._aliases.items()}
    def label(name):
        hits=aliases.get(key(name),set())
        if len(hits)>1:return None
        if hits:return next(iter(hits))
        aliases[key(name)]={name};return name
    classes=tuple(label(n) for n in _CLASSES[language])
    rows=[]
    # Preserve unverified negative/colliding evidence as veto candidates, but
    # never let a user-origin or unverified row underpin a proof.
    for r in original.records:
        if r.kind=="relation" and not _trusted(r):r=replace(r,sources=())
        rows.append(r)
    def add(a,p,b,s,layer="material_reference",negative=False):
        if a and b:rows.append(Record(layer,language,a,p,b,"relation",tuple(sorted(s)),negative))
    e,c,m,a=classes
    for x,y in ((e,c),(e,m),(c,m)):
        add(x,"disjoint_with",y,_OPENSTAX)
    add(a,"is_a",m,_ALLOY)
    # Water and ordinary air are classified explicitly in the referenced
    # introductory matter taxonomy; no rule assumes that every name is known.
    for name,target in (("voda" if language=="SK" else "water",c),
                        ("vzduch" if language=="SK" else "air",m)):
        if original.resolve(name):add(original.resolve(name),"is_a",target,_OPENSTAX)
    # The existing typed comparison field carries an entity-specific source.
    # Keep the exact original wording with the projected class relation.
    from runtime5.TECHNIC import _attributes
    for r in original.records:
        if r.predicate!="comparison_material_kind" or r.kind!="attribute" or r.scope or not _trusted(r):continue
        if r.layer=="kg":
            raw=_attributes(graph.entities.get(r.subject,{})).get(r.predicate)
            if (not isinstance(raw,dict) or raw.get("status") in _INACTIVE or raw.get("negated")
                    or raw.get("negative") or raw.get("polarity")=="negative"):continue
        elif r.layer!="aspects":continue
        k=category(r.value,language,field=True)
        if k is None:continue
        subject=original.resolve(r.subject)
        if subject:
            src=dict(r.sources);src["evidence"]=r.value
            src.setdefault("verification_status","supported_by_stored_source")
            add(subject,"is_a",classes[k],src.items(),"material_kind")
    return KnowledgeIndex(language,rows,aliases),classes

def _parse(body,language,wrapped):
    from .direct_fact import candidates,clean_endpoint,is_polar
    if not wrapped and not is_polar(body,language):return None
    opts=set()
    for a,f,b,neg in candidates(body,language,direct=not wrapped):
        if f not in {"type","membership","taxonomy"}:continue
        k=category(b,language)
        if k is None:continue
        if language=="EN" and key(a).split()[-1:] in (["a"],["an"],["the"]):continue
        term=clean_endpoint(a,language)
        if term:opts.add((len(key(b).split()),a.strip(),term,k,neg))
    if not opts:return None
    longest=max(row[0] for row in opts)
    hits={row[1:] for row in opts if row[0]==longest}
    return next(iter(hits)) if len(hits)==1 else None

def _reply(graph,language,body,wrapped):
    parsed=_parse(body,language,wrapped)
    if parsed is None:return None
    raw,term,k,negated=parsed
    from .element_classification import exact_element_name
    from .documented_names import lookup,notation_warning
    from .question_answering import answer_question
    from .grammar_forms import resolve_entity_form
    en=language=="EN"
    # Preserve the established positive periodic-table route and its audit.
    # This route must still inspect any independently documented contradictory
    # material category before permitting that positive answer.
    element=exact_element_name(term,language)
    notation=lookup(raw,language,("what","definition"),include_elements=True)
    name_proof=None
    if notation and notation.match in {"formula","element_symbol"}:
        r=answer_question(graph,{"topic":raw,"kind":"what","aspect":"definition"},language,raw_text=raw)
        t=r.get("audit_trace",{})
        if r.get("status")!="OK" or t.get("verdict")!="audited" or t.get("name_evidence")!=notation.evidence() or t.get("retries"):
            return _gap(language,term,_CLASSES[language][k],wrapped,"ambiguous_chemical_notation","rejected")
        term=notation.canonical
        element=exact_element_name(term,language) if notation.match=="element_symbol" else None
        name_proof=notation
    elif notation_warning(raw,language,("what","definition")) or (re.fullmatch(r"[A-Za-z0-9\u2080-\u2089]{1,4}",raw) and any(c.isupper() for c in raw) and element is None):
        return _gap(language,term,_CLASSES[language][k],wrapped,"ambiguous_chemical_notation","rejected")
    index,classes=material_index(graph,language)
    hits=index.names(element or term)
    if not hits:
        labels={n:n for group in index._aliases.values() for n in group}
        _,hits=resolve_entity_form(term,language,labels,role="membership",include_exact=False)
    if len(hits)!=1:
        if len(hits)>1:return _gap(language,term,_CLASSES[language][k],wrapped,"ambiguous_or_unavailable","rejected")
        if k==0:return None # keep established missing-periodic-table gap
        return _gap(language,term,_CLASSES[language][k],wrapped)
    subject=hits[0];target=classes[k]
    if not target or subject==target:return _gap(language,subject,_CLASSES[language][k],wrapped)
    denials,quarantine=registries(graph)
    fresh,fresh_classes=material_index(graph,language)
    if classes!=fresh_classes:return _gap(language,subject,target,wrapped,"missing_or_changed_premise","rejected")
    outcomes={}
    # Inspect the entire class axis, not only the requested category. A
    # compound+element conflict cannot be hidden by asking about mixtures.
    for candidate in classes:
        if candidate is None or candidate==subject:continue
        proofs=analyze(index,subject,"is_a",candidate)
        verdicts=[(p,verify(fresh,p,denials,quarantine)) for p in proofs]
        if any(v!="audited" for _,v in verdicts):
            reason=next(v for _,v in verdicts if v!="audited")
            return _gap(language,subject,target,wrapped,reason,"rejected")
        if len({p.negative for p,_ in verdicts})>1:
            return _gap(language,subject,target,wrapped,"contradictory_evidence","rejected")
        outcomes[candidate]=[p for p,_ in verdicts]
    if element and k==0 and not name_proof:
        # Keep IUPAC's existing answer format, negation and specialized vetoes.
        # Any contradictory classifications have already been rejected above.
        return None
    choices=outcomes.get(target,[])
    if not choices:return _gap(language,subject,target,wrapped)
    proof=min(choices,key=lambda p:len(p.premises))
    rows=tuple(r.evidence(f"E{i}") for i,r in enumerate(proof.premises,1))
    if name_proof:
        row=Evidence(f"E{len(rows)+1}",language,raw,"attribute","documented_chemical_name",
                     f"{raw} -> {subject}",(("origin",name_proof.source_title),("source_url",name_proof.source_url)))
        rows=(*rows,row)
    request=Request(language,subject,("check","material_classification"),condition=target)
    predicate="not_is_a" if proof.negative else "is_a"
    claim=Claim(proof.rule,subject,predicate,target,tuple(r.id for r in rows))
    trace=_result(request,rows,(claim,),"audited",0,())[1]
    if name_proof:trace["name_evidence"]=name_proof.evidence()
    yes=proof.negative==negated
    prefix=("Yes. " if yes else "No. ") if en else ("\u00c1no. " if yes else "Nie. ")
    if proof.negative and proof.rule=="explicit_negative":
        detail=rows[0].text()
    elif proof.negative:
        detail=(f"{subject} does not belong to {target}; the documented classes are incompatible." if en else
                f"{subject} nepatr\u00ed do skupiny {target}; dolo\u017een\u00e9 kateg\u00f3rie sa vylu\u010duj\u00fa.")
    else:
        detail=(f"{subject} belongs to {target}." if en else f"{subject} patr\u00ed do skupiny {target}.")
    message=prefix+detail
    return {"entity":subject,"status":"OK","message":message,"response":message,
            "knowledge_gap":False,"claim_verdict":"supported" if yes else "contradicted",
            "audit_trace":trace,"evidence":trace["evidence"],
            "inspektor":{"intent":"FACT_CHECK" if wrapped else "MATERIAL_CLASSIFICATION_CHECK","language":language}}

def _gap(language,subject,target,wrapped,reason="missing_evidence",verdict="gap"):
    req=Request(language,subject,("check","material_classification"),condition=target)
    trace=_result(req,(),(),verdict,0,(reason,))[1]
    en=language=="EN"
    conflict=reason=="contradictory_evidence"
    msg=("Recorded material classifications conflict; I cannot decide." if en else "Ulo\u017een\u00e9 klasifik\u00e1cie materi\u00e1lu si odporuj\u00fa; neviem rozhodn\u00fa\u0165.") if conflict else (
        "I lack sufficient consistent evidence to classify this material." if en else "Na zaradenie tohto materi\u00e1lu nem\u00e1m dostato\u010dn\u00e9 s\u00faladn\u00e9 podklady.")
    return {"entity":subject,"status":"PARTIAL","message":msg,"response":msg,
            "knowledge_gap":True,"claim_verdict":"conflict" if conflict else "unknown",
            "audit_trace":trace,"evidence":trace["evidence"],
            "inspektor":{"intent":"FACT_CHECK" if wrapped else "MATERIAL_CLASSIFICATION_CHECK","language":language}}

def reply(graph,language,body,*,wrapped=False):
    try:
        with getattr(graph,"write_lock",nullcontext()):
            return _reply(graph,language,body,wrapped)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        parsed=_parse(body,language,wrapped)
        if parsed is None:return None
        return _gap(language,parsed[1],_CLASSES[language][parsed[2]],wrapped,"evidence_unavailable","rejected")
