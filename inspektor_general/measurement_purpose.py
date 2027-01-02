"""Bounded read-only measurement proofs. Neither a verb fragment nor is_a grants a fact.

Scope is an independently sourced explicit measurement_scope_all_subtypes
relation, with an exact universal statement in its evidence metadata. Existing
unscoped graphs do not acquire any new facts by migration.
"""
from contextlib import nullcontext
from dataclasses import dataclass
import re
from .explanation_contract import Claim, Request, assertion, key, LIMIT, taxonomy_relation
from .knowledge_index import build, Record
from .question_types import MEASURES, MEASURED_BY, USE
from .topic_resolution import surface, qualified_candidates, has_alias_edge, original_term
from .grammar_forms import graph_form_matches
from runtime5.TECHNIC import _edges, _attributes

MEASURE = {'measures','measure','meria','meraju','measured quantity','merana velicina'}
PURPOSE = {'used for','is used for','has purpose','serves as','sluzi','sluzi na','pouziva sa','pouziva sa na','vyuziva sa na'}
SCOPE = 'measurement_scope_all_subtypes'
DEFINITION = {'definition','definicia','definition_brief','zhrnutie','summary','envoy_aspect_use','stored_use_excerpt'}
GENERIC = {'device','instrument','tool','equipment','apparatus','pristroj','zariadenie','nastroj','pomocka','vybavenie'}
# The explicit qualification guard is generic; no subject-specific answer or fact is encoded.
BAD_SOURCE = {'user','pouzivatel','unknown','neznamy','stored_envoy'}
BAD_STATUS = {'user_asserted','unverified_input','unverified','unknown'}

@dataclass(frozen=True)
class Proof:
    instrument: str
    quantity: str
    rule: str
    premises: tuple


def _slovak_measurement_purpose(proof):
    """Use a grammatical form only if the audited premise contains it."""
    from .grammar_forms import grammatical_forms
    forms=grammatical_forms(proof.quantity,"SK","vyrába sa z")-{proof.quantity}
    documented={form for form in forms for premise in proof.premises
                if re.search(r"\bmeranie\s+"+re.escape(form)+r"(?!\w)",premise.value,re.IGNORECASE)}
    if len(documented)==1:
        return f"{proof.instrument}: slúži na meranie {next(iter(documented))}."
    return f"{proof.instrument}: slúži na meranie veličiny „{proof.quantity}“."


def relation_role(predicate):
    p=key(predicate).replace('_',' ')
    if p in MEASURE:return 'measures'
    if p in PURPOSE:return 'purpose'
    if p in {'does not measure','do not measure','nemeria','nemeraju'}:return 'negative_measure'
    if key(predicate)==SCOPE:return SCOPE
    if taxonomy_relation(predicate):return 'is_a'
    return ''


def credible(record):
    s=dict(record.sources)
    return (record.traceable and key(s.get('origin','')) not in BAD_SOURCE
            and s.get('verification_status') not in BAD_STATUS and not record.scope)


