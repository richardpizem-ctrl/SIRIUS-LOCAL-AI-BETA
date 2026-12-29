"""Read-only common inventory. Records are evidence candidates, never verdicts.

Each provider keeps provenance and original predicate. No global proof-size
limit on the inventory; the future query layer selects a bounded proof.
No network, mutation, synonym inference or semantic collapse.
"""
from collections import defaultdict
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
import json
from .explanation_contract import key, Evidence, Request, taxonomy_relation
from runtime5.TECHNIC import _attributes, _edges, ALIASES

_ROOT = Path(__file__).resolve().parents[1]
_INACTIVE = {'pending','proposed','quarantined','draft','rejected'}
_METADATA = {'name','nazov','stav','type','detail','zdroj','origin','source_url','envoy_source_url','article_title','aliases','professor_explanation','external_data'}

@dataclass(frozen=True)
class Record:
    layer: str
    language: str
    subject: str
    predicate: str
    value: str
    kind: str
    sources: tuple = ()
    negative: bool = False
    scope: tuple = ()

    @property
    def traceable(self):
        src=dict(self.sources)
        try:link=urlsplit(src.get('source_url',''))
        except (ValueError,TypeError):return False
        return bool(src.get('origin') and link.scheme=='https' and link.hostname and not link.username and not link.password)

    def evidence(self, eid):
        return Evidence(eid,self.language,self.subject,self.kind,self.predicate,self.value,self.sources,self.negative)

class KnowledgeIndex:
    def __init__(self, language, records, aliases):
        self.language=language
        self.records=tuple(records)
        self._aliases={name:tuple(sorted(values)) for name,values in aliases.items()}
        outgoing=defaultdict(list);incoming=defaultdict(list)
        for rec in self.records:
            outgoing[key(rec.subject)].append(rec)
            if rec.kind=='relation':incoming[key(rec.value)].append(rec)
        self._out={k:tuple(v) for k,v in outgoing.items()}
        self._in={k:tuple(v) for k,v in incoming.items()}

    def names(self, term):
        # Only exact normalized whole labels; ambiguous forms are not resolved.
        if not isinstance(term,str) or not term.strip():return ()
        return self._aliases.get(key(term),())

    def resolve(self, term):
        hits=self.names(term)
        return hits[0] if len(hits)==1 else None

    def documented_name(self, term, aspect):
        from .documented_names import lookup
        # Formula/notation case and explicit aspect scope remain authoritative.
        return lookup(term,self.language,aspect,include_elements=True)

    def for_topic(self, term, *, incoming=False, traceable_only=False):
        name=self.resolve(term)
        if name is None:return ()
        rows=self._out.get(key(name),()) + (self._in.get(key(name),()) if incoming else ())
        return tuple(dict.fromkeys(r for r in rows if not traceable_only or r.traceable))


def _sources(src):
    if not isinstance(src,dict):return ()
    keys=('origin','title','article_title','source_url','evidence','verification_status','alias_name','alias_source_title','alias_source_url','alias_evidence')
    out={k:src[k] for k in keys if isinstance(src.get(k),str) and src[k].strip()}
    if 'title' not in out and 'article_title' in out:out['title']=out['article_title']
    return tuple(sorted(out.items()))


def _attributes_entries(attrs):
    for pred,value in attrs.items():
        if not isinstance(pred,str) or pred in _METADATA or pred.endswith('_provenance'):continue
        if isinstance(value,dict):
            v=value.get('text')
            if isinstance(v,str) and v.strip():yield pred,v,_sources(value)
        elif isinstance(value,(str,int,float)) and not isinstance(value,bool) and str(value).strip():
            provenance=attrs.get(pred+'_provenance',{})
            yield pred,str(value),_sources(provenance)


