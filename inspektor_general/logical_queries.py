"""Bounded, typed logical queries. The local world is open: missing is unknown.

The language grammar recognizes operators and two endpoints, not fixed pairs.
Sourced pack facts and explicit graph type links are the only premises.
"""
from contextlib import nullcontext
import re
from urllib.parse import urlsplit
from . import auditor, classification_pack as pack, general
from .explanation_contract import Evidence, Claim, Draft, Request, assertion, key, taxonomy_relation, LIMIT
from runtime5.TECHNIC import _edges, taxonomy_path, ALIASES

_QUANT = {
    'SK': re.compile(r'(?:su|je|patria|patri) (nie vsetky|nie vsetci|vsetky|vsetci|vsetko|kazdy|kazda|kazde|niektore|niektori|ziadne|ziadni) (.+)'),
    'EN': re.compile(r'(?:are|is|do|does) (not all|all|every|each|some|any|no) (.+)'),
}
_STATEMENT = {
    'SK': re.compile(r'(nie vsetky|nie vsetci|vsetky|vsetci|kazdy|kazda|kazde|niektore|niektori|ziadne|ziadni) (.+?) (?:su|patria medzi) (.+)'),
    'EN': re.compile(r'(not all|all|every|each|some|any|no) (.+?) (?:are|belong to) (.+)'),
}
# Existential negative membership is the logical complement of a universal:
# a positive verdict still requires a sourced counterexample, not merely a
# failed search for class membership. Match complete clauses and preserve the
# explicit operand boundary rather than concatenating potentially ambiguous
# multiword labels. No entity names or answer pairs belong here.
_EXISTENTIAL_NEGATIVE = {
    'SK': (
        re.compile(r'(?:existuje|existuju|je (?:nejaky|nejaka|nejake|aspon jeden|aspon jedna|aspon jedno)|su (?:nejake|nejaki)) (.+?)(?:,\s*| )(?:ktory|ktora|ktore|ktori) nie (?:je|su)(?: (.+))?'),
        re.compile(r'su (?:niektore|niektori) (.+?) nie(?: (.+))?'),
        re.compile(r'(?:niektore|niektori) (.+?) nie su(?: (.+))?'),
    ),
    'EN': (
        re.compile(r"(?:is there|are there) (.+?) (?:that|which|who) (?:is not|are not|isn't|aren't)(?: (.+))?"),
        re.compile(r'are some (.+?) not(?: (.+))?'),
        re.compile(r"some (.+?) (?:are not|aren't)(?: (.+))?"),
    ),
}


def existential_negative_operands(text, language, *, wrapped=False):
    """Return the two explicit endpoints of a bounded existential clause."""
    if len(text)>220:return None
    norm=key(text.strip().rstrip('?! .').replace('’', "'"))
    for i,pattern in enumerate(_EXISTENTIAL_NEGATIVE[language]):
        if i==2 and not (wrapped or text.rstrip().endswith("?")):
            continue  # bare declarative input is not a question
        if match:=pattern.fullmatch(norm):
            # The first Slovak operand may be followed by a comma; do not
            # treat that syntactic delimiter as part of the canonical label.
            return match[1].rstrip(', '),match[2] or ''
    return None


_CLUE = {
    'SK': re.compile(r'(?:kolko (noh|kolies|sedadiel) ma|ktory|ake) (zivocich|zviera|stroj|vozidlo|vec)(?:,)? ktore?y? (.+)'),
    'EN': re.compile(r'(?:how many (legs|wheels|seats) does|which|what) (?:the |an? )?(animal|machine|vehicle|thing) (?:that |which )?(.+?)(?: have)?'),
}
# Phrases map to a typed relation, NEVER to an entity or a number.
_BEHAVIOR = {'SK': {'spriada siete':'builds_webs','tká siete':'builds_webs','pletie siete':'builds_webs','stavia siete':'builds_webs','vytvara siete':'builds_webs','si tka pavucinu':'builds_webs','tka pavucinu':'builds_webs','spriada pavucinu':'builds_webs'},
             'EN': {'spins webs':'builds_webs','builds webs':'builds_webs','makes webs':'builds_webs','weaves webs':'builds_webs','spins a web':'builds_webs','builds a web':'builds_webs','weaves a web':'builds_webs'}}
