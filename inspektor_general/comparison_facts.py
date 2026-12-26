"""Compare only matching typed axes and independently audited premises, offline.

A missing value is never a difference; a common word in two descriptions is
never a shared property. Reference records are not persisted to either graph.
"""
from . import general, auditor, question_types as types
from .explanation_contract import Evidence, Request, key
from .topic_resolution import exact, surface, has_alias_edge, qualified_candidates, exact_label_matches
from runtime5.TECHNIC import _edges, taxonomy_path

_IUPAC = (("origin", "IUPAC"), ("title", "Periodic Table of Elements"),
          ("source_url", "https://iupac.org/what-we-do/periodic-table-of-elements/"))


def _gap(language):
    return ("I have no supported common property for these two topics." if language == "EN" else
            "Pre tieto dva pojmy nemám doloženú spoločnú vlastnosť.")


def _lines(common, contrast, language, common_only=False):
    en = language == "EN"
    lines = []
    if common:
        lines.append(("In common: " if en else "Spoločné: ") + "; ".join(common) + ".")
    if contrast and not common_only:
        lines.append(("Comparison: " if en else "Porovnanie: ") + "; ".join(contrast) + ".")
    return "\n".join(lines) or _gap(language)


def _trace_part(label, trace):
    return {"label": label, "audit_trace": trace}


def _taxonomy(graph, pair, language, common_only):
    from . import classification_pack as pack
    from sirius_paths import DATA_ROOT
    data = pack._load()
    if not data:
        return None
    nodes, _, links, info, aliases = data
    index = aliases[language]
    def endpoint(term):
        asked=key(surface(term,language))
        if node:=pack._node(index,asked,language):
            return node
        from .grammar_forms import resolve_entity_form, resolve_index_form
        labels={n:v[language][0] for n,v in nodes.items()}
        _,hits=resolve_entity_form(term,language,labels,role="comparison")
        if hits:
            # Do not let a legacy fallback turn a rejected collision into
            # an apparently unambiguous comparison.
            return resolve_index_form(index,term,language,"comparison",labels=labels,graph=graph)
        if language=="SK":
            from .question_types import inflected_topic
            matches=set(inflected_topic(asked,index,key))
            if asked.endswith("com") and asked[:-3]+"ec" in index:
                matches.add(asked[:-3]+"ec")
            choices={index[n] for n in matches if n in index}
            if len(choices)==1:
                return choices.pop()
        return None
    ids = tuple(endpoint(term) for term in pair)
    if not all(ids) or ids[0] == ids[1]:
        return None
    labels, evidence, disputed = pack._snapshot(data, graph, language)
    try:
        denied = auditor.read_anti_graph(DATA_ROOT / "anti_graph.json")
    except (OSError, ValueError):
        return _gap(language), []
    denied = denied | {(lang, key(labels[a]), predicate, key(labels[b]))
                       for lang, source, predicate, target in denied
                       if lang == language and predicate == "taxonomy"
                       and (a := index.get(source)) and (b := index.get(target))}
    if any(labels[n] in disputed for n in ids):
        return _gap(language), []
    def audit(a, b):
        return pack._audit(labels[a], labels[b], language, evidence, denied, disputed)
    # Compare nearest independently supported common ancestor; no pair table.
    candidates = []
    for node in nodes:
        if node in ids:
            continue
        paths = [taxonomy_path(labels[a], labels[node], evidence) for a in ids]
        if not all(paths):
            continue
        traces = [audit(a, node) for a in ids]
        if all(t["verdict"] == "audited" for t in traces):
            candidates.append((sum(map(len, paths)), max(map(len, paths)), node, traces))
    common, contrast, parts = [], [], []
    if candidates:
        _, _, node, traces = min(candidates, key=lambda x: (x[0], x[1], x[2]))
        common.append(f"{labels[ids[0]]} + {labels[ids[1]]} → {labels[node]}")
        parts.extend(_trace_part(labels[a], t) for a,t in zip(ids,traces))
    if not common_only:
        parents = [[(b, audit(a,b)) for x,b,_ in links if x == a] for a in ids]
        parents = [[(b,t) for b,t in side if t["verdict"] == "audited"] for side in parents]
        if all(len(side)==1 for side in parents) and parents[0][0][0] != parents[1][0][0]:
            for a,side in zip(ids,parents):
                b,t=side[0]
                contrast.append(f"{labels[a]} → {labels[b]}")
                parts.append(_trace_part(labels[a],t))
    if not parts:
        # A known but unsupported typed pair must not silently fall back to a guess.
        return _gap(language), []
    return _lines(common, contrast, language, common_only), parts