class View:
    def __init__(self,graph,language):
        self.language=language;self.index=build(graph,language)
        self.entities=getattr(graph,'entities',{});self.edges=_edges(graph)
        self.records=self.index.records
        self._resolved={}
        self.inactive={name for name,row in self.entities.items() if _attributes(row).get('type')=='alias'
                       or _attributes(row).get('status') in {'pending','proposed','quarantined','draft','rejected'}}
        self.scoped_attrs=set()
        for name,row in self.entities.items():
            attrs=_attributes(row)
            for pred in DEFINITION:
                for record in (attrs.get(pred),attrs.get(pred+'_provenance')):
                    if isinstance(record,dict) and (record.get('negative') is True or record.get('negated') is True or record.get('polarity')=='negative'
                       or record.get('status') in {'pending','proposed','quarantined','draft','rejected'}
                       or any(record.get(k) for k in ('scope','condition','conditions','applies_to','qualifier','qualifiers'))):
                        self.scoped_attrs.add((name,pred))
        self.scoped_edges={(e['source'],relation_role(e['relation']),e['target']) for e in self.edges
                           if any(e.get(k) for k in ('scope','condition','conditions','applies_to','qualifier','qualifiers'))}
        self.out={}
        for row in self.records:self.out.setdefault(row.subject,[]).append(row)

    def resolve(self,term):
        if not isinstance(term,str) or not term.strip():return None
        term=surface(term,self.language)
        if term in self._resolved:return self._resolved[term]
        if has_alias_edge(term,self.edges,self.language) or qualified_candidates(term,self.entities,self.language):
            value=None
        else:
            hits=self.index.names(term)
            if not hits: hits=graph_form_matches(term,self.entities,self.edges,self.language,'definition')
            value=hits[0] if len(hits)==1 and hits[0] not in self.inactive else None
        self._resolved[term]=value
        return value

    def candidate_subjects(self):
        """Only candidates with relevant evidence, plus possible scoped descendants."""
        roots={r.subject for r in self.records if r.kind=='relation' and relation_role(r.predicate)==SCOPE}
        subjects={r.subject for r in self.records if (r.kind=='relation' and relation_role(r.predicate) in {'measures','purpose','negative_measure'})
                  or (r.kind=='attribute' and key(r.predicate) in DEFINITION and re.search(r'\b(?:meranie|measure|measuring)\b',key(r.value)))}
        descendants=set(roots)
        for _ in range(2):
            descendants|={r.subject for r in self.records if r.kind=='relation' and relation_role(r.predicate)=='is_a' and r.value in descendants}
        return tuple(sorted(subjects|descendants))

    def exact(self,term):
        # Stored identities must match the canonical node, not an alias or a
        # neighboring grammatical form. A canonical spelling is exact here.
        return self.resolve(term)==term

    def quantity(self,phrase):
        if not isinstance(phrase,str) or not phrase.strip() or len(phrase)>100:return None
        if not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,4}",phrase.strip(),re.UNICODE):return None
        if set(key(phrase).split()) & {'and','or','not','rather','than','with','but','a','alebo','ani','nie','bez','s','so','ale'}:return None
        value=self.resolve(phrase)
        return value if value and self.exact(value) else None

    def value(self,row):
        role=relation_role(row.predicate) if row.kind=='relation' else ''
        if row.kind=='relation' and role in {'measures','negative_measure'}:
            return row.value if self.exact(row.value) else None
        if row.kind=='relation' and role=='purpose':
            v=key(row.value)
            m=re.fullmatch(r'(?:meranie|na meranie) (.+)',v) if self.language=='SK' else re.fullmatch(r'(?:measuring|to measure|measurement of) (.+)',v)
            return self.quantity(m[1]) if m else None
        if row.kind=='attribute' and key(row.predicate) in DEFINITION:
            # Use a complete, explicitly subject-bound first sentence. A
            # later sentence, unrelated clause, comparison or disjunction
            # never supplies a measurement claim.
            text=row.value.strip();sent=re.split(r'(?<=[.!?])\s+',text,maxsplit=1)[0].rstrip('.')
            s=key(sent);subject=re.escape(key(row.subject))
            if self.language=='SK':
                pattern=rf'{subject} (?:je|su) (?:pristroj|zariadenie|nastroj|pristroje|zariadenia|nastroje) (?:(?:sluziace|sluziaci|sluziaca|urcene|urceny|urcena) )?na meranie (.+)'
                direct=rf'{subject} (?:sluzi|sluzia|pouziva sa|pouzivaju sa) na meranie (.+)'
            else:
                pattern=rf'(?:(?:a|an|the) )?{subject} (?:is|are) (?:(?:a|an) )?(?:device|instrument|tool|devices|instruments|tools) (?:used to measure|for measuring|for the measurement of) (.+)'
                direct=rf'(?:(?:a|an|the) )?{subject} (?:is|are) used to measure (.+)'
            if re.search(r'\b(?:nie|not|never|neither|alebo|or|but|ale)\b',s):return None
            m=re.fullmatch(pattern,s) or re.fullmatch(direct,s)
            if not m:return None
            if row.predicate=='zhrnutie' or row.predicate=='envoy_aspect_use':
                article=dict(row.sources).get('article_title')
                if not article or key(article)!=key(row.subject):return None
            return self.quantity(m[1])
        return None

    def scope_valid(self,scope,parent,quantity):
        if (scope.kind!='relation' or relation_role(scope.predicate)!=SCOPE or scope.negative
            or scope.subject!=parent or scope.value!=quantity or not self.trusted(scope)):return False
        statement=key(dict(scope.sources).get('evidence','')).rstrip('.')
        required=(f'all subtypes of {key(parent)} measure {key(quantity)}' if self.language=='EN'
                  else f'vsetky podtypy {key(parent)} meraju {key(quantity)}')
        return statement==required

    def trusted(self,row):
        return (credible(row) and (row.subject,relation_role(row.predicate),row.value) not in self.scoped_edges
                and (row.subject,row.predicate) not in self.scoped_attrs)

    def local(self,subject):
        """Direct measurement before the narrower definition fallback."""
        rows=self.out.get(subject,())
        direct=[];secondary=[];negative=set();has_direct=False
        for row in rows:
            role=relation_role(row.predicate) if row.kind=='relation' else ''
            if role in {'measures','negative_measure'}:has_direct=True
            v=self.value(row)
            if not v or not self.trusted(row):continue
            if row.negative or role=='negative_measure':negative.add(v);continue
            rule='measurement_relation' if role=='measures' else 'measurement_purpose' if role=='purpose' else 'measurement_definition'
            p=Proof(subject,v,rule,(row,))
            (direct if role=='measures' else secondary).append(p)
        return (direct if has_direct else secondary),negative,has_direct or bool(secondary)

    def paths(self,start):
        # No generic parent classes and no cycles. Max two type steps, to
        # keep the reconstructed path and provenance bounded.
        queue=[(start,(),frozenset({start}))]
        while queue:
            node,chain,seen=queue.pop(0)
            if len(chain)>=2:continue
            if chain:
                _,negative,authoritative=self.local(node)
                if negative or authoritative:continue
            for row in self.out.get(node,()):
                parent=row.value
                if (row.kind!='relation' or relation_role(row.predicate)!='is_a' or row.negative or not self.trusted(row)
                    or not self.exact(parent) or parent in seen or key(parent) in GENERIC):continue
                steps=(*chain,row);yield parent,steps
                queue.append((parent,steps,seen|{parent}))

    def propose(self,subject):
        if not self.exact(subject):return ()
        direct,negative,authoritative=self.local(subject)
        if authoritative or negative:return tuple(direct)
        answers=[]
        for parent,links in self.paths(subject):
            candidates,neg,_=self.local(parent)
            values={p.quantity for p in candidates}
            if neg or len(values)!=1:continue
            for p in candidates:
                if p.rule!='measurement_relation':continue
                for scope in self.out.get(parent,()):
                    if self.scope_valid(scope,parent,p.quantity):
                        answers.append(Proof(subject,p.quantity,'measurement_inherited',(*links,*p.premises,scope)))
        # Conflicting inherited values are not automatically multiple features.
        return tuple(answers) if len({p.quantity for p in answers})<=1 else ()