_COUNTS={'noh':'leg_count','legs':'leg_count','kolies':'wheel_count','wheels':'wheel_count','sedadiel':'seat_count','seats':'seat_count'}
_INVERSE={'SK':re.compile(r'(?:ktore|ake) (?:zivocichy|zvierata|entity|pojmy) patria medzi (.+)|(?:uved )?priklady (.+)'),
          'EN':re.compile(r'which (?:animals|entities|things) (?:are|belong to) (.+)|(?:(?:list|give) )?examples of (.+)')}
_BAD={'pending','proposed','quarantined','draft','rejected'}


def _response(language, message, *, status='PARTIAL', trace=None, parts=None, verdict='unknown', intent='LOGIC_QUERY', entity=None):
    out={'entity':entity,'status':status,'message':message,'response':message,'knowledge_gap':status!='OK',
         'claim_verdict':verdict,'inspektor':{'intent':intent,'language':language}}
    if trace is not None: out.update(audit_trace=trace,evidence=trace['evidence'])
    if parts is not None: out['comparison_audit']=parts
    return out


def _snapshot(graph, language):
    data=pack._load()
    if not data: raise ValueError('classification unavailable')
    nodes,sources,_,overview,aliases=data
    labels,base,disputed=pack._snapshot(data,graph,language)
    index={k:labels[v] for k,v in aliases[language].items()}
    evidence=list(base)
    def add(a,p,b,src=(),negative=False):
        evidence.append(Evidence(f'E{len(evidence)+1}',language,a,'relation',p,b,tuple(src),negative))
    def source(name):
        return tuple(zip(('origin','title','source_url'),sources[name]))
    logic=overview.get('logic',{})
    if not isinstance(logic,dict) or set(logic)-{'disjoint','diets','clues','diet_groups'}: raise ValueError('invalid logic records')
    for tag,predicate in (('disjoint','disjoint_with'),('diets','diet_class'),('clues','behavior')):
        rows=logic.get(tag,[])
        if not isinstance(rows,list) or len(rows)>16: raise ValueError('invalid logic records')
        for a,b,src in rows:
            if a not in labels or src not in sources or (tag!='clues' and b not in labels) or (tag=='clues' and b!='builds_webs'):
                raise ValueError('invalid logic edge')
            add(labels[a],predicate,b if tag=='clues' else labels[b],source(src))
    # New local facts join the same proof mechanism only with explicit types,
    # precise endpoints and edge-level source. Do not mine legacy prose/aliases.
    raw_nodes=getattr(graph,'entities',{})
    names={}
    for name in raw_nodes:
        if isinstance(name,str): names.setdefault(key(name),set()).add(name)
    edges=_edges(graph)
    alias_keys={key(e['source']) for e in edges if key(e['relation']) in ALIASES and e.get('status') not in _BAD}
    def canonical(term):
        k=key(term)
        if k in index: return index[k]
        if k in alias_keys or len(names.get(k,()))!=1 or term not in raw_nodes or len(term)<3: return None
        return term
    for edge in edges:
        if edge.get('status') in _BAD: continue
        typ=key(edge['relation'])
        if taxonomy_relation(typ): typ='is_a'
        elif typ not in {'diet_class','disjoint_with','behavior'}: continue
        a=canonical(edge['source']); b=edge['target'] if typ=='behavior' else canonical(edge['target'])
        if not a or not b or a==b: continue
        negative=edge.get('negated') is True or edge.get('polarity')=='negative'
        src={k:edge.get(k) for k in ('origin','title','source_url')}
        if not src['title']: src['title']=edge.get('article_title')
        if not negative:
            if not all(isinstance(v,str) and v for v in src.values()):
                if a not in index.values() or (typ!='behavior' and b not in index.values()): continue
                src={}
            else:
                url=urlsplit(src['source_url'])
                if url.scheme!='https' or not url.hostname or url.username or url.password: continue
        else: src={k:v for k,v in src.items() if isinstance(v,str) and v}
        index.setdefault(key(a),a)
        if typ!='behavior': index.setdefault(key(b),b)
        # Pack negative duplicates are harmless, but skip duplicate exact evidence.
        if not any((e.subject,e.predicate,e.value,e.negative,e.sources)==(a,typ,b,negative,tuple(src.items())) for e in evidence):
            add(a,typ,b,src.items(),negative)
    if len(evidence)>LIMIT: raise ValueError('logical snapshot too large')
    from sirius_paths import DATA_ROOT
    denied=auditor.read_anti_graph(DATA_ROOT/'anti_graph.json')
    denied=denied | {(lang,key(index.get(a,a)),p,key(index.get(b,b))) for lang,a,p,b in denied if lang==language}
    return index,tuple(evidence),disputed,denied


