"""Bounded offline structured-reference proofs; quantities retain their basis."""
import re
from .explanation_contract import Evidence, Claim, Request, assertion, key
from .auditor import read_anti_graph
from .general import _result
from runtime5.chemistry_reference import _elements, reference_lookup

IUPAC = ("IUPAC", "https://iupac.org/what-we-do/periodic-table-of-elements/")
ATOMS = ("OpenStax Chemistry 2e", "https://openstax.org/books/chemistry-2e/pages/2-3-atomic-structure-and-symbolism")
WATER = ("PubChem CID 962", "https://pubchem.ncbi.nlm.nih.gov/compound/962")
AIR = ("NASA Glenn", "https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/air-properties-definitions/", "Air Properties Definitions")
ATMOSPHERE = ("NASA", "https://science.nasa.gov/earth/climate-change/greenhouse-gases/the-atmosphere-getting-a-handle-on-carbon-dioxide/", "The Atmosphere: Getting a Handle on Carbon Dioxide")
RULE = "structured_reference"
def ev(i, language, subject, predicate, value, source):
    return Evidence(f"E{i}", language, subject, "relation", predicate, value,
                    tuple(zip(("origin","source_url","title"),source)))

def unique_element(term, en):
    field = "name_en" if en else "nazov"
    names = reference_lookup(term, en)
    if not names and not en:
        def genitive(name):
            n = key(name)
            if n.endswith("ium"): return n[:-2] + "a"
            if n.endswith("um"): return n[:-2] + "a"
            if n.endswith("a"): return n[:-1] + "y"
            if n.endswith("o"): return n[:-1] + "a"
            return n + "a"
        names = [r[field] for r in _elements().values() if genitive(r[field])==key(term)]
    rows = [r for r in _elements().values() if r[field] in names]
    return rows[0] if len(rows)==1 else None

def parse(body, lang):
    en=lang=="EN"
    raw=body.strip().rstrip("?! .")
    t=key(raw)
    water = ("water", "h2o") if en else ("voda","vody","vodu","h2o")
    pat = r"(?:what does (.+?) consist of|what is (.+?) (?:made of|composed of)|what is the composition of (.+))" if en else r"(?:z coho sa sklada (.+)|z coho je zlozena (.+)|ake je zlozenie (.+))"
    if m:=re.fullmatch(pat,t):
        term=next(x for x in m.groups() if x)
        if term in water:
            return ("water_composition", "water" if en else "voda", "H2O")
    pat= r"how many electrons (?:does (?:a |an )?neutral (.+?) atom have|are in (?:a |an )?neutral (.+?) atom)" if en else r"kolko elektronov ma neutralny atom (.+)"
    # Use original spelling so element symbols remain case-sensitive.
    if m:=re.fullmatch(pat,t):
        term=next(x for x in m.groups() if x)
        original=next((x for x in raw.split() if key(x)==term),term)
        r=unique_element(original,en)
        return ("neutral_electrons",r["name_en" if en else "nazov"] if r else term, r["protonove_cislo"] if r else "")
    if ("electron" in t if en else "elektron" in t) and (re.search(r"\b(?:ion|ions|charged)\b",t) if en else re.search(r"\b(?:ion|ionu|ionov|nabity|nabiteho)\b",t)):
        return ("charged_atom",t,"")
    pat=r"(?:what|which) element (?:has|is defined by) atomic number (\d+)" if en else r"(?:co je prvok s|aky prvok ma|ktory prvok ma) protonov(?:ym cislom|e cislo) (\d+)"
    if m:=re.fullmatch(pat,t):
        z=str(int(m[1])) if len(m[1])<=3 else ""
        rows=[r for r in _elements().values() if r["protonove_cislo"]==z]
        return ("inverse_atomic_number",rows[0]["name_en" if en else "nazov"] if len(rows)==1 else t,z if len(rows)==1 else "")
    air=("air","oxygen") if en else ("vzduch","kyslík")
    if t in ({"is air identical to oxygen","is oxygen identical to air","is air the same as oxygen","is oxygen the same as air"} if en else {"je vzduch totozny s kyslikom","je kyslik totozny so vzduchom","je vzduch to iste ako kyslik","je kyslik to iste ako vzduch"}):
        return ("air_identity",air[0],air[1])
    pat=r"does dry air contain (\d+(?:[.,]\d+)?)\s*(?:percent|%) nitrogen by (mass|volume)" if en else r"obsahuje suchy vzduch (\d+(?:[.,]\d+)?)\s*(?:percent|%) dusika podla (hmotnosti|objemu)"
    if m:=re.fullmatch(pat,t):
        return ("nitrogen_fraction", "dry air" if en else "suchý vzduch", m[1].replace(",",".")+"|"+("mass" if m[2] in {"mass","hmotnosti"} else "volume"))
    return None