def verify(view,p,denials,quarantine):
    """Independent ordered-premise reconstruction against a fresh view."""
    from .unified_audit import canonical_denials
    if not isinstance(p,Proof) or not isinstance(p.premises,tuple) or not 1<=len(p.premises)<=4:
        return 'invalid_proof'
    if not view.exact(p.instrument) or not view.exact(p.quantity):return 'ambiguous_or_unavailable'
    denials=canonical_denials(view.index,denials)
    blocked=set()
    for q in quarantine:
        if q.get('kind')=='relation':
            item=q.get('record',{});a,b,c=(item.get(k) for k in ('source','relation','target'))
            if all(isinstance(s,str) for s in (a,b,c)):blocked.add((key(a),key(b),key(c)))
        elif q.get('kind')=='attribute':
            item=q.get('record',{});a,b,c=(item.get(k) for k in ('subject','attribute','value'))
            if isinstance(c,dict):c=c.get('text')
            if all(isinstance(s,str) for s in (a,b,c)):blocked.add((key(a),key(b),key(c)))
    def veto(a,pred,value):
        roles={pred}
        if relation_role(pred) in {'measures','negative_measure'} or pred=='measures':roles|=MEASURE|{'measures','meria'}
        return any(assertion(view.language,a,r,value) in denials or (key(a),key(r),key(value)) in blocked for r in roles)
    if veto(p.instrument,'measures',p.quantity):return 'denied_by_anti_graph'
    snapshot=set(view.records)
    for row in p.premises:
        if not isinstance(row,Record) or row not in snapshot or row.language!=view.language:return 'missing_or_changed_premise'
        if row.negative or not view.trusted(row) or not view.exact(row.subject):return 'unverified_relation_origin'
        if veto(row.subject,row.predicate,row.value):return 'denied_by_anti_graph'
        if row.kind=='relation' and any(r.negative and r.kind=='relation' and relation_role(r.predicate)==relation_role(row.predicate) and r.value==row.value for r in view.out.get(row.subject,())):return 'contradictory_evidence'
    subject,premises=p.instrument,p.premises
    direct,neg,authoritative=view.local(subject)
    if p.quantity in neg:return 'contradictory_evidence'
    if p.rule=='measurement_inherited':
        if authoritative or neg or len(premises) not in (3,4):return 'invalid_measurement_scope'
        node=subject;seen={subject}
        for link in premises[:-2]:
            if (link.kind!='relation' or relation_role(link.predicate)!='is_a' or link.subject!=node
                or link.value in seen or key(link.value) in GENERIC or not view.exact(link.value)):
                return 'invalid_measurement_scope'
            node=link.value;seen.add(node)
            if link!=premises[-3]:
                _,mid_neg,mid_direct=view.local(node)
                if mid_neg or mid_direct:return "invalid_measurement_scope"
        measured,scope=premises[-2:]
        if (measured.kind!='relation' or relation_role(measured.predicate)!='measures' or measured.subject!=node
            or measured.value!=p.quantity or not view.scope_valid(scope,node,p.quantity)):
            return 'invalid_measurement_scope'
        parent_values,parent_neg,_=view.local(node)
        if parent_neg or {x.quantity for x in parent_values}!={p.quantity}:return 'contradictory_evidence'
        for other,_ in view.paths(subject):
            vals,no,_=view.local(other)
            if no:continue
            vv={x.quantity for x in vals if x.rule=='measurement_relation'}
            if len(vv)==1 and p.quantity not in vv and any(view.scope_valid(s,other,next(iter(vv))) for s in view.out.get(other,())):
                return 'contradictory_evidence'
    else:
        if len(premises)!=1:return 'invalid_proof'
        row=premises[0];role=relation_role(row.predicate) if row.kind=='relation' else ''
        rule='measurement_relation' if role=='measures' else 'measurement_purpose' if role=='purpose' else 'measurement_definition' if row.kind=='attribute' else ''
        if p.rule!=rule or row.subject!=subject or view.value(row)!=p.quantity:return 'invalid_proof'
        if p.rule!='measurement_relation' and any(relation_role(x.predicate) in {'measures','negative_measure'} for x in view.out.get(subject,()) if x.kind=='relation'):return 'invalid_proof'
    return 'audited'