def _resolve(index,t,language):
    if language=='EN': t=re.sub(r'^(?:the|a|an) ','',t)
    return index.get(t)


def _pair(index, phrase, language, *, resolver=None):
    phrase=phrase.replace(' belong to ',' ').replace(' belongs to ',' ').replace(' patria medzi ',' ').replace(' patri medzi ',' ').replace(' medzi ',' ')
    if resolver and language=='EN':phrase=phrase.replace(' in ',' ')
    words=phrase.split()
    resolve=resolver or (lambda term:_resolve(index,term,language))
    hits={(a,b) for i in range(1,len(words)) if (a:=resolve(' '.join(words[:i]))) and (b:=resolve(' '.join(words[i:]))) and a!=b}
    return next(iter(hits)) if len(hits)==1 else None


def _proof(language,a,b,kind,evidence,disputed,denied,witness=None,ids=()):
    if a in disputed or b in disputed or witness in disputed: return None
    indexed={e.id:e for e in evidence}
    if any(indexed[i].subject in disputed or indexed[i].value in disputed for i in ids): return None
    request=Request(language,a,('check','quantifier'),condition=b,condition_auxiliary=witness)
    claim=Claim('quantified_membership',a,kind,b,tuple(dict.fromkeys(ids)))
    verdict=auditor.inspect_quantified(request,evidence,Draft(request,(claim,)),denied)
    if verdict.status!='audited': return None
    trace=general._result(request,evidence,verdict.claims,'audited',0,())[1]
    if witness: trace['witness']=witness
    return trace


def _quantified(language,mode,a,b,evidence,disputed,denied,wrapped=False):
    en=language=='EN'
    # Strict membership, no generic inverse or dietary inheritance.
    def path(x,y,*,diet=False,reflexive=False):
        if x==y: return () if reflexive else None
        # Only traceable positive paths are candidates. Independent audit
        # below checks the actual premise IDs and the entire scoped snapshot.
        usable=tuple(e for e in evidence if not e.negative and dict(e.sources).get('source_url')
                     and dict(e.sources).get('origin') and dict(e.sources).get('title')
                     and assertion(language,e.subject,e.predicate,e.value) not in denied)
        p=taxonomy_path(x,y,usable)
        if p: return p
        if diet:
            for e in evidence:
                if (e.subject,e.predicate,e.value)==(x,'diet_class',y) and not e.negative:
                    return (e.id,)
        return None
    positives=[]; negatives=[]; exist=[]; impossible=[]
    p=path(a,b)
    if p: positives.append(_proof(language,a,b,'all_members',evidence,disputed,denied,ids=p))
    excl=[e for e in evidence if e.predicate=='disjoint_with' and not e.negative]
    candidates=sorted({e.subject for e in evidence if taxonomy_relation(e.predicate) and not e.negative}-{a,b})
    for e in excl:
        for left,right in ((e.subject,e.value),(e.value,e.subject)):
            x,y=path(a,left,reflexive=True),path(b,right,reflexive=True)
            if x is not None and y is not None:
                t=_proof(language,a,b,'no_members',evidence,disputed,denied,ids=x+y+(e.id,))
                if t: impossible.append(t)
    for w in candidates:
        wa=path(w,a)
        if not wa: continue
        wb=path(w,b,diet=True)
        if wb:
            t=_proof(language,a,b,'some_members',evidence,disputed,denied,w,wa+wb)
            if t: exist.append((w,t))
            continue
        # A contradictory raw path must not be used as evidence of absence.
        if taxonomy_path(w,b,evidence) or any(e.subject==w and e.value==b and e.predicate=='diet_class' and not e.negative for e in evidence):
            continue
        # A specific negative membership is a counterexample only with a
        # positive membership witness. A distinct named individual also
        # requires documented membership of the other individual in A.
        for e in evidence:
            if e.negative and taxonomy_relation(e.predicate) and (e.subject,e.value)==(w,b):
                t=_proof(language,a,b,'not_all_members',evidence,disputed,denied,w,wa+(e.id,))
                if t: negatives.append((w,t))
            if not e.negative and e.predicate=='distinct_individual_from' and {e.subject,e.value}=={w,b}:
                ba=path(b,a)
                if ba:
                    t=_proof(language,a,b,'not_all_members',evidence,disputed,denied,w,wa+ba+(e.id,))
                    if t: negatives.append((w,t))
        for e in excl:
            for left,right in ((e.subject,e.value),(e.value,e.subject)):
                wl,br=path(w,left,diet=True,reflexive=True),path(b,right,reflexive=True)
                if wl is not None and br is not None:
                    t=_proof(language,a,b,'not_all_members',evidence,disputed,denied,w,wa+wl+br+(e.id,))
                    if t: negatives.append((w,t))
    positives=[p for p in positives if p]
    if (positives and (negatives or impossible)) or (exist and impossible):
        return _response(language,'The local evidence conflicts; I cannot release a verdict.' if en else 'Lokálne podklady si odporujú; záver nemôžem vydať.')
    trace=None; witness=None; yes=None
    if mode in {'all','not_all'}:
        if positives: trace=positives[0];yes=mode=='all'
        elif negatives: witness,trace=negatives[0];yes=mode=='not_all'
    elif mode=='some':
        if exist: witness,trace=exist[0];yes=True
        elif impossible: trace=impossible[0];yes=False
    else: # no
        if impossible: trace=impossible[0];yes=True
        elif exist: witness,trace=exist[0];yes=False
    if trace is None:
        return _response(language, 'I cannot establish this quantified statement from my local evidence. Missing links are not negative evidence.' if en else 'Toto kvantifikované tvrdenie z lokálnych podkladov neviem potvrdiť ani vyvrátiť. Chýbajúca väzba nie je záporný dôkaz.')
    pref=('Yes. ' if yes else 'No. ') if en else ('Áno. ' if yes else 'Nie. ')
    predicate=trace['claims'][0]['predicate']
    message=pref+general.quantified_sentence(language,predicate,a,b)+"."
    if witness:
        label=("Documented counterexample: " if en else "Doložený protipríklad: ") if predicate=="not_all_members" else ("Documented example: " if en else "Doložený príklad: ")
        message+=" "+label+witness+"."
    return _response(language,message,status='OK',trace=trace,verdict='supported' if yes else 'contradicted',entity=a)


