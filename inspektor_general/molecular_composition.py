"""Read-only molecular composition from typed evidence in the shared inventory.

A sourced formula is sufficient; separately documented atom counts, if present, must agree.
Never infer a sample's dissolved ingredients, reuse another topic's proof,
interpret an empirical formula, or invent missing records.
"""
from collections import Counter
from dataclasses import dataclass
import re
from .explanation_contract import Claim, Evidence, Request, assertion, key
from .general import _result

RULE = "structured_reference"
ASPECT = ("what", "molecular_composition")
COUNT_ASPECT = ("what", "molecular_atom_count")
MOLECULE_COUNT_ASPECT = ("what", "molecule_count")
MOLECULES_PER_FORMULA_UNIT = "molecules_per_formula_unit"
FORMULA = "molecular_formula"
FORMULA_UNIT = "formula_unit"
CHEMICAL_FORMULA = "chemical_formula"
FORMULAS = {FORMULA, FORMULA_UNIT, CHEMICAL_FORMULA}
COUNTS = "documented_atom_counts"
NOTATION = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_PRONOUNS = {"SK": {"to","ona","ono","jej","jeho","ich"},
             "EN": {"it","this","that","they","its","their"}}
_UNVERIFIED = {"user_asserted","unverified_input","unknown","unverified"}

@dataclass(frozen=True)
class MolecularQuestion:
    topic: str | None
    selector: str | None = None  # None = composition; "total" or element name
    role: str = "name"
    explicit: bool = False
    direction: bool = False  # SK inversion: "čo obsahuje X"
    property: str = "composition"
    molecule_requested: bool = False
    formula_unit_requested: bool = False
    atom_context_only: bool = False  # "how many of them" requires a preceding atom set

def _raw_term(raw, term, language):
    from .topic_resolution import original_term
    out = original_term(raw, term).strip(' "“”„?!')
    if language == "EN":
        out = re.sub(r"^(?i:a|an|the)\s+", "", out)
    return out

def _quantity_head(target, language, role):
    """Remove only explicit bounded quantity labels; preserve the subject."""
    if language=="EN":
        target=re.sub(r"^(?:an?|the|one|each) ","",target)
        for head in ("molecule of ","formula unit of "):
            if target.startswith(head):
                return target[len(head):],role
        return re.sub(r" (?:molecules?|formula units?)$","",target),role
    target=re.sub(r"^(?:jedna|jednej|kazda|kazdej) ","",target)
    # A possessive followed by a quantity unit names the unit, not a new
    # substance ("v jeho molekule", "v jej vzorcovej jednotke"). Bind the
    # missing subject only via the caller's validated conversation context.
    possessive=re.fullmatch(r"(jeho|jej|ich) (?:molekula|molekule|molekuly|vzorcova jednotka|vzorcovej jednotke|vzorcovej jednotky)",target)
    if possessive:
        return possessive[1],role
    for head in ("molekula ","molekule ","molekuly ",
                 "vzorcova jednotka ","vzorcovej jednotke ","vzorcovej jednotky "):
        if target.startswith(head):
            return target[len(head):],"gen"
    return target,role


def _formula_unit_requested(t, language):
    return bool(re.search(r"\bformula units?\b" if language=="EN" else
                          r"\bvzorcov(?:a|ej|e|u) jednotk\w*\b",t))