def answer(graph,question,language,*,context_entity=None,raw_text=None):
    from .general import _result
    from .unified_audit import registries
    aspect=(question['kind'],question['aspect']);en=language=='EN';inverse=aspect==MEASURED_BY
    term=question.get('topic') or context_entity
    if term and question.get('topic'):term=original_term(raw_text,term).strip('"\' ')
    if not term:
        if aspect==USE:return None
        return {'action':'QUESTION_ANSWER','question':dict(question),'evidence':[],'status':'NEEDS_CLARIFICATION','knowledge_gap':True,'message': 'Which instrument do you mean?' if en else 'Ktorý prístroj máš na mysli?'}
    topic=None;proposals=[];reasons=();accepted=[]
    try:
        with getattr(graph,'write_lock',nullcontext()):
            view=View(graph,language);topic=view.resolve(term)
            if topic is None:
                if aspect==USE:return None
                reasons=('missing_evidence',)
            else:
                subjects=view.candidate_subjects() if inverse else (topic,)
                for subject in subjects:
                    proposals.extend(p for p in view.propose(subject) if not inverse or p.quantity==topic)
                if not proposals:
                    if aspect==USE and not view.local(topic)[1] and not view.local(topic)[2]:return None
                    reasons=('missing_evidence',)
                else:
                    # No candidate is itself an answer. Re-read all original
                    # records and reconstruct every ordered premise.
                    latest=View(graph,language);denials,quarantine=registries(graph)
                    audited=[(p,verify(latest,p,denials,quarantine) if latest.resolve(term)==topic and (p.quantity if inverse else p.instrument)==topic else "wrong_topic_or_language") for p in proposals]
                    rejected=[why for _,why in audited if why!='audited']
                    if rejected:reasons=tuple(dict.fromkeys(rejected))
                    else:
                        seen=set()
                        for p,_ in sorted(audited,key=lambda v:len(v[0].premises)):
                            k=(p.instrument,p.quantity)
                            if k not in seen:seen.add(k);accepted.append(p)
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        reasons=('anti_graph_unavailable',);accepted=[]
    resolved=topic
    if not topic:topic=term
    base={'action':'QUESTION_ANSWER','question':{**question,'topic':topic},'entity':resolved}
    request=Request(language,topic,aspect)
    premises=tuple(dict.fromkeys(r for p in accepted for r in p.premises))
    if len(premises)>LIMIT or len(accepted)>LIMIT:accepted=[];premises=();reasons=('evidence_limit',)
    rows=tuple(r.evidence(f'E{i}') for i,r in enumerate(premises,1));by_record=dict(zip(premises,rows))
    claims=tuple(Claim(p.rule,p.instrument,'measurement_purpose' if aspect==USE else 'measures' if en else 'meria',p.quantity,tuple(by_record[r].id for r in p.premises)) for p in accepted)
    verdict='audited' if claims else 'rejected' if reasons and reasons!=('missing_evidence',) else 'gap'
    trace=_result(request,rows,claims,verdict,0,reasons or (() if claims else ('missing_evidence',)))[1]
    if claims:
        if aspect==USE:message='\n'.join(f'{p.instrument}: used to measure {p.quantity}.' if en else _slovak_measurement_purpose(p) for p in accepted)
        elif inverse:message=(f'Documented instruments for {topic}: ' if en else f'Doložené meracie prístroje pre veličinu {topic}: ')+', '.join(p.instrument for p in accepted)+'.'
        else:message='\n'.join(f'{p.instrument} measures {p.quantity}.' if en else f'{p.instrument} — meria → {p.quantity}.' for p in accepted)
    else:message='I do not have sufficiently sourced measurement evidence.' if en else 'Nemám dostatočne doložený podklad o meraní.'
    return {**base,'status':'OK' if claims else 'NEEDS_CLARIFICATION','knowledge_gap':not bool(claims),'message':'SIRIUS: '+message,'response':'SIRIUS: '+message,'audit_trace':trace,'evidence':trace['evidence']}


