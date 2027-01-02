"""Release unified answers only after independently validating fresh evidence."""
from contextlib import nullcontext
import re
from .knowledge_index import build
from .unified_proof import query,analyze
from .unified_audit import verify,registries
from .explanation_contract import Claim,Request
from .general import _result


def reply(graph,language,body,*,wrapped=False):
    from .direct_fact import is_polar
    if not wrapped and not is_polar(body,language) and not re.match(r'(?:ne)?nachádza sa |(?:ne)?nachadza sa ',body,re.I):
        return None
    q=None
    try:
        with getattr(graph,'write_lock',nullcontext()):
            index=build(graph,language)
            q=query(index,body,wrapped=wrapped)
            if q is None:return None
            a,p,b,negated,plain_type=q
            proposals=analyze(index,a,p,b)
            if not proposals and plain_type:
                proposals=analyze(index,a,'phase_of',b)
            if not proposals:return None
            snapshot=build(graph,language)
            denials,quarantine=registries(graph)
            # Recheck the requested operands against the fresh inventory too;
            # a changed or now ambiguous alias cannot release an older proof.
            if query(snapshot,body,wrapped=wrapped)!=q:
                audited=[(c,"ambiguous_or_unavailable") for c in proposals]
            else:
                audited=[(c,verify(snapshot,c,denials,quarantine)) for c in proposals]
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        # A corrupt registry or evidence snapshot must never release a verdict.
        if q is None:return None
        a,p,b,_,_=q
        request=Request(language,a,('check','unified'),condition=b)
        trace=_result(request,(),(),'rejected',0,('anti_graph_unavailable',))[1]
        message='I cannot read the evidence or denials registry safely.' if language=='EN' else 'Podklady alebo register zamietnutí sa nedajú bezpečne načítať.'
        return {'entity':a,'status':'PARTIAL','message':message,'response':message,'knowledge_gap':True,'claim_verdict':'unknown','audit_trace':trace,'evidence':trace['evidence'],'inspektor':{'intent':'UNIFIED_PROOF','language':language}}
    en=language=='EN';accepted=[c for c,v in audited if v=='audited']
    vetoes={v for _,v in audited if v!='audited'}
    if vetoes or len({c.negative for c in accepted})>1:
        reason='contradictory_evidence' if 'contradictory_evidence' in vetoes or len({c.negative for c in accepted})>1 else sorted(vetoes)[0]
        request=Request(language,a,('check','unified'),condition=b)
        conflict_rows=tuple(r.evidence(f'E{i}') for i,r in enumerate(tuple(dict.fromkeys(r for c,_ in audited for r in c.premises))[:64],1))
        trace=_result(request,conflict_rows,(),'rejected',0,(reason,))[1]
        conflict=reason=='contradictory_evidence'
        message=('Recorded evidence conflicts; I cannot release a verdict.' if en else 'Uložené podklady si odporujú; záver nemôžem vydať.') if conflict else ('I cannot release an audited answer.' if en else 'Nemôžem vydať auditovanú odpoveď.')
        return {'entity':a,'status':'PARTIAL','message':message,'response':message,'knowledge_gap':True,'claim_verdict':'conflict' if conflict else 'unknown','audit_trace':trace,'evidence':trace['evidence'],'inspektor':{'intent':'UNIFIED_PROOF','language':language}}
    if not accepted:return None
    c=min(accepted,key=lambda v:len(v.premises))
    request=Request(language,a,('check','unified'),condition=b)
    rows=tuple(r.evidence(f'E{i}') for i,r in enumerate(c.premises,1))
    claim=Claim(c.rule,a,c.predicate,b,tuple(r.id for r in rows))
    trace=_result(request,rows,(claim,),'audited',0,())[1]
    yes=c.negative==negated
    prefix=('Yes. ' if yes else 'No. ') if en else ('Áno. ' if yes else 'Nie. ')
    words={'is_a':('patrí do skupiny','belongs to the class'),
           'contains':('obsahuje','contains'),'present_in':('nachádza sa v','is present in')}
    if c.rule=='documented_phase':
        message=prefix+c.premises[0].value
    elif c.negative:
        message=prefix+(f'{a} and {b} have incompatible documented classification.' if en else f'{a} a {b} majú nezlučiteľné doložené zaradenie.') if c.rule!='explicit_negative' else prefix+rows[0].text()
    else:
        label=words.get(c.predicate,(c.predicate,c.predicate))[int(en)]
        message=prefix+f'{a} {label} {b}.'
    return {'entity':a,'status':'OK','message':message,'response':message,'knowledge_gap':False,
            'claim_verdict':'supported' if yes else 'contradicted','audit_trace':trace,'evidence':trace['evidence'],
            'inspektor':{'intent':'UNIFIED_PROOF','language':language}}