def parse(text, language):
    """Only whole, bounded question shapes. Preserve raw chemical notation."""
    if not isinstance(text,str) or len(text)>240 or re.search(r"[;:\r\n]",text):
        return None
    raw=text.strip().rstrip("?! .")
    en=language=="EN"
    # Optional discourse conjunction, understood only when the rest is a
    # whole recognized molecular question. Preserve symbol case and accents.
    raw=re.sub(r"^and\s+" if en else r"^a\s+","",raw,count=1,flags=re.I)
    t=key(raw)
    # Molecules per formula unit is a distinct structural quantity. The
    # documented stoichiometric formula establishes atom counts only;
    # neither a molecular formula nor a formula-unit formula proves it.
    molecule_unit_patterns=(
        r"how many molecules are in (?:one |a |the |each )?formula unit of (.+)",
        r"how many molecules does (?:one |a |the |each )?formula unit of (.+?) (?:contain|have)",
    ) if en else (
        r"kolko molekul (?:je|su) v(?:o)? (?:jednej |kazdej )?vzorcovej jednotke (.+)",
        r"kolko molekul (?:obsahuje|ma) (?:jedna |kazda )?vzorcova jednotka (.+)",
    )
    for pattern in molecule_unit_patterns:
        if m:=re.fullmatch(pattern,t):
            return MolecularQuestion(_raw_term(raw,m[1],language),explicit=True,
                                     property=MOLECULES_PER_FORMULA_UNIT,formula_unit_requested=True)
    if re.fullmatch(r"how many molecules are in (?:(?:its|their|one|a|the|each) )?formula unit" if en else
                    r"kolko molekul (?:je|su) v(?:o)? (?:(?:jeho|jej|ich|jednej|kazdej) )?vzorcovej jednotke",t):
        return MolecularQuestion(None,explicit=True,property=MOLECULES_PER_FORMULA_UNIT,formula_unit_requested=True)
    if m:=re.fullmatch(r"how many of (?:them|those) are (.+?)" if en else r"kolko z (?:nich|tych atomov) je (.+?)",t):
        return MolecularQuestion(None,_raw_term(raw,m[1],language),explicit=True,atom_context_only=True)
    formula_patterns=(r"what is (?:the )?(?:chemical |molecular )?formula of (.+)",) if en else (
        r"aky je (?:chemicky |molekulovy )?vzorec (.+)",r"aky (?:chemicky |molekulovy )?vzorec ma (.+)")
    for f in formula_patterns:
        if m:=re.fullmatch(f,t):
            # Explicit geometry volume syntax belongs to its own route.
            if not en and t.startswith("aky je vzorec objemu "):
                return None
            qualified=bool(re.search(r"\b(?:chemical|molecular) formula\b" if en else r"\b(?:chemicky|molekulovy) vzorec\b",t))
            return MolecularQuestion(_raw_term(raw,m[1],language),"formula","name" if en else "gen",qualified)
    if t in ({"how many atoms does it have","how many atoms are in it"} if en else {"kolko ma atomov","kolko atomov ma"}):
        return MolecularQuestion(None,"total",explicit=True)
    if m:=re.fullmatch(r"kolko ma (.+?) atomov" if not en else r"how many (.+?) atoms does it have",t):
        return MolecularQuestion(None,_raw_term(raw,m[1],language),explicit=True)
    if en:
        # Keep a molecule's head separate from its name, and a requested
        # element separate from the subject. No positional token guessing.
        p=r"how many (?:(?P<element>.+?) )?atoms? (?:are in|does|do) (?P<topic>.+?)(?: contain| have)?"
    else:
        p=r"kolko atomov(?: (?P<element>.+?))? (?:ma|maju|obsahuje|obsahuju|je v|su v) (?P<topic>.+)"
    if m:=re.fullmatch(p,t):
        element=m["element"]
        target=m["topic"]
        target,role=_quantity_head(target,language,"name")
        topic=None if target in _PRONOUNS[language] or target in {"its","their","jej","jeho"} else _raw_term(raw,target,language)
        return MolecularQuestion(topic, _raw_term(raw,element,language) if element else "total", role, True, molecule_requested=bool(re.search(r"\bmolecul(?:e|es)\b" if en else r"\bmolekul\w*\b",t)), formula_unit_requested=_formula_unit_requested(t,language))
    # Explicit count follow-up, not a count of all material in an unspecified sample.
    if en:
        if m:=re.fullmatch(r"how many (?:(.+?) )?atoms?(?: does it have| are there| are in it)?",t):
            return MolecularQuestion(None,_raw_term(raw,m[1],language) if m[1] else "total",explicit=True)
    else:
        if m:=re.fullmatch(r"kolko atomov(?: (.+?))?(?: ma| obsahuje)?",t):
            return MolecularQuestion(None,_raw_term(raw,m[1],language) if m[1] else "total",explicit=True)
    rows=(
        (r"what (?:does|do) (.+?) consist of","name",False,False),
        (r"what (?:is|are) (.+?) (?:made of|composed of)","name",False,False),
        (r"what is (?:the )?composition of (.+)","name",False,False),
        (r"what (?:does|do) (.+?) contain","name",False,False),
        (r"what atoms (?:are in|does) (.+?)(?: contain| have)?","name",True,False),
    ) if en else (
        (r"z coho sa sklad(?:a|aju) (.+)","name",False,False),
        (r"z coho je zlozen(?:a|e|y) (.+)","name",False,False),
        (r"ake je zlozenie (.+)","gen",False,False),
        (r"co (.+?) obsahuj(?:e|u)","name",False,False),
        (r"co obsahuj(?:e|u) (.+)","name",False,True),
        (r"ake atomy obsahuje (.+)","name",True,False),
    )
    for p,role,explicit,direction in rows:
        if m:=re.fullmatch(p,t):
            topic=m[1]
            if en:
                topic=re.sub(r"^(?:an?|the) ","",topic)
                if topic.startswith("molecule of "):
                    topic=topic[len("molecule of "):];explicit=True
                elif topic.endswith(" molecule"):
                    topic=topic[:-len(" molecule")];explicit=True
            elif topic.startswith(("molekula ","molekuly ")):
                topic=topic.split(" ",1)[1];role="gen";explicit=True;direction=False
            if _formula_unit_requested(t,language):
                topic,role=_quantity_head(topic,language,role)
                explicit=True;direction=False
            return MolecularQuestion(None if topic in _PRONOUNS[language] else _raw_term(raw,topic,language),
                                     role=role,explicit=explicit,direction=direction,property="contents" if "contain" in t or "obsah" in t else "composition",molecule_requested=bool(re.search(r"\bmolecul(?:e|es)\b" if en else r"\bmolekul\w*\b",t)), formula_unit_requested=_formula_unit_requested(t,language))
    shortest=({"what does it consist of","what is it made of","what does it contain"}
              if en else {"z coho sa sklada","z coho sa skladaju","co obsahuje","ake je jeho zlozenie","ake je jej zlozenie"})
    if t in shortest:return MolecularQuestion(None)
    return None