def compare(graph,pair,language,*,common_only=False):
    """A matching property axis, never a guess at exclusivity or missing values."""
    en=language=='EN'
    try:
        view=View(graph,language)
        names=tuple(view.resolve(t) for t in pair)
        if len(names)!=2 or not all(names) or names[0]==names[1]:return None
        possible=set(view.candidate_subjects())
        if not all(name in possible for name in names):return None
        outputs=[answer(graph,{'topic':n,'kind':'what','aspect':'measures'},language,raw_text=n) for n in names]
        if not all(o and o['status']=='OK' and o['audit_trace']['verdict']=='audited' for o in outputs):return None
        traces=[o['audit_trace'] for o in outputs]
        values=[{c['value'] for c in t['claims']} for t in traces]
        shared=values[0]&values[1]
        lines=[]
        if shared:lines.append(('In common: measured quantity — ' if en else 'Spoločné: meraná veličina – ')+', '.join(sorted(shared))+'.')
        if not common_only:lines.append(('Comparison: documented measurements — ' if en else 'Porovnanie: doložené merané veličiny – ')+'; '.join(f'{n}: {", ".join(sorted(v))}' for n,v in zip(names,values))+'.')
        if not lines:return None
        parts=[]
        for n,t in zip(names,traces):
            c=[c for c in t['claims'] if not common_only or c['value'] in shared]
            ids={i for claim in c for i in claim['evidence_ids']}
            parts.append({'label':n,'audit_trace':{**t,'claims':c,'evidence':[e for e in t['evidence'] if e['evidence_id'] in ids]}})
        return '\n'.join(lines),parts
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return None