def _clue_reply(graph,language,match,index,evidence,disputed,denied,selection=None):
    count,category,phrase=match.groups(); en=language=='EN'
    phrase=key(phrase)
    behavior={key(k):v for k,v in _BEHAVIOR[language].items()}.get(phrase)
    root=_resolve(index,key(category),language)
    if not behavior or not root:
        return _response(language,'Please specify the subject or its documented property.' if en else 'Spresni, prosím, pojem alebo jeho doloženú vlastnosť.',status='NEEDS_CLARIFICATION',intent='LOGICAL_DESCRIPTION')
    choices=[]
    for e in evidence:
        if e.predicate!='behavior' or e.value!=behavior or e.negative or e.subject in disputed or not dict(e.sources).get('source_url'): continue
        member=pack._audit(e.subject,root,language,evidence,denied,disputed)
        if member['verdict']!='audited': continue
        req=Request(language,e.subject,('check','behavior'))
        claim=Claim('stored_relation',e.subject,'behavior',behavior,(e.id,))
        v=auditor.inspect(req,evidence,Draft(req,(claim,)),denied,relation_keys=('behavior',))
        if v.status=='audited':
            trace=general._result(req,evidence,v.claims,'audited',0,())[1]
            if e.subject not in [r[0] for r in choices]: choices.append((e.subject,member,trace))
    if not choices:
        return _response(language,'I have no supported candidate for that description.' if en else 'Pre tento opis nemám doloženého kandidáta.',status='NEEDS_CLARIFICATION',intent='LOGICAL_DESCRIPTION')
    if selection is not None:
        wanted=_resolve(index,key(selection),language)
        choices=[item for item in choices if item[0]==wanted]
        if not choices: return _response(language,'The chosen subject no longer has matching evidence.' if en else 'Vybraný pojem už nemá zodpovedajúce podklady.',status='NEEDS_CLARIFICATION',intent='LOGICAL_DESCRIPTION')
    parts=[{'label':name,'audit_trace':trace} for name,member,behavior_trace in choices for trace in (member,behavior_trace)]
    if len(choices)>1:
        return {**_response(language,('Possible candidates (please specify): ' if en else 'Možní kandidáti (prosím, spresni): ')+', '.join(c[0] for c in choices)+'.',parts=parts,status='NEEDS_CLARIFICATION',intent='LOGICAL_DESCRIPTION'), 'logical_candidates':[c[0] for c in choices]}
    subject=choices[0][0]
    message=('One documented candidate: ' if en else 'Jeden doložený kandidát: ')+subject+'.'
    count_ok=not count
    if count:
        from .question_answering import answer_question
        valid=[]; conflict=False
        for name in dict.fromkeys([subject]+[k for k,v in index.items() if v==subject]):
            row=answer_question(graph,{'topic':name,'kind':'what','aspect':_COUNTS[count]},language,raw_text=name,strict_topic=True)
            trace=row.get('audit_trace') or {}
            if 'contradictory_evidence' in trace.get('gaps',[]): conflict=True
            if (row.get('status')=='OK' and not row.get('knowledge_gap') and trace.get('verdict')=='audited'
                    and index.get(key(row.get('entity') or ''))==subject
                    and len(trace.get('claims',[]))==1 and all(e.get('provenance',{}).get('source_url') for e in trace.get('evidence',[]))):
                valid.append(row)
        if valid and not conflict and len({r['audit_trace']['claims'][0]['value'] for r in valid})==1:
            row=valid[0]; trace=row['audit_trace']; count_ok=True
            message+=(' ' if selection is not None else ' If you mean this subject: ' if en else ' Ak myslíš tento pojem: ')+row['message'].removeprefix('SIRIUS: ')
            parts.append({'label':subject,'audit_trace':trace})
        else: message+=' '+('I do not have a supported count for it.' if en else 'Požadovaný počet nemám doložený.')
    if selection is not None:
        return _response(language,message,status='OK' if count_ok else 'PARTIAL',parts=parts,intent='LOGICAL_DESCRIPTION',entity=subject,verdict='supported' if count_ok else 'unknown')
    message+=' '+('Please confirm the subject.' if en else 'Potvrď, prosím, či myslíš tento pojem.')
    return {**_response(language,message,status='NEEDS_CLARIFICATION',parts=parts,intent='LOGICAL_DESCRIPTION'), 'logical_candidates':[subject]}