def _formula(value):
    """Bounded, case-sensitive full parse of grouping and integer subscripts.

    No leading coefficients, hydrates, charges, fractions, isotope notation,
    brackets or implicit characters. A formula is never a chemical identity
    proof by spelling alone.
    """
    from runtime5.chemistry_reference import _elements
    if not isinstance(value,str) or not 1<=len(value)<=120:return None
    value=value.translate(NOTATION)
    known={row["znacka"] for row in _elements().values()}
    token=re.compile(r"[A-Z][a-z]?|[1-9][0-9]{0,3}|\(|\)")
    tokens=token.findall(value)
    if "".join(tokens)!=value or not tokens:return None
    stack=[Counter()]
    i=0
    def multiplier(pos):
        if pos<len(tokens) and tokens[pos].isdigit():return int(tokens[pos]),pos+1
        return 1,pos
    while i<len(tokens):
        t=tokens[i];i+=1
        if t=="(":
            if len(stack)>=8:return None
            stack.append(Counter())
        elif t==")":
            if len(stack)<2 or not stack[-1]:return None
            inner=stack.pop();n,i=multiplier(i)
            for sym,count in inner.items():stack[-1][sym]+=count*n
        else:
            if t not in known:return None
            n,i=multiplier(i)
            stack[-1][t]+=n
        if sum(stack[-1].values())>100000:return None
    return dict(stack[0]) if len(stack)==1 and stack[0] else None

def _documented_counts(value):
    if not isinstance(value,str) or len(value)>512:return None
    pieces=value.split("+")
    result={}
    for part in pieces:
        m=re.fullmatch(r"\s*([1-9][0-9]{0,4})\s+([A-Z][a-z]?)\s*",part)
        if not m or m[2] in result:return None
        result[m[2]]=int(m[1])
    return result or None

def _traceable(row):
    src=dict(row.sources)
    return (row.traceable and not row.scope and not row.negative
            and src.get("verification_status") not in _UNVERIFIED
            and key(src.get("origin","")) not in {"user","pouzivatel","unknown","neznamy"})