def snapshot(request, kind):
    lang=request.language
    en=lang=="EN"
    s=request.entity
    if kind=="water_composition":
        return (ev(1,lang,s,"molecular_formula","H2O",WATER),
                ev(2,lang,s,"documented_atom_counts","2 H + 1 O",WATER))
    if kind in {"neutral_electrons","inverse_atomic_number"}:
        r=unique_element(s,en)
        if not r: return ()
        if kind=="inverse_atomic_number":
            return (ev(1,lang,s,"atomic_number",r["protonove_cislo"],IUPAC),
                    ev(2,lang,"atomic number" if en else "protónové číslo","uniquely_identifies","element" if en else "prvok",ATOMS))
        return (ev(1,lang,s,"atomic_number",r["protonove_cislo"],IUPAC),
                ev(2,lang,"atomic number" if en else "protónové číslo","counts","protons" if en else "protóny",ATOMS),
                ev(3,lang,"neutral atom" if en else "neutrálny atóm","electrons_equal","protons" if en else "protóny",ATOMS))
    if kind=="air_identity":
        return (ev(1,lang,s,"kind","mixture" if en else "zmes",AIR),
                ev(2,lang,s,"contains_component","oxygen" if en else "kyslík",AIR),
                ev(3,lang,s,"contains_component","nitrogen" if en else "dusík",AIR))
    if kind=="nitrogen_fraction":
        return (ev(1,lang,s,"nitrogen_volume_percent","78.08",ATMOSPHERE),)
    return ()

def expected_claim(request,kind):
    s=request.entity
    c=request.condition
    if kind=="water_composition": return Claim(RULE,s,"atom_counts_in_molecule","2 H + 1 O",("E1","E2"))
    if kind=="neutral_electrons" and c: return Claim(RULE,s,"neutral_atom_electron_count",c,("E1","E2","E3"))
    if kind=="inverse_atomic_number" and c: return Claim(RULE,s,"atomic_number",c,("E1","E2"))
    if kind=="air_identity": return Claim(RULE,s,"different_chemical_identity",c,("E1","E2","E3"))
    if kind=="nitrogen_fraction": return Claim(RULE,s,"nitrogen_volume_percent","78.08",("E1",))
    return None

