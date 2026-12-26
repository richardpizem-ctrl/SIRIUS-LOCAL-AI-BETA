"""Bounded, sourced bilingual geometry pack. No writes or online lookups.

Physical approximation, apparent shape and qualified crown shape are independent
predicates; none is a taxonomic edge or an identity rule.
"""
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path
import re
from urllib.parse import urlsplit

from runtime5.TECHNIC import ALIASES, _edges, _attributes, taxonomy_path
from sirius_knowledge_exchange import strict_json
from . import auditor
from .classification_pack import _pair
from .explanation_contract import Evidence, Claim, Draft, Request, PACK_CLASSIFICATION, TAXONOMY_CHAIN, key, taxonomy_relation
from .general import _result, run

_PATH = Path(__file__).resolve().parents[1] / "knowledge_packs" / "geometry_v1.json"
_REL = {"is_a", "base_shape", "approximate_shape", "apparent_shape", "often_approximate_crown_shape"}
_LABELS = {
    "definition": ("Definícia", "Definition"), "dimension": ("Rozmery priestoru", "Spatial dimensions"),
    "sides": ("Počet strán", "Sides"), "vertices": ("Počet vrcholov", "Vertices"),
    "faces": ("Počet stien", "Faces"), "edges": ("Počet hrán", "Edges"),
    "bases": ("Počet podstáv", "Bases"), "apices": ("Počet vrcholov mimo podstavy", "Apices"),
    "angle_sum": ("Súčet vnútorných uhlov", "Interior angle sum"),
    "base_shape": ("Tvar podstavy", "Base shape"), "base_description": ("Tvar podstavy", "Base shape"),
    "volume_formula": ("Vzorec objemu", "Volume formula"), "is_a": ("Patrí medzi", "Is a type of"),
    "physical_shape": ("Skutočný tvar", "Physical shape"), "approximate_shape": ("Približný tvar", "Approximate shape"),
    "appearance": ("Vzhľad pri splne", "Appearance at full moon"), "apparent_shape": ("Zdanlivý tvar", "Apparent shape"),
    "crown_shape": ("Tvar koruny", "Crown shape"),
    "often_approximate_crown_shape": ("Častý približný tvar koruny", "Often approximate crown shape"),
}
_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}
_SHAPE = {"physical_shape", "approximate_shape", "appearance", "apparent_shape", "crown_shape", "often_approximate_crown_shape"}
_GROUPS = {"solid", "plane"}

@lru_cache(maxsize=1)
def load():
    try:
        if _PATH.stat().st_size > 131072: return None
        data = strict_json(_PATH.read_bytes())
        if data["schema"] != "sirius.geometry.v1": return None
        nodes, sources, facts = (data[k] for k in ("nodes", "sources", "facts"))
        if not 1 <= len(nodes) <= 64 or not 1 <= len(facts) <= 256: return None
        aliases = {lang:{} for lang in ("SK", "EN")}
        for n, names in nodes.items():
            if not isinstance(n,str) or not n: return None
            for lang, index in aliases.items():
                values = names[lang]
                if not isinstance(values,list) or not values: return None
                for name in values:
                    if not isinstance(name,str) or not key(name) or key(name) in index: return None
                    index[key(name)] = n
        for origin,title,url in sources.values():
            site=urlsplit(url)
            if not origin or not title or site.scheme!="https" or not site.hostname or site.username or site.password: return None
        seen=set()
        for subject,predicate,value,source in facts:
            if subject not in nodes or predicate not in _LABELS or source not in sources: return None
            if (subject,predicate) in seen: return None
            seen.add((subject,predicate))
            if predicate in _REL:
                if not isinstance(value,str) or value not in nodes or subject==value: return None
            elif not isinstance(value,dict) or set(value)!={"SK","EN"} or any(not isinstance(v,str) or not v.strip() for v in value.values()): return None
        return nodes,sources,facts,aliases
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return None


def _name(term,index,language,*,role=None,labels=None,graph=None):
    if role:
        from .grammar_forms import resolve_index_form
        return resolve_index_form(index,term,language,role,labels=labels,graph=graph)
    term=key(term)
    if language=="EN": term=re.sub(r"^(?:a|an|the) ","",term)
    return index.get(term)


def snapshot(data,language):
    nodes,sources,facts,_=data
    labels={i:n[language][0] for i,n in nodes.items()}
    evidence=[]
    for i,(a,p,v,s) in enumerate(facts,1):
        origin,title,url=sources[s]
        evidence.append(Evidence(f"E{i}",language,labels[a],"relation" if p in _REL else "attribute",p,
            labels[v] if p in _REL else v[language],(("origin",origin),("title",title),("source_url",url))))
    return labels,tuple(evidence)