def _molecular_records(index):
    return [r for r in index.records if r.predicate in {*FORMULAS,COUNTS} and r.kind in {"relation","attribute"}]

def _resolve_single(index,graph,topic,role,language,direction):
    from .topic_resolution import exact, surface, spelling_equivalent, has_alias_edge, qualified_candidates
    from .grammar_forms import grammatical_forms, resolve_entity_form
    from runtime5.TECHNIC import _edges
    records=_molecular_records(index)
    molecular={r.subject for r in records}
    raw=re.sub(r"^(?i:a|an|the)\s+","",topic.strip()) if language=="EN" else topic.strip()
    notation=raw.translate(NOTATION)
    # Formula is a case-sensitive explicit reference, not a fuzzy entity name.
    formula_hits={r.subject for r in records if r.predicate in FORMULAS and r.value.translate(NOTATION)==notation}
    folded_hits={r.subject for r in records if r.predicate in FORMULAS and r.value.translate(NOTATION).casefold()==notation.casefold()}
    if folded_hits:
        if not formula_hits or len(formula_hits)!=1:return None,"ambiguous"
        subject=next(iter(formula_hits))
        from .documented_names import lookup, notation_warning
        row=lookup(raw,language,("what","definition"),include_elements=True)
        if row and (row.match=="element_symbol" or not spelling_equivalent(row.canonical,subject)):
            return None,"ambiguous"
        entities=getattr(graph,"entities",{})
        if any(exact(n)!=exact(subject) and n.translate(NOTATION)==notation for n in entities):
            return None,"ambiguous"
        if has_alias_edge(raw,_edges(graph),language):return None,"ambiguous"
        return subject,None
    # A recognized formula/symbol or case variant must not be reinterpreted
    # as a molecule with a similar name if no typed molecular proof exists.
    from .documented_names import lookup, notation_warning
    row=lookup(raw,language,("what","definition"),include_elements=True)
    if (row and row.match in {"formula","element_symbol"}) or notation_warning(raw,language,("what","definition")):
        return None,"missing"
    asked=surface(raw,language)
    edges=_edges(graph)
    if has_alias_edge(raw,edges,language):
        return None,"ambiguous" if any(spelling_equivalent(asked,s) for s in molecular) else "unrelated"
    all_names=set(getattr(graph,"entities",{}))|{r.subject for r in index.records}
    direct={n for n in all_names if spelling_equivalent(asked,n)}
    if direct:
        hits=direct
    elif role=="gen" and language=="SK":
        from .grammar_forms import _adj, _noun
        def genitive_forms(name):
            forms=set(grammatical_forms(name,language,"vyrába sa z"))
            words=exact(name).split()
            if len(words)==2 and all(w.isalpha() for w in words):
                noun,adjective=words
                endings=_adj(adjective,"gen")
                if endings and not _adj(noun,"gen"):
                    forms.update(f"{n} {a}" for n in _noun(noun,"gen") for a in endings)
            return forms
        hits={n for n in all_names if any(spelling_equivalent(asked,f) for f in genitive_forms(n))}
    else:
        # Generated forms are only accepted for unambiguous whole labels,
        # not for Slovak inverted contents (which might be the object).
        if direction:return None,"unrelated"
        _,hits=resolve_entity_form(raw,language,{n:n for n in all_names},role="definition")
        hits=set(hits)
    if not hits & molecular:return None,"unrelated"
    if len(hits)!=1:return None,"ambiguous"
    subject=next(iter(hits))
    if qualified_candidates(raw,getattr(graph,"entities",{}),language):return None,"ambiguous"
    if direction:
        # Distinguish an object-only inflection (vodu) from a nominative.
        # With an identical nominative/object form, don't hide evidence
        # of the other direction.
        if not spelling_equivalent(asked,subject):return None,"unrelated"
        if any(spelling_equivalent(asked,f) for f in grammatical_forms(subject,language,"obsahuje")):
            if not (subject.endswith("a") and asked!=subject[:-1]+"u"):
                if any(r.kind=="relation" and r.predicate in {"contains","contain","obsahuje","obsahujú","contains_component"}
                       and spelling_equivalent(r.value,subject) and not r.negative and r.traceable for r in index.records):
                    return None,"ambiguous"
    return subject,None