def _material_endpoint(graph, term, language):
    from runtime5.chemistry_reference import reference_lookup, _elements
    from .question_answering import knowledge_view, resolve_topic, answer_question
    from .documented_names import lookup, resolve
    en = language == "EN"
    entities, edges = knowledge_view(graph, language), _edges(graph)
    raw = term.strip()
    plain = surface(raw,language)
    # An unqualified English Mercury need not denote the element.
    if en and plain == "mercury":
        return None
    if qualified_candidates(raw, entities, language) and not resolve_topic(raw,entities,edges,language):
        return None
    import re
    names = reference_lookup(raw if not en else re.sub(r"^(?:a|an|the)\s+", "", raw, flags=re.I), en)
    documented=lookup(raw,language,("what","definition"),include_elements=True)
    if len(names)==1:
        name=names[0]
        table=next((r for r in _elements().values() if r["name_en" if en else "nazov"]==name),None)
        if table:
            name_evidence=None
            if documented and documented.match in {"formula","element_symbol"}:
                # Same case-sensitive proof used by ordinary symbol questions.
                # An accentless legacy alias must not veto an exact, documented
                # canonical spelling (e.g. Ca -> vápnik).
                _, problem=resolve(documented,raw,entities,edges)
                if problem not in {None,"missing"} or documented.canonical!=name:
                    return None
                name_evidence=documented.evidence()
            else:
                for term in (raw,name):
                    if has_alias_edge(term,edges,language) and not exact_label_matches(term,entities,edges,language):
                        return None
                matches=resolve_topic(raw,entities,edges,language)
                if matches and (len(matches)!=1 or key(matches[0])!=key(name)):
                    return None
            kind="chemical element" if en else "chemický prvok"
            symbol_rel="has symbol" if en else "má značku"
            number_rel="has atomic number" if en else "má protónové číslo"
            return name, [("is_a",kind,_IUPAC),(symbol_rel,table["znacka"],_IUPAC),
                          (number_rel,table["protonove_cislo"],_IUPAC)], name_evidence
    # Other reviewed materials supply the same typed categorical axis from
    # their own local records (e.g. steel), without hardcoding any pair.
    from runtime5.TECHNIC import _attributes
    from .question_types import inflected_topic
    from urllib.parse import urlsplit
    known=[n for n,entry in entities.items() if isinstance(_attributes(entry).get("comparison_material_kind"),dict)]
    documented_candidate=bool(documented and documented.match=="formula" and documented.canonical in known)
    if not documented_candidate and not any(key(plain)==key(n) for n in known) and (en or not inflected_topic(key(plain),known,key)):
        return None
    row=answer_question(graph,{"topic":term,"kind":"what","aspect":"definition"},language,raw_text=term,strict_topic=True,comparison_operand=True)
    trace=row.get("audit_trace") or {}
    if row.get("status")!="OK" or trace.get("verdict")!="audited" or trace.get("retries") or row.get("entity") not in known:
        return None
    name=row["entity"]
    rec=_attributes(entities[name])["comparison_material_kind"]
    value=rec.get("text")
    try:
        url=urlsplit(rec.get("source_url",""))
        if not isinstance(value,str) or not value.strip() or not rec.get("origin") or url.scheme!="https" or not url.hostname or url.username or url.password:
            return None
    except (ValueError,TypeError):
        return None
    if rec.get("negated") or rec.get("polarity")=="negative" or rec.get("status") in {"pending","proposed","quarantined","draft","rejected"}:
        return None
    return name, [("is_a",value,tuple((k,rec[k]) for k in ("origin","title","source_url") if k in rec))], trace.get("name_evidence") if documented_candidate else None