def _inverse_reply(language,match,index,evidence,disputed,denied):
    term=next(x for x in match.groups() if x)
    target=_resolve(index,term,language)
    if not target: return None
    known={n[language][0] for n in pack._load()[0].values()}
    nodes={e.subject for e in evidence if taxonomy_relation(e.predicate) and not e.negative}
    if target in known and not any(n not in known and taxonomy_path(n,target,evidence) for n in nodes):
        return None  # preserve established pack overview and ordering
    parts=[]
    for node in sorted(nodes,key=lambda n:(n not in known,key(n))):
        if node==target: continue
        trace=pack._audit(node,target,language,evidence,denied,disputed)
        if trace['verdict']=='audited': parts.append({'label':node,'audit_trace':trace})
    # Do not silently drop a newly learned species due to a display cap.
    parts=sorted(parts,key=lambda p:(p['label'] in known,key(p['label'])))[:12]
    if not parts: return _response(language,'No supported examples.' if language=='EN' else 'Nemám doložené príklady.',intent='CLASSIFICATION_OVERVIEW')
    return _response(language,('Supported examples (not exhaustive): ' if language=='EN' else 'Doložené príklady (neúplný zoznam): ')+', '.join(p['label'] for p in parts)+'.',status='OK',parts=parts,intent='CLASSIFICATION_OVERVIEW',entity=target,verdict='supported')


def _family_reply(language,match,index,evidence,disputed,denied):
    left,right=(_resolve(index,x,language) for x in match.groups() if x)
    if not left or not right or left==right: return _response(language,'Please name two identifiable subjects.' if language=='EN' else 'Pomenuj, prosím, dva jednoznačné pojmy.',status='NEEDS_CLARIFICATION',intent='CLASSIFICATION_COMPARISON')
    data=pack._load(); families=[data[0][n][language][0] for n in data[3].get('families',[])]
    rows=[]
    for node in (left,right):
        traces={}
        for family in families:
            trace=pack._audit(node,family,language,evidence,denied,disputed)
            if trace['verdict']=='audited' and len(trace['evidence'])==1: traces[family]=trace
        asserted={e.value for e in evidence if e.subject==node and e.value in families and taxonomy_relation(e.predicate) and not e.negative}
        if asserted != set(traces): traces={}
        rows.append(traces)
    if all(len(t)==1 for t in rows):
        a,b=[next(iter(t)) for t in rows]
        # Different family is not inferred merely from unequal names. We have
        # a separately documented, unique family on each taxonomic path.
        if a==b:
            message=(f'Yes. {left.capitalize()} and {right} belong to the same family: {a}.' if language=='EN' else f'Áno. {left.capitalize()} a {right} patria do rovnakej čeľade: {a}.')
        else:
            message=(f'No. Documented families: {left} → {a}; {right} → {b}.' if language=='EN' else f'Nie. Doložené čeľade: {left} → {a}; {right} → {b}.')
        return _response(language,message,status='OK',parts=[{'label':n,'audit_trace':next(iter(t.values()))} for n,t in zip((left,right),rows)],verdict='supported' if a==b else 'contradicted',intent='CLASSIFICATION_COMPARISON',entity=left)
    return _response(language,'I cannot verify a unique family for both subjects.' if language=='EN' else 'Neviem doložiť jednoznačnú čeľaď oboch pojmov.',intent='CLASSIFICATION_COMPARISON')