def build(graph,language):
    if language not in {'SK','EN'}:raise ValueError('unsupported language')
    records=[];names=defaultdict(set)
    def register(label, *aliases):
        if not isinstance(label,str) or not key(label):return
        for name in (label,*aliases):
            if isinstance(name,str) and key(name):names[key(name)].add(label)
    def add(layer,a,p,b,kind,src=(),negative=False,scope=()):
        if not all(isinstance(v,str) and v.strip() for v in (a,p,b)):return
        records.append(Record(layer,language,a,p,b,kind,tuple(sorted(src)),negative,scope))
    # Local graph. Attribute source is field-specific, never inherited onto a relation.
    with getattr(graph,'write_lock',nullcontext()):
        local_entities=deepcopy(getattr(graph,'entities',{}))
        local_edges=deepcopy(_edges(graph))
        for name,entity in local_entities.items():
            if not isinstance(name,str):continue
            attrs=_attributes(entity)
            if attrs.get('type')=='alias':continue
            register(name)
            for pred,value,src in _attributes_entries(attrs):add('kg',name,pred,value,'attribute',src)
        for edge in local_edges:
            if edge.get('status') in _INACTIVE:continue
            a,p,b=edge['source'],edge['relation'],edge['target']
            if key(p) in ALIASES:
                # Record alias but do not grant unreviewed alias resolution.
                add('kg',a,p,b,'alias',_sources(edge));continue
            add('kg',a,'is_a' if taxonomy_relation(p) else p,b,'relation',_sources(edge),edge.get('negated') is True or edge.get('negative') is True or edge.get('polarity')=='negative')
    # Curated pack adapters use their existing loaders/validation and keep distinct predicates.
    from . import classification_pack,geometry_reference,comparison_profiles,documented_names,material_presence,structured_data,earth_reference
    data=classification_pack._load()
    if data:
        nodes,sources,links,overview,_=data
        labels={n:v[language][0] for n,v in nodes.items()}
        for n,v in nodes.items():register(labels[n],*v[language])
        for a,b,source in links:add('classification',labels[a],'is_a',labels[b],'relation',zip(('origin','title','source_url'),sources[source]))
        for tag,predicate in [('disjoint','disjoint_with'),('diets','diet_class'),('clues','behavior')]:
            for a,b,source in overview.get('logic',{}).get(tag,[]):
                if a in labels and source in sources and (tag=='clues' or b in labels):add('classification',labels[a],predicate,b if tag=='clues' else labels[b],'relation',zip(('origin','title','source_url'),sources[source]))
    data=geometry_reference.load()
    if data:
        nodes,_,_,_=data;labels,rows=geometry_reference.snapshot(data,language)
        for n,v in nodes.items():register(labels[n],*v[language])
        for e in rows:add('geometry',e.subject,e.predicate,e.value,e.kind,e.sources,e.negative)
    from . import quantifier_reference
    data=quantifier_reference.load()
    if data:
        nodes,sources,facts=data
        labels={n:v[language][0] for n,v in nodes.items()}
        for n,v in nodes.items():register(labels[n],*v[language])
        for a,p,b,source,negative,note in facts:
            src=tuple(zip(('origin','title','source_url'),sources[source]))+(('evidence',note),)
            add('quantifier_reference',labels[a],p,labels[b],'relation',src,negative)
    from runtime5 import chemistry_reference
    for row in chemistry_reference._elements().values():
        label=row['nazov' if language=='SK' else 'name_en']; label=label.lower();register(label)
        target='chemický prvok' if language=='SK' else 'chemical element';register(target)
        src=(('origin','IUPAC'),('title','Periodic Table of Elements'),('source_url','https://iupac.org/what-we-do/periodic-table-of-elements/'))
        add('chemistry',label,'is_a',target,'relation',src)
        add('chemistry',label,'symbol',row['znacka'],'attribute',src)
        add('chemistry',label,'atomic_number',row['protonove_cislo'],'attribute',src)
    for label,(axis,common,feature,source) in comparison_profiles._PROFILES[language].items():
        register(label);src=tuple(zip(('origin','title','source_url'),source))
        add('comparison',label,'comparison_common',common,'attribute',src,scope=(axis,))
        add('comparison',label,'comparison_feature',feature,'attribute',src,scope=(axis,))
    path=_ROOT/'knowledge_packs/question_aspects_v1.json'
    data=json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema')!='sirius.question-aspects.v1':raise ValueError('invalid aspects pack')
    from .topic_resolution import exact_label_matches
    for name,row in data['languages'][language].items():
        label=name
        if row.get('match_stored_label') and name not in local_entities:
            candidates={n:local_entities[n] for n in local_entities if key(n)==key(name)}
            hits=exact_label_matches(name,candidates,local_edges,language)
            if len(hits)==1:label=hits[0]
        # A reviewed classification alias can bind the count-only supplement
        # to its canonical taxon, not to an arbitrary homonym.
        if row.get('count_only') and name not in local_entities and len(names.get(key(name),()))==1:
            label=next(iter(names[key(name)]))
        register(label,name)
        for pred,value,src in _attributes_entries(row['attributes']):add('aspects',label,pred,value,'attribute',src,scope=('count',) if row.get('count_only') else ())
    from .molecular_composition import reference_records
    for name,predicate,value,src in reference_records(language):
        register(name)
        add('molecular_reference',name,predicate,value,'attribute',src)
    for e in material_presence._snapshot(language):
        a,b=e.subject.lower(),e.value.lower();register(a);register(b)
        add('material_presence',a,e.predicate,b,e.kind,e.sources,e.negative)
    for kind,label in [('water_composition','voda' if language=='SK' else 'water'),
                       ('air_identity','vzduch' if language=='SK' else 'air'),
                       ('nitrogen_fraction','suchý vzduch' if language=='SK' else 'dry air')]:
        for e in structured_data.snapshot(Request(language,label,('check','reference')),kind):
            register(e.subject);add('structured',e.subject,e.predicate,e.value,e.kind,e.sources,e.negative)
    representative=next(iter(chemistry_reference._elements().values()))['nazov' if language=='SK' else 'name_en']
    for kind in ('neutral_electrons','inverse_atomic_number'):
        for e in structured_data.snapshot(Request(language,representative,('check','reference')),kind)[1:]:
            register(e.subject);add('structured',e.subject,e.predicate,e.value,e.kind,e.sources,e.negative)
    planet='planéta zem' if language=='SK' else 'planet earth'
    register(planet)
    for pred in ('definition','order'):
        add('earth',planet,pred,earth_reference.LANGUAGE[language][pred],'attribute',earth_reference.SOURCE)
    for row in documented_names._load():
        if row.language==language:
            # Aspect-limited names are exposed as evidence, not global aliases.
            add('documented_names',row.alias,'alternate_name',row.canonical,'alias',(('title',row.source_title),('source_url',row.source_url)),scope=row.aspects)
    return KnowledgeIndex(language,records,names)