def audit(request,kind,evidence,claim,denials):
    # Independently validate the shape, exact referenced premises, values,
    # provenance, scope and vetoes rather than trusting a draft's answer.
    if not isinstance(claim,Claim) or claim.rule!=RULE or claim.subject!=request.entity:
        return False
    trusted={e.id:e for e in snapshot(request,kind)}
    actual={e.id:e for e in evidence}
    if len(actual)!=len(evidence): return False
    if set(claim.evidence_ids)-actual.keys(): return False
    if any(actual[i]!=trusted.get(i) for i in claim.evidence_ids): return False
    # The auditor reconstructs the allowed conclusion independently of the
    # proposal, from evidence and the requested type/condition.
    en=request.language=="EN"
    if kind=="water_composition":
        if request.entity!=("water" if en else "voda") or request.condition!="H2O": return False
        ids=("E1","E2")
        if not set(ids)<=actual.keys(): return False
        # Both the molecular formula and explicit documented counts must agree.
        counts=[(m[1],int(m[2] or "1")) for m in re.finditer(r"([A-Z][a-z]?)([0-9]*)",actual["E1"].value)]
        value=" + ".join(f"{n} {symbol}" for symbol,n in counts)
        if value!=actual["E2"].value:return False
        predicate="atom_counts_in_molecule"
    elif kind in {"neutral_electrons","inverse_atomic_number"}:
        ids=("E1","E2","E3") if kind=="neutral_electrons" else ("E1","E2")
        if not set(ids)<=actual.keys():return False
        value=actual["E1"].value
        if not value.isdigit() or not 1<=int(value)<=118 or value!=request.condition:return False
        if kind=="inverse_atomic_number" and sum(r["protonove_cislo"]==value for r in _elements().values())!=1:return False
        predicate="neutral_atom_electron_count" if kind=="neutral_electrons" else "atomic_number"
    elif kind=="air_identity":
        ids=("E1","E2","E3")
        if not set(ids)<=actual.keys():return False
        if request.entity!=("air" if en else "vzduch") or request.condition!=actual["E2"].value or actual["E2"].value==actual["E3"].value:return False
        predicate,value="different_chemical_identity",actual["E2"].value
    elif kind=="nitrogen_fraction":
        ids=("E1",)
        if not set(ids)<=actual.keys() or request.entity!=("dry air" if en else "suchý vzduch"):return False
        # No rule converts this value to mass percent.
        predicate,value="nitrogen_volume_percent",actual["E1"].value
    else:return False
    if (claim.predicate,claim.value,claim.evidence_ids)!=(predicate,value,ids):return False
    if any(e.negative or assertion(e.language,e.subject,e.predicate,e.value) in denials for e in evidence): return False
    if assertion(request.language,claim.subject,claim.predicate,claim.value) in denials: return False
    return True

def contradicts(graph,request,kind,evidence):
    # Explicit typed graph contradictions veto the reference proof; unrelated
    # textual descriptions and aliases cannot change numbers or units.
    relations=getattr(graph,"relations",())
    if isinstance(relations,dict): relations=relations.values()
    subject=key(request.entity)
    expected={key(e.predicate):key(e.value) for e in evidence if key(e.subject)==subject and e.predicate!="contains_component"}
    if kind=="neutral_electrons": expected["neutral_atom_electron_count"]=request.condition
    aliases={"ma protonove cislo":"atomic_number","has atomic number":"atomic_number",
             "protonove cislo":"atomic_number","atomic number":"atomic_number","formula":"molecular_formula",
             "chemicky vzorec":"molecular_formula","neutral electron count":"neutral_atom_electron_count"}
    for edge in relations:
        if not isinstance(edge,dict): continue
        if kind=="inverse_atomic_number" and key(str(edge.get("source","")))!=subject and aliases.get(key(str(edge.get("relation",""))),key(str(edge.get("relation",""))))=="atomic_number" and str(edge.get("target",""))==request.condition and not edge.get("negated"): return True
        if key(str(edge.get("source","")))!=subject: continue
        p=key(str(edge.get("relation","")))
        p=aliases.get(p,p)
        target=key(str(edge.get("target","")))
        if p in expected and (target!=expected[p] or edge.get("negated") or edge.get("negative")): return True
        if p=="contains_component" and kind=="air_identity" and target in {key("oxygen" if request.language=="EN" else "kyslík"),key("nitrogen" if request.language=="EN" else "dusík")} and (edge.get("negated") or edge.get("negative")): return True
        if kind=="air_identity" and p in {"same_chemical_identity","identical_to","totozny s","is identical to"} and target==key(request.condition) and not edge.get("negated"): return True
    for name,entity in getattr(graph,"entities",{}).items():
        if key(name)!=subject or not isinstance(entity,dict): continue
        for p,value in entity.get("attributes",{}).items():
            p=aliases.get(key(p),key(p))
            if p in expected and isinstance(value,(str,int,float)) and key(str(value))!=expected[p]: return True
    return False