def _resolve(index,graph,topic,role,language,direction):
    # A compound label may include BOTH a name and a written formula.
    # Neither half is allowed to override the other. The full label and
    # established ambiguity guards retain priority; both halves must
    # resolve independently to one identical canonical subject.
    subject,problem=_resolve_single(index,graph,topic,role,language,direction)
    if subject or problem=="ambiguous" or direction:
        return subject,problem
    match=re.fullmatch(r"(.+?)\s+(\S+)",topic.strip())
    if not match:
        return subject,problem
    name,formula=match.groups()
    if formula.startswith("(") and formula.endswith(")") and _formula(formula[1:-1]):
        formula=formula[1:-1]
    if not _formula(formula):
        return subject,problem
    by_name,name_problem=_resolve_single(index,graph,name,role,language,False)
    by_formula,formula_problem=_resolve_single(index,graph,formula,"name",language,False)
    if name_problem or formula_problem or not by_name or not by_formula:
        return None,"ambiguous" if "ambiguous" in (name_problem,formula_problem) else "missing"
    if by_name!=by_formula:
        return None,"conflict"
    return by_name,None


def snapshot(graph,language,question,context_entity):
    """Fresh inventory, exact identity and unmodified provenance."""
    from .knowledge_index import build
    if question.property==MOLECULES_PER_FORMULA_UNIT:
        return None,(),"missing_structural_quantity_evidence"
    topic=question.topic or context_entity
    if not topic:return None,(),"context"
    # Internal selector names are not chemical elements supplied by a user.
    if question.atom_context_only and question.selector in {None,"total","formula"}:
        return None,(),"missing"
    try:
        index=build(graph,language)
        subject,problem=_resolve(index,graph,topic,question.role if question.topic else "name",language,question.direction)
    except (ValueError,TypeError,AttributeError,KeyError,OSError):
        return None,(),"missing"
    if not subject:return None,(),problem
    from runtime5.TECHNIC import _attributes
    entity=getattr(graph,"entities",{}).get(subject,{})
    attrs=_attributes(entity)
    if attrs.get("type")=="alias" or attrs.get("status") in {"pending","proposed","quarantined","draft","rejected"}:
        return subject,(),"missing"
    if not question.explicit and question.selector is None and question.property in {"contents","composition"}:
        from .question_types import ATTRIBUTE_KEYS, RELATION_KEYS, CONTENTS,INGREDIENTS,MATERIAL
        aspects=(CONTENTS,) if question.property=="contents" else (INGREDIENTS,MATERIAL)
        explicit_predicates={key(x) for a in aspects for x in ATTRIBUTE_KEYS.get(a,set())|RELATION_KEYS.get(a,set())}
        if any(r.layer=="kg" and r.subject==subject and key(r.predicate) in explicit_predicates and _traceable(r)
               for r in index.records):
            return None,(),"unrelated"
    typed=[r for r in _molecular_records(index) if r.subject==subject]
    # Existing values may use equivalent formula ordering or Unicode
    # subscripts. Distinct compositions or conflicting bases veto the proof.
    formula_rows=[r for r in typed if r.predicate in FORMULAS]
    if not formula_rows:return subject,(),"missing"
    parsed=[_formula(r.value) for r in formula_rows]
    if any(r.negative for r in formula_rows) or not parsed[0] or any(v!=parsed[0] for v in parsed):
        return subject,(),"conflict"
    bases={r.predicate for r in formula_rows}
    if {FORMULA,FORMULA_UNIT}<=bases:return subject,(),"conflict"
    good=[r for r in formula_rows if _traceable(r)]
    if not good:return subject,(),"missing"
    rank={FORMULA:0,FORMULA_UNIT:0,CHEMICAL_FORMULA:1}
    formula=sorted(good,key=lambda r:(rank[r.predicate],r.layer,r.kind,r.sources,r.value))[0]
    selected=[formula]
    composition=_formula(formula.value)
    # An untyped formula can veto a different explicit typed formula,
    # but does not supply a molecular identity or quantity basis.
    for r in index.records:
        if r.subject==subject and key(r.predicate) in {"formula","chemicky vzorec"}:
            if r.negative or _formula(r.value)!=composition:return subject,(),"conflict"
    # Optional independent complete counts are checked, never required to
    # duplicate an already documented formula. If present but unsourced and
    # consistent they are not used; if conflicting they still veto.
    counts_rows=[r for r in typed if r.predicate==COUNTS]
    if any(r.negative or _documented_counts(r.value)!=composition for r in counts_rows):
        return subject,(),"conflict"
    chosen_counts=sorted((r for r in counts_rows if _traceable(r)),key=lambda r:(r.layer,r.kind,r.sources))
    symbols=list(composition)
    if question.selector not in (None,"total","formula"):
        from .structured_data import unique_element
        element=unique_element(question.selector,language=="EN")
        if not element:return subject,(),"missing"
        symbol=element["znacka"]
        if symbol not in symbols:symbols.append(symbol)
    # Every symbol in the source formula has its own real IUPAC mapping.
    # A requested absent element also needs a documented symbol mapping.
    for symbol in symbols:
        rows=[r for r in index.records if r.layer=="chemistry" and r.predicate=="symbol" and r.value==symbol and _traceable(r)]
        if len(rows)!=1:return subject,(),"missing"
        selected.append(rows[0])
    if chosen_counts:selected.append(chosen_counts[0])
    # Render each IUPAC name-to-symbol premise explicitly, not just its
    # attribute value. This is the exact read-only reference record, shown
    # as a typed name -> symbol relationship rather than an anonymous value.
    evidence=tuple(Evidence(f"E{i}",r.language,r.subject,"relation",r.predicate,r.value,r.sources,r.negative)
                   if r.layer=="chemistry" and r.predicate=="symbol" else r.evidence(f"E{i}")
                   for i,r in enumerate(selected,1))
    return subject,evidence,None