def aspect_view(graph, language, *, include_causes=False, include_counts=False):
    """Read an explicit local supplement without modifying either saved graph."""
    entities = dict(graph.entities)
    path = Path(__file__).resolve().parents[1] / 'knowledge_packs' / 'question_aspects_v1.json'
    if path.is_file():
        pack = json.loads(path.read_text(encoding='utf-8'))
        if pack.get('schema') != 'sirius.question-aspects.v1':
            raise ValueError('Unsupported question-aspects pack')
        # Build the spelling index once; never scan the whole graph for each
        # supplement or redirect an explicit graph alias.
        from collections import defaultdict
        from .explanation_contract import key as folded_key
        from .topic_resolution import exact_label_matches
        from runtime5.TECHNIC import _edges
        folded = defaultdict(list)
        for name in entities:
            folded[folded_key(name)].append(name)
        graph_edges = None
        for key, record in pack.get('languages', {}).get(language, {}).items():
            if not isinstance(record, dict) or not isinstance(record.get('attributes'), dict):
                raise ValueError('Invalid question-aspects entity')
            if record.get("count_only") and not include_counts:
                continue
            # Keep current graph attributes authoritative. Only fill absent aspects.
            if key not in entities and record.get('match_stored_label'):
                candidates = folded.get(folded_key(key), ())
                if candidates:
                    if graph_edges is None:
                        graph_edges = _edges(graph)
                    label_keys = exact_label_matches(key, {n: entities[n] for n in candidates}, graph_edges, language)
                    if len(label_keys) == 1:
                        key = label_keys[0]
            current = entities.get(key, {})
            attrs = dict(record['attributes'])
            if not include_causes and key not in entities and set(attrs) == {"causes_by_condition"}:
                continue
            attrs.update(current.get('attributes', current) if isinstance(current, dict) else {})
            entities[key] = {'attributes': attrs}
    return entities