def reply(graph,language,text,*,wrapped=False,selection=None):
    if len(text)>220: return None
    norm=key(text.strip().rstrip('?! .'))
    existential=existential_negative_operands(text,language,wrapped=wrapped)
    match=_QUANT[language].fullmatch(norm)
    # Do/does may express action quantifiers, not class membership.
    if match and language=='EN' and norm.startswith(('do ','does ')) and not re.search(r'\bbelongs? to\b',norm):
        match=None
    statement=_STATEMENT[language].fullmatch(norm) if wrapped or text.rstrip().endswith('?') else None
    if language=='SK' and (wrapped or text.rstrip().endswith('?')):
        statement=re.fullmatch(r'(ziadne|ziadni) (.+?) nie su (.+)',norm) or statement
    clue=_CLUE[language].fullmatch(norm) if not wrapped else None
    # Only a recognized typed clue belongs here; existing inverse-use and
    # generic grounded questions retain their established routes.
    if clue and key(clue[3]) not in {key(k) for k in _BEHAVIOR[language]}: clue=None
    inv=_INVERSE[language].fullmatch(norm) if not wrapped else None
    family=pack._SAME_FAMILY[language].fullmatch(norm) if not wrapped else None
    if not (existential or match or statement or clue or inv or family): return None
    try:
        if existential or match or statement:
            if existential: operator,phrase="not all",""
            elif statement: operator,left,right=statement.groups(); phrase=left+' '+right
            else: operator,phrase=match.groups()
            from .quantifier_inventory import snapshot
            with getattr(graph,'write_lock',nullcontext()):
                pair,evidence,disputed,denied=snapshot(graph,language,phrase,operands=existential)
            if not pair:
                return _response(language,'Please specify the two categories in the quantified statement.' if language=='EN' else 'Spresni, prosím, obe skupiny v kvantifikovanom tvrdení.',status='NEEDS_CLARIFICATION')
            mode='not_all' if operator in {'not all','nie vsetky','nie vsetci'} else 'all' if operator in {'all','every','each','vsetky','vsetci','vsetko','kazdy','kazda','kazde'} else 'no' if operator in {'no','ziadne','ziadni'} else 'some'
            return _quantified(language,mode,*pair,evidence,disputed,denied,wrapped)
        with getattr(graph,'write_lock',nullcontext()):
            index,evidence,disputed,denied=_snapshot(graph,language)
        if clue: return _clue_reply(graph,language,clue,index,evidence,disputed,denied,selection)
        if family: return _family_reply(language,family,index,evidence,disputed,denied)
        if inv: return _inverse_reply(language,inv,index,evidence,disputed,denied)
        return None
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return _response(language,'The local logical evidence could not be checked safely.' if language=='EN' else 'Lokálne logické podklady sa nedajú bezpečne skontrolovať.')


def clarification(graph, language, pending, text):
    """One immediate local selection; no confirmation can authorize network."""
    original,candidates=pending
    norm=key(text.strip().rstrip('?! .'))
    if norm in ({'no'} if language=='EN' else {'nie'}):
        return _response(language,'Cancelled.' if language=='EN' else 'Zrušené.',status='CANCELLED',intent='LOGICAL_DESCRIPTION')
    if norm in ({'yes'} if language=='EN' else {'ano'}):
        if len(candidates)!=1:
            return _response(language,'Please name one candidate.' if language=='EN' else 'Pomenuj, prosím, jedného kandidáta.',status='NEEDS_CLARIFICATION',intent='LOGICAL_DESCRIPTION')
        chosen=candidates[0]
    else:
        name=re.sub(r'^(?:i mean |myslim )','',norm)
        try: index,_,_,_=_snapshot(graph,language)
        except (OSError,ValueError,TypeError,KeyError,AttributeError): return None
        chosen=_resolve(index,name,language)
        if chosen not in candidates: return None
    return reply(graph,language,original,selection=chosen)