def _scope(graph,index,labels,evidence,language):
    """Negative/contradictory typed local records and wrong aliases veto the reference.

    Never reinterpret unsourced prose as identity, and never write any evidence.
    """
    expected={(index[key(e.subject)],e.predicate):e for e in evidence}
    disputed=set(); conflicts=set()
    with getattr(graph,"write_lock",nullcontext()):
        for edge in _edges(graph):
            if edge.get("status") in _INACTIVE: continue
            a=index.get(key(edge["source"])); b=index.get(key(edge["target"])); p=key(edge["relation"])
            if not a: continue
            if p in ALIASES and b!=a: disputed.add(labels[a]);continue
            p=p.replace(" ","_")
            if taxonomy_relation(edge["relation"]):p="is_a"
            e=expected.get((a,p))
            if e is None:continue
            if edge.get("negated") is True or edge.get("negative") is True or edge.get("polarity")=="negative":
                if key(edge["target"])==key(e.value) or (b and labels[b]==e.value): conflicts.add((e.subject,e.predicate))
            elif p!="is_a" and key(edge["target"])!=key(e.value) and (not b or labels[b]!=e.value): conflicts.add((e.subject,e.predicate))
        for name,entity in getattr(graph,"entities",{}).items():
            a=index.get(key(name))
            if not a: continue
            for p,v in _attributes(entity).items():
                e=expected.get((a,key(p).replace(" ","_")))
                if e and p!="definition" and isinstance(v,(str,int,float)) and not isinstance(v,bool) and key(str(v))!=key(e.value):
                    conflicts.add((e.subject,e.predicate))
    return disputed,conflicts


_OPEN = {
 "SK": [(r"(?:co je|co su) (.+)","definition"),(r"co vies o (.+)","overview"),
         (r"(?:kam patri|do akej skupiny patri) (.+)","classification"),
         (r"(?:aky|aky skutocny) tvar ma (.+)","shape"),(r"aky tvar ma koruna (.+)","shape"),
         (r"ako vyzera (.+)","shape"),(r"aky je tvar podstavy (.+)","base"),(r"aku podstavu ma (.+)","base"),
         (r"kolko (?:rozmerov|dimenzii) ma (.+)","dimension"), (r"kolko stran ma (.+)","sides"),
         (r"kolko vrcholov ma (.+)","vertices"),(r"kolko stien ma (.+)","faces"),
         (r"kolko hran ma (.+)","edges"),(r"kolko podstav ma (.+)","bases"),
         (r"(?:aky je sucet vnutornych uhlov|kolko stupnov maju vnutorne uhly) (.+)","angle_sum"),
         (r"(?:aky je vzorec objemu|vzorec objemu) (.+)","volume_formula")],
 "EN": [(r"what (?:is|are) (.+)","definition"),(r"what do you know about (.+)","overview"),
         (r"what (?:type|kind|class) of (?:figure|solid|shape) is (.+)","classification"),
         (r"what is (.+) classified as","classification"),(r"what shape (?:is|are) (.+)","shape"),
         (r"what shape does (.+) have","shape"),(r"what does (.+) look like","shape"),
         (r"what is the shape of (.+)","shape"),(r"what (?:is the shape of the base of|base shape does) (.+?)(?: have)?","base"),
         (r"how many dimensions does (.+) have","dimension"),(r"how many sides does (.+) have","sides"),
         (r"how many vertices does (.+) have","vertices"),(r"how many faces does (.+) have","faces"),
         (r"how many edges does (.+) have","edges"),(r"how many bases does (.+) have","bases"),
         (r"what is the (?:interior )?angle sum of (.+)","angle_sum"),
         (r"what is the volume formula (?:for|of) (.+)","volume_formula")],
}
_SHAPE_POLAR={"SK":r"ma (.+?) tvar (.+)","EN":r"does (.+?) have (?:the |a )?shape of (.+)"}