def derive(subject,question,evidence):
    if not evidence or question.property==MOLECULES_PER_FORMULA_UNIT:return None
    formula=evidence[0]
    if formula.subject!=subject or formula.predicate not in FORMULAS:return None
    counts=_formula(formula.value)
    if not counts:return None
    symbol_evidence=[e for e in evidence[1:] if e.predicate=="symbol"]
    count_evidence=[e for e in evidence[1:] if e.predicate==COUNTS]
    if len(symbol_evidence)+len(count_evidence)!=len(evidence)-1:return None
    if len(count_evidence)>1 or any(e.subject!=subject or _documented_counts(e.value)!=counts for e in count_evidence):return None
    names={e.value:e.subject for e in symbol_evidence}
    if len(names)!=len(symbol_evidence):return None
    expected=set(counts)
    picked=None
    if question.selector not in (None,"total","formula"):
        from .structured_data import unique_element
        element=unique_element(question.selector,formula.language=="EN")
        if not element:return None
        picked=element["znacka"];expected.add(picked)
    if set(names)!=expected:return None
    from runtime5.chemistry_reference import _elements
    iupac={r["znacka"]:r["name_en" if formula.language=="EN" else "nazov"].lower() for r in _elements().values()}
    if any(iupac.get(sym)!=name for sym,name in names.items()):return None
    ids=tuple(e.id for e in evidence)
    basis="molecule" if formula.predicate==FORMULA else "formula_unit" if formula.predicate==FORMULA_UNIT else "written_formula"
    if question.selector=="formula":
        return Claim(RULE,subject,formula.predicate,formula.value,ids)
    if question.selector is None:
        pred={"molecule":"atom_counts_in_molecule","formula_unit":"atom_counts_in_formula_unit","written_formula":"atom_counts_in_formula"}[basis]
        return Claim(RULE,subject,pred," + ".join(f"{n} {sym}" for sym,n in counts.items()),ids)
    pred={"molecule":"atom_count_per_molecule","formula_unit":"atom_count_per_formula_unit","written_formula":"atom_count_per_formula"}[basis]
    return Claim(RULE,subject,pred,str(sum(counts.values())) if picked is None else f"{counts.get(picked,0)} {picked}",ids)