def _materials(graph,pair,language,common_only):
    from .element_classification import _negative
    endpoints=[_material_endpoint(graph,t,language) for t in pair]
    if not all(endpoints) or endpoints[0][0]==endpoints[1][0]:
        return None
    en=language=="EN"
    a,b=endpoints
    shown=[x[0] for x in endpoints]
    common,contrast,parts=[],[],[]
    # Compare only predicates available on both sides. A difference of values
    # does not mean a topic lacks every other property of its counterpart.
    left={p:(v,s) for p,v,s in a[1]}; right={p:(v,s) for p,v,s in b[1]}
    for predicate in (p for p in left if p in right):
        av,asrc=left[predicate]; bv,bsrc=right[predicate]
        same=av==bv
        if common_only and not same:
            continue
        traces=[]
        for (name,_,name_evidence),(value,source) in zip(endpoints,((av,asrc),(bv,bsrc))):
            ev=[Evidence("E1",language,name,"relation",predicate,value,source)]
            if predicate=="is_a" and value in {"chemical element","chemický prvok"}:
                ev.extend(_negative(graph,language,name,value))
            # Reject explicit opposing evidence or contradictory single-valued
            # reference property (not mere absence from the graph).
            conflict=False
            for edge in _edges(graph):
                if key(edge["source"])!=key(name) or key(edge["relation"])!=key(predicate):
                    continue
                if edge.get("status") in {"pending","proposed","quarantined","draft","rejected"}:
                    continue
                neg=edge.get("negated") is True or edge.get("polarity")=="negative"
                if (neg and key(edge["target"])==key(value)) or (predicate!="is_a" and not neg and edge["target"]!=value):
                    conflict=True
            if conflict:
                break
            _,trace=general.run(Request(language,name,("compare","property")),tuple(ev),relation_keys=(key(predicate).replace("_"," "),))
            if trace["verdict"]!="audited" or trace["retries"] or len(trace["claims"])!=1:
                break
            if name_evidence:
                trace["name_evidence"]=name_evidence
            traces.append(trace)
        if len(traces)!=2:
            continue
        label={"is_a":("druh látky","kind of substance"),"has symbol":("značka","symbol"),"má značku":("značka","symbol"),
               "has atomic number":("protónové číslo","atomic number"),"má protónové číslo":("protónové číslo","atomic number")}[predicate][int(en)]
        if same:
            common.append(f"{shown[0]} + {shown[1]}: {label} – {av}")
        else:
            contrast.append(f"{label}: {shown[0]} = {av}, {shown[1]} = {bv}")
        parts.extend(_trace_part(n[0],trace) for n,trace in zip(endpoints,traces))
    return _lines(common,contrast,language,common_only),parts


def compare_reference(graph,pair,language,*,common_only=False):
    return _taxonomy(graph,pair,language,common_only) or _materials(graph,pair,language,common_only)


# Only axes whose semantics are defined by the existing question router.
_STRUCTURED = (*((axis,label) for axis,label in types.COUNT_LABELS.items()),
               (types.MATERIAL,("materiál","material")), (types.INGREDIENTS,("zloženie","composition")),
               (types.DIET,("potrava","diet")), (types.HABITAT,("výskyt","habitat")),
               (types.USE,("použitie","use")))


def compare_structured(graph,entities,language,*,common_only=False):
    if len(entities)!=2 or not all(entities) or entities[0]==entities[1]:
        return None
    from .question_answering import knowledge_view, _collect_evidence, ATTRIBUTES, RELATIONS
    view=knowledge_view(graph,language,include_counts=True)
    edges=_edges(graph)
    if any(name not in view for name in entities):
        return None
    common,contrast,parts=[],[],[]
    en=language=="EN"
    for aspect,labels in _STRUCTURED:
        snapshots=[]
        for name in entities:
            req=Request(language,name,aspect)
            ev=_collect_evidence(req,view,edges)
            if not ev or any(x.negative for x in ev):
                break
            _,trace=general.run(req,ev,attribute_keys=ATTRIBUTES.get(aspect,()),relation_keys=RELATIONS.get(aspect,()))
            if trace["verdict"]!="audited" or trace["retries"]:
                break
            # No guessing from prose similarity, and no contradictory single
            # property. Compare exact canonical stored values only.
            values={c["value"] for c in trace["claims"] if c["subject"]==name}
            if not values or len(values)>4:
                break
            snapshots.append((values,trace))
        if len(snapshots)!=2:
            continue
        (a,at),(b,bt)=snapshots
        shared=a & b
        if common_only and not shared:
            continue
        label=labels[int(en)]
        if shared:
            common.append(label+": "+", ".join(sorted(shared)))
        if not common_only and (a!=b):
            contrast.append(f"{label}: {entities[0]} = {', '.join(sorted(a))}, {entities[1]} = {', '.join(sorted(b))}")
        if common_only:
            for trace in (at,bt):
                trace["claims"]=[c for c in trace["claims"] if c["value"] in shared]
                ids={eid for c in trace["claims"] for eid in c["evidence_ids"]}
                trace["evidence"]=[e for e in trace["evidence"] if e["evidence_id"] in ids]
        parts.extend(_trace_part(n,t) for n,t in zip(entities,(at,bt)))
        if len(parts)>=8:
            break
    return (_lines(common,contrast,language,common_only),parts) if parts else None