def _parse(body,lang,index,wrapped,*,labels=None,graph=None):
    from .topic_resolution import original_term
    norm=key(body.strip().rstrip("?.! "))
    if not wrapped:
        # Specific forms before broad definition; exact matched names only.
        for pattern,aspect in reversed(_OPEN[lang]):
            if m:=re.fullmatch(pattern,norm):
                if n:=_name(original_term(body,m[1]),index,lang,role="definition" if aspect=="definition" else "overview" if aspect=="overview" else None,labels=labels,graph=graph): return n,aspect,None,False
    if not wrapped and (m:=re.fullmatch(_SHAPE_POLAR[lang],norm)):
        a,b=(_name(x,index,lang) for x in m.groups())
        if a and b: return a,"shape",b,False
    if not wrapped and lang=="EN" and (m:=re.fullmatch(r"is (.+?) (cone|sphere|cylinder|cube|disk|circle)[ -]shaped",norm)):
        a,b=(_name(x,index,lang) for x in m.groups())
        if a and b:return a,"shape",b,False
    if pair:=_pair(body,lang,index,wrapped,labels=labels,graph=graph):
        a,b,neg,_=pair;return a,"taxonomy",b,neg
    if not wrapped:
        for pattern in ((r"(?:uved )?priklady (.+)|ake (.+) poznas|ktore (.+) poznas",) if lang=="SK" else (r"(?:list|give) examples of (.+)|which (.+) do you know",)):
            if m:=re.fullmatch(pattern,norm):
                if n:=_name(next(x for x in m.groups() if x),index,lang):return n,"examples",None,False
    return None


def _response(subject,lang,trace,message,claim_verdict=None):
    r={"entity":subject,"status":"OK","message":message,"response":message,"audit_trace":trace,
       "evidence":trace["evidence"],"knowledge_gap":trace["verdict"]!="audited",
       "inspektor":{"intent":"GEOMETRY_REFERENCE","language":lang}}
    if claim_verdict is not None:r["claim_verdict"]=claim_verdict
    return r


def _read(rows,subject,lang,disputed,conflicts):
    request=Request(lang,subject,("what","geometry_reference"))
    if subject in disputed or any(e.value in disputed for e in rows if e.kind=="relation"):
        return _result(request,rows,(),"rejected",0,("alias_topic_mismatch",))[1]
    if any((e.subject,e.predicate) in conflicts for e in rows):
        return _result(request,rows,(),"rejected",0,("contradictory_evidence",))[1]
    return run(request,rows,attribute_keys={key(e.predicate) for e in rows if e.kind=="attribute"},
               relation_keys={key(e.predicate).replace("_"," ") for e in rows if e.kind=="relation"})[1]


def _membership(subject,target,lang,evidence,disputed,conflicts):
    request=Request(lang,subject,PACK_CLASSIFICATION,condition=target)
    relations=tuple(e for e in evidence if e.predicate=="is_a")
    path=taxonomy_path(subject,target,relations)
    if not path:return _result(request,(),(),"gap",0,("missing_evidence",))[1]
    rows=tuple(e for e in relations if e.id in path)
    if any(e.subject in disputed or e.value in disputed for e in rows):
        return _result(request,rows,(),"rejected",0,("alias_topic_mismatch",))[1]
    if any((e.subject,e.predicate) in conflicts for e in rows):return _result(request,rows,(),"rejected",0,("contradictory_evidence",))[1]
    from sirius_paths import DATA_ROOT
    try: denials=auditor.read_anti_graph(DATA_ROOT/"anti_graph.json")
    except (ValueError,OSError):return _result(request,rows,(),"rejected",0,("anti_graph_unavailable",))[1]
    verdict=auditor.inspect(request,rows,Draft(request,(Claim(TAXONOMY_CHAIN,subject,"taxonomy",target,path),)),denials)
    return _result(request,rows,verdict.claims,verdict.status,0,verdict.reasons)[1]


def _dimension_distinction(subject,target,lang,evidence,disputed,conflicts):
    request=Request(lang,subject,("check","geometry_identity"),condition=target)
    rows=tuple(e for e in evidence if e.predicate=="dimension" and e.subject in {subject,target})
    if len(rows)!=2 or subject in disputed or target in disputed or any((e.subject,e.predicate) in conflicts for e in rows):
        return None
    a=next(e for e in rows if e.subject==subject);b=next(e for e in rows if e.subject==target)
    if a.value==b.value:return None
    from sirius_paths import DATA_ROOT
    try: denied=auditor.read_anti_graph(DATA_ROOT/"anti_graph.json")
    except (ValueError,OSError):return None
    claim=Claim("geometry_dimension_distinction",subject,"different_spatial_dimension",target,(a.id,b.id))
    verdict=auditor.inspect(request,rows,Draft(request,(claim,)),denied)
    return (_result(request,rows,verdict.claims,verdict.status,0,verdict.reasons)[1],a.value,b.value)


def _format(trace,lang):
    return "\n".join(_LABELS[c["predicate"]][lang=="EN"]+": "+c["value"] for c in trace["claims"] if c["predicate"] in _LABELS)