def audit(graph,language,question,context_entity,evidence,claim,denials):
    """Reconstruct exact premises from active data; never trust the draft."""
    subject,actual,problem=snapshot(graph,language,question,context_entity)
    if problem or denials is None or actual!=evidence or not isinstance(claim,Claim):return False
    if any(e.language!=language or e.negative or assertion(e.language,e.subject,e.predicate,e.value) in denials for e in actual):
        return False
    independent=derive(subject,question,actual)
    return independent is not None and claim==independent and assertion(language,claim.subject,claim.predicate,claim.value) not in denials

def reply_question(graph,language,question,context_entity=None,*,force=False):
    from .auditor import read_anti_graph
    from sirius_paths import DATA_ROOT
    if question is None:return None
    if question.property==MOLECULES_PER_FORMULA_UNIT:
        # No reviewed structural rule for this quantity. In particular,
        # reject deriving a molecule count by summing atomic subscripts
        # or treating all substances with a formula unit as discrete
        # molecules. Retain the requested unit only, never a resolved
        # substance or a claim. This specific unsupported scope must not
        # be converted to an ordinary entity lookup by the legacy router.
        en=language=="EN"
        topic=question.topic or context_entity
        request=Request(language,topic or ("formula unit" if en else "vzorcová jednotka"),
                        MOLECULE_COUNT_ASPECT,condition="per_formula_unit")
        _,trace=_result(request,(),(),"gap",0,("missing_structural_quantity_evidence",))
        trace["quantity_basis"]="formula_unit"
        message=("SIRIUS: A chemical formula's atom count does not establish a count of discrete molecules per formula unit. I lack separately documented evidence for this quantity."
                 if en else "SIRIUS: Počet atómov podľa chemického vzorca nedokladá počet samostatných molekúl vo vzorcovej jednotke. Pre túto veličinu nemám samostatný štruktúrny podklad.")
        if not topic:
            message+=(" Please name the substance." if en else " Pomenuj, prosím, látku.")
        return {"status":"NOT_FOUND" if topic else "NEEDS_CLARIFICATION","message":message,
                "response":message,"entity":None,"audit_trace":trace,"evidence":[],
                "knowledge_gap":True,"claim_verdict":"unknown",
                "inspektor":{"intent":"STRUCTURED_REFERENCE","language":language}}
    subject,evidence,problem=snapshot(graph,language,question,context_entity)
    # A bare request for a formula is not necessarily chemistry. Only claim
    # it when a typed molecular subject resolves, or chemistry was explicit.
    if problem=="unrelated" and question.selector=="formula" and not question.explicit:
        return None
    if problem in {"unrelated","context"} and not (force or question.explicit or question.selector is not None):
        return None
    # Ambiguity from a direction/name may be a genuine gap; never substitute
    # an unverified molecular claim for a missing container or other topic.
    try:denials=read_anti_graph(DATA_ROOT/"anti_graph.json")
    except (ValueError,OSError):denials=None
    subject=subject or question.topic or context_entity or ("molecule" if language=="EN" else "molekula")
    claim=derive(subject,question,evidence)
    ok=claim is not None and audit(graph,language,question,context_entity,evidence,claim,denials)
    aspect=ASPECT if question.selector is None else COUNT_ASPECT
    request=Request(language,subject,aspect,condition=question.selector)
    en=language=="EN"
    basis="one_molecule"
    scope_mismatch=False
    if ok:
        f=evidence[0]
        basis={"molecular_formula":"one_molecule","formula_unit":"formula_unit","chemical_formula":"written_formula"}[f.predicate]
        scope_mismatch=(question.molecule_requested and basis!="one_molecule" or
                        question.formula_unit_requested and basis!="formula_unit")
        units={"one_molecule":("jednej molekule","one molecule"),
               "formula_unit":("jednej vzorcovej jednotke","one formula unit"),
               "written_formula":("zapísanom chemickom vzorci","the written chemical formula")}
        sk_unit,en_unit=units[basis]
        label="molecular formula" if basis=="one_molecule" else "formula"
        sk_label="molekulový vzorec" if basis=="one_molecule" else "chemický vzorec"
        if question.selector=="formula":
            msg=(f"{subject.capitalize()} has {label} {f.value}." if en else f"{subject.capitalize()} má {sk_label} {f.value}.")
        elif question.selector is None:
            rows={e.value:e.subject for e in evidence if e.predicate=="symbol"}
            detail=", ".join(f"{n} {rows[sym]} ({sym})" for sym,n in _formula(f.value).items())
            msg=(f"{subject.capitalize()} has {label} {f.value}. Atoms in {en_unit}: {detail}. This does not describe dissolved or other material in a sample." if en else
                 f"{subject.capitalize()} má {sk_label} {f.value}. Atómy v {sk_unit}: {detail}. To nehovorí o ďalších ani rozpustených látkach vo vzorke.")
        elif question.selector=="total":
            msg=(f"Total atoms in {en_unit} of {subject} ({f.value}): {claim.value}." if en else
                 f"Celkový počet atómov v {sk_unit} látky {subject} ({f.value}): {claim.value}.")
        else:
            count,symbol=claim.value.split()
            element=next(e for e in evidence if e.predicate=="symbol" and e.value==symbol)
            msg=(f"Atoms of {element.subject} ({symbol}) in {en_unit} of {subject} ({f.value}): {count}." if en else
                 f"Počet atómov prvku {element.subject} ({symbol}) v {sk_unit} látky {subject} ({f.value}): {count}.")
        if scope_mismatch and question.molecule_requested:
            msg+=(" This is not a count in an individual molecule." if en else " Nejde o počet v samostatnej molekule.")
        elif scope_mismatch:
            msg+=(" This is not a verified count per formula unit." if en else
                  " Nejde o dolo\u017een\u00fd po\u010det vo vzorcovej jednotke.")
    elif problem=="ambiguous":
        msg="Please specify the exact substance or direction of the question." if en else "Spresni presný názov látky alebo smer otázky."
    else:
        msg=("I lack a consistent, sourced chemical formula for this question." if en else
             "Na túto otázku nemám dostatočný, vzájomne súladný doložený chemický vzorec.")
    _,trace=_result(request,evidence,(claim,) if ok else (),"audited" if ok else "gap",0,
                    () if ok else ("contradictory_evidence" if problem=="conflict" or evidence and claim is None else "missing_evidence",))
    trace["quantity_basis"]=basis
    if scope_mismatch:
        trace["gaps"]=["requested_molecule_basis_not_verified" if question.molecule_requested else
                       "requested_formula_unit_basis_not_verified"]
    msg="SIRIUS: "+msg
    return {"status":"PARTIAL" if scope_mismatch else "OK" if ok else "NEEDS_CLARIFICATION" if problem in {"ambiguous","context"} else "NOT_FOUND",
            "message":msg,"response":msg,"entity":subject if ok else None,"audit_trace":trace,"evidence":trace["evidence"],
            "knowledge_gap":not ok or scope_mismatch,"claim_verdict":"supported" if ok and not scope_mismatch else "unknown",
            "inspektor":{"intent":"STRUCTURED_REFERENCE","language":language}}

def reply(graph,language,text,previous=None,*,force=False):
    question=parse(text,language)
    return reply_question(graph,language,question,getattr(previous,"entity",None),force=force)


def reference_records(language):
    """Reviewed, local data only; all named compounds use the same path."""
    import json
    from pathlib import Path
    from urllib.parse import urlsplit
    path=Path(__file__).resolve().parents[1]/"knowledge_packs/molecular_formulae_v1.json"
    try:
        data=json.loads(path.read_text(encoding="utf8"))
        if data.get("schema")!="sirius.molecular-formulae.v1":return ()
        rows=[];names=set()
        for r in data["records"]:
            if set(r)!={"SK","EN","formula","predicate","origin","source_url"}:return ()
            if any(not isinstance(v,str) or not v.strip() or len(v)>240 for v in r.values()):return ()
            if r["predicate"] not in FORMULAS or not _formula(r["formula"]):return ()
            url=urlsplit(r["source_url"])
            if url.scheme!="https" or not url.hostname or url.username or url.password:return ()
            name=r[language]
            if key(name) in names:return ()
            names.add(key(name))
            rows.append((name,r["predicate"],r["formula"],(("origin",r["origin"]),("source_url",r["source_url"]))))
        return tuple(rows)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return ()