def reply(graph,language,body,*,wrapped=False):
    parsed=parse(body,language)
    if parsed is None:return None
    kind,subject,condition=parsed
    if kind=="water_composition":
        from .molecular_composition import reply as molecular_reply
        if wrapped:
            return None
        return molecular_reply(graph,language,body,force=True)
    en=language=="EN"
    request=Request(language,subject,("what",kind),condition=condition)
    evidence=snapshot(request,kind)
    claim=expected_claim(request,kind)
    from sirius_paths import DATA_ROOT
    try: denials=read_anti_graph(DATA_ROOT/"anti_graph.json")
    except (ValueError,OSError): denials=None
    conflict=contradicts(graph,request,kind,evidence)
    ok=denials is not None and audit(request,kind,evidence,claim,denials) and not conflict
    unknown=not ok
    if not ok:
        msg=("I lack consistent, scoped supporting evidence for this question." if en else "Na túto otázku nemám dostatočné, vzájomne súladné podklady.")
    elif kind=="water_composition":
        msg=("Water has molecular formula H₂O: each molecule has two hydrogen atoms and one oxygen atom." if en else "Voda má molekulový vzorec H₂O: každá molekula obsahuje dva atómy vodíka a jeden atóm kyslíka.")
    elif kind=="neutral_electrons":
        msg=(f"A neutral atom of {subject} has {condition} electrons: its atomic number is {condition}, and a neutral atom has as many electrons as protons." if en else f"Neutrálny atóm prvku {subject} má {condition} elektrónov: jeho protónové číslo je {condition} a neutrálny atóm má rovnaký počet elektrónov a protónov.")
    elif kind=="inverse_atomic_number":
        msg=(f"The element with atomic number {condition} is {subject}." if en else f"Prvok s protónovým číslom {condition} je {subject}.")
    elif kind=="air_identity":
        msg=("No. Air is a mixture of gases, including oxygen and nitrogen; it is not identical to oxygen." if en else "Nie. Vzduch je zmes plynov vrátane kyslíka a dusíka; nie je totožný s kyslíkom.")
    elif kind=="nitrogen_fraction":
        number,basis=condition.split("|")
        if basis=="mass":
            unknown=True
            msg=("I have evidence for about 78.08% nitrogen by volume, not by mass. That does not verify the mass percentage." if en else "Mám doložených približne 78,08 % dusíka podľa objemu, nie podľa hmotnosti. Tým nemožno potvrdiť hmotnostné percento.")
        elif float(number)==78 or float(number)==78.08:
            msg=("Yes, approximately. Dry air contains about 78.08% nitrogen by volume." if en else "Áno, približne. Suchý vzduch obsahuje asi 78,08 % dusíka podľa objemu.")
        else:
            unknown=True
            msg=("The documented approximate value is 78.08% nitrogen by volume." if en else "Doložená približná hodnota je 78,08 % dusíka podľa objemu.")
    _,trace=_result(request,evidence,(claim,) if ok else (),"audited" if ok else "gap",0,() if ok else (("contradictory_evidence",) if conflict else ("missing_evidence",)))
    if unknown and ok: trace["gaps"]=["requested_basis_or_precision_not_verified"]
    if kind=="nitrogen_fraction":
        trace["quantity_basis"]="volume"
        trace["requested_quantity_basis"]=condition.split("|")[1]
    msg="SIRIUS: "+msg
    return {"status":"PARTIAL" if unknown else "OK","message":msg,"response":msg,
            "audit_trace":trace,"knowledge_gap":unknown,"claim_verdict":"unknown" if unknown else "contradicted" if kind=="air_identity" else "supported",
            "inspektor":{"intent":"STRUCTURED_REFERENCE","language":language}}