def reply(graph,language,body,*,wrapped=False):
    if not isinstance(body,str) or len(body)>180 or language not in ("SK","EN"):return None
    data=load()
    if data is None:return None
    _,_,_,aliases=data; index=aliases[language]
    parsed=_parse(body,language,index,wrapped,labels={n:v[language][0] for n,v in data[0].items()},graph=graph)
    if parsed is None:return None
    a,aspect,b,neg=parsed; requested_shape=aspect=="shape"; labels,evidence=snapshot(data,language); subject=labels[a]; en=language=="EN"
    own=tuple(e for e in evidence if e.subject==subject)
    gap="I cannot confirm this from the available geometry evidence." if en else "Z dostupných geometrických podkladov to neviem potvrdiť."
    disputed,conflicts=_scope(graph,index,labels,evidence,language)
    if aspect=="taxonomy":
        distinction=_dimension_distinction(subject,labels[b],language,evidence,disputed,conflicts)
        if distinction:
            trace,d1,d2=distinction
            if trace["verdict"]!="audited":return _response(subject,language,trace,gap,"unknown")
            prefix=("Yes. " if neg else "No. ") if en else ("Áno. " if neg else "Nie. ")
            message=prefix+(f"{subject}: {d1}D; {labels[b]}: {d2}D. They are not the same geometric form." if en else
                f"{subject}: {d1}D; {labels[b]}: {d2}D. Nejde o rovnaký geometrický útvar.")
            return _response(subject,language,trace,message,"supported" if neg else "contradicted")
        if any(e.predicate in _SHAPE for e in own):
            # Geometric likeness of a physical object cannot prove is_a.
            aspect="shape"
        else:
            trace=_membership(subject,labels[b],language,evidence,disputed,conflicts)
            if trace["verdict"]!="audited":return _response(subject,language,trace,gap,"unknown")
            text=f"{subject} → {labels[b]}"; prefix=("No. " if neg else "Yes. ") if en else ("Nie. " if neg else "Áno. ")
            return _response(subject,language,trace,prefix+text,"contradicted" if neg else "supported")
    if aspect=="examples" or (aspect=="definition" and a in _GROUPS):
        traces=[]
        for n in labels:
            if n==a:continue
            tr=_membership(labels[n],subject,language,evidence,disputed,conflicts)
            if tr["verdict"]=="audited":traces.append((labels[n],tr))
        own_trace=_read(tuple(e for e in own if e.predicate in {"definition","dimension"}),subject,language,disputed,conflicts)
        if own_trace["verdict"]!="audited":return _response(subject,language,own_trace,gap)
        text=_format(own_trace,language)
        if traces:text+="\n"+("Examples: " if en else "Príklady: ")+", ".join(n for n,_ in traces)+"."
        result=_response(subject,language,own_trace,text)
        if traces:
            result.pop("audit_trace");result["comparison_audit"]=[{"label":n,"audit_trace":t} for n,t in [(subject,own_trace),*traces]]
        return result
    if aspect=="definition":
        selected=tuple(e for e in own if e.predicate=="definition")
        # Do not intercept ordinary Moon/time/tree definitions; only handle shape separately.
        if not selected:return None
    elif aspect=="overview":selected=own if any(e.predicate=="definition" for e in own) else ()
    elif aspect=="classification":selected=tuple(e for e in own if e.predicate=="is_a")
    elif aspect=="shape":
        selected=tuple(e for e in own if e.predicate in _SHAPE)
        if not selected and not b:selected=tuple(e for e in own if e.predicate=="definition")
    elif aspect=="base":selected=tuple(e for e in own if e.predicate in {"base_shape","base_description"})
    else:
        selected=tuple(e for e in own if e.predicate==aspect or (aspect=="vertices" and e.predicate=="apices"))
    if not selected and aspect=="overview":return None
    trace=_read(selected,subject,language,disputed,conflicts)
    if trace["verdict"]!="audited":return _response(subject,language,trace,gap,"unknown" if b else None)
    text=_format(trace,language)
    if b is not None:
        if requested_shape and any(c["predicate"] in {"approximate_shape","apparent_shape"} and c["value"]==labels[b] for c in trace["claims"]):
            return _response(subject,language,trace,("Approximately, yes. " if en else "Približne áno. ")+text,"supported")
        # Shape references are qualified support, not exact-identity truth values.
        text=("The stored evidence distinguishes shape from identity. " if en else "Podklady rozlišujú tvar od totožnosti. ")+text
        return _response(subject,language,trace,text,"unknown")
    return _response(subject,language,trace,text)
