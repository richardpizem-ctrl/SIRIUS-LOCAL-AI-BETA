"""Quantifier operands and bounded typed evidence from the common inventory."""
from collections import defaultdict, deque
from .explanation_contract import Evidence, key
from .grammar_forms import resolve_entity_form, graph_form_matches
from .knowledge_index import build
from . import auditor
from runtime5.TECHNIC import _edges, ALIASES
from .topic_resolution import surface

MAX_SNAPSHOT=512
_TYPES={"is_a","diet_class","disjoint_with","distinct_individual_from"}
_BAD={"pending","proposed","quarantined","draft","rejected"}

def snapshot(graph, language, phrase, *, operands=None):
    from . import classification_pack, geometry_reference, quantifier_reference
    from .logical_queries import _pair
    inventory=build(graph,language)
    # Reviewed pack aliases use their canonical label. A conflicting local alias
    # vetoes that identity; plain accent/case differences are not new entities.
    known=defaultdict(set)
    for loader in (classification_pack._load,geometry_reference.load,quantifier_reference.load):
        data=loader()
        if data:
            for row in data[0].values():
                label=row[language][0]
                for alias in row[language]:known[key(alias)].add(label)
    def canon(name):
        hits=known.get(key(name),set())
        if len(hits)==1:return next(iter(hits))
        if hits:return None
        hits=inventory.names(name)
        if len(hits)==1:return hits[0]
        return None
    relations=[]
    for r in inventory.records:
        if r.kind!="relation" or r.scope or r.predicate not in _TYPES:continue
        a,b=canon(r.subject),canon(r.value)
        if not a or not b or a==b:continue
        # Untraceable positive claims cannot prove anything. Keep them as
        # conflict signals only if accompanied by actual counter-evidence.
        relations.append((a,r.predicate,b,r.sources,r.negative))
    nodes={n for a,p,b,src,negative in relations for n in (a,b)}
    labels={n:n for n in nodes}
    aliases=defaultdict(set)
    for alias,values in inventory._aliases.items():
        for label in values:
            target=canon(label)
            if target in nodes:aliases[alias].add(target)
    for alias,values in known.items():
        for label in values:
            if label in nodes:aliases[alias].add(label)
    # Resolve each operand using the shared language-aware forms. Do not
    # choose among multiple exact or inflected identities.
    def resolve(term):
        term=surface(term,language)
        if not term:return None
        direct=aliases.get(key(term),set())
        if direct:return next(iter(direct)) if len(direct)==1 else None
        candidates=set()
        for role in ("membership","comparison"):
            _,hits=resolve_entity_form(term,language,labels,role=role,include_exact=False)
            candidates.update(hits)
        if len(candidates)!=1:return None
        result=next(iter(candidates))
        for role in ("membership","comparison"):
            local=graph_form_matches(term,getattr(graph,"entities",{}),_edges(graph),language,role)
            if any(canon(n)!=result for n in local):return None
        return result
    if operands is not None:
        a,b=(resolve(term) for term in operands)
        pair=(a,b) if a and b and a!=b else None
    else:
        pair=_pair({},phrase,language,resolver=resolve)
    if not pair:return None,(),set(),frozenset()
    # Full connected components (including explicit negatives) prevent a
    # candidate proof from ignoring a conflicting alternative. The scope
    # never acts as proof of absence. Oversized components fail closed.
    near=defaultdict(set)
    for a,p,b,src,negative in relations:
        near[a].add(b);near[b].add(a)
    scope=set(pair);todo=deque(pair)
    while todo:
        n=todo.popleft()
        for related in near[n]-scope:
            scope.add(related);todo.append(related)
        if len(scope)>MAX_SNAPSHOT:raise ValueError("quantifier scope too large")
    relevant=list(dict.fromkeys(row for row in relations if row[0] in scope and row[2] in scope))
    if len(relevant)>MAX_SNAPSHOT:raise ValueError("quantifier evidence too large")
    # Prefer traceable duplicates when the same fact appears in multiple
    # providers. Untraceable records cannot mask a valid positive premise.
    def complete(src):
        d=dict(src);return bool(d.get("origin") and d.get("title") and d.get("source_url"))
    relevant.sort(key=lambda row:(not complete(row[3]),row[0],row[1],row[2],row[4],row[3]))
    evidence=tuple(Evidence(f"E{i}",language,a,"relation",p,b,src,negative)
                   for i,(a,p,b,src,negative) in enumerate(relevant,1))
    disputed=set()
    for edge in _edges(graph):
        if edge.get("status") in _BAD or key(edge["relation"]) not in ALIASES:continue
        a,b=canon(edge["source"]),canon(edge["target"])
        if a in scope and a!=b:disputed.add(a)
    from sirius_paths import DATA_ROOT
    denied=auditor.read_anti_graph(DATA_ROOT/"anti_graph.json")
    unique={alias:next(iter(v)) for alias,v in aliases.items() if len(v)==1}
    denied=denied | {(lang,key(unique.get(a,a)),p,key(unique.get(b,b))) for lang,a,p,b in denied if lang==language}
    return pair,evidence,disputed,denied
