"""Discover missing identities in reviewed local reference data, without writing.

The candidate is not a fact. Re-run the existing independent sentence auditor
against an isolated overlay; only its success permits a ready-for-review item.
"""
from types import SimpleNamespace
from .knowledge_index import build
from .grammar_forms import known_matches, literal_matches
from .topic_resolution import qualified_candidates
from .explanation_contract import key
from runtime5.TECHNIC import _edges, ALIASES, _node
from runtime5.kg_schema import make_entity

_LAYERS = {'classification', 'geometry', 'chemistry', 'material_presence'}


def reference_catalog(language):
    empty = SimpleNamespace(entities={}, relations=[])
    index = build(empty, language)
    candidates = {}
    for r in index.records:
        if r.layer not in _LAYERS or not r.traceable or r.negative or r.kind != 'relation':
            continue
        for label in (r.subject, r.value):
            if index.resolve(label) == label and label == label.lower():
                candidates.setdefault(label, r)
    return candidates


def discover(graph, language, proposal, *, catalog=None, anti_graph_path=None):
    """Return an audited candidate and its reference anchor, never mutate KG."""
    from .auditor import audit_professor_relationship
    if not isinstance(proposal, dict):
        return None
    edges = _edges(graph)
    literal, relation = proposal.get('literal_target'), proposal.get('relation')
    if not isinstance(literal,str) or not isinstance(relation,str):
        return None
    if known_matches(literal,graph.entities,edges,language,relation):
        return None  # includes multiple local matches; no overriding ambiguity
    if qualified_candidates(literal,graph.entities,language):
        return None
    if any(_node(e['relation']) in ALIASES and literal_matches(literal,e['source'],language,relation) for e in edges):
        return None  # unreviewed/ambiguous graph alias is not silently overridden
    catalog = reference_catalog(language) if catalog is None else catalog
    hits = [label for label in catalog if literal_matches(literal,label,language,relation)]
    if len(hits)!=1:
        return None
    label=hits[0]
    if any(key(n)==key(label) for n in graph.entities) or qualified_candidates(label,graph.entities,language):
        return None
    anchor=catalog[label]
    overlay = SimpleNamespace(entities={**graph.entities,label:make_entity(label,{'nazov':label})},
                              relations=graph.relations,quality_quarantine=getattr(graph,'quality_quarantine',[]))
    reason,edge=audit_professor_relationship(overlay,language,proposal,anti_graph_path=anti_graph_path)
    if reason!='audited' or edge is None or edge['target']!=label:
        return None
    return label,anchor,edge
