from pathlib import Path
import tempfile,unittest
from types import SimpleNamespace
from threading import RLock
from unittest.mock import patch
from inspektor_general import InspectorGeneral,logical_queries as logic,auditor
from inspektor_general.quantifier_inventory import snapshot
from inspektor_general.explanation_contract import Request,Claim,Draft,assertion
class QuantifierInventoryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        for obj,value in [('sirius_paths.DATA_ROOT',Path(temp.name)),('socket.socket.connect',AssertionError('network prohibited'))]:
            p=patch(obj,value) if obj.endswith('DATA_ROOT') else patch(obj,side_effect=value)
            p.start();self.addCleanup(p.stop)
        self.graphs={l:SimpleNamespace(entities={},relations=[],write_lock=RLock()) for l in ('SK','EN')}
        self.legacy=[]
        self.app=InspectorGeneral(SimpleNamespace(kg_sk=self.graphs['SK'],kg_en=self.graphs['EN'],_process_legacy=lambda msg:self.legacy.append(msg) or {'status':'NOT_FOUND','message':'legacy'}))
    def ask(self,l,q):return self.app.process({'input':q,'language':l,'session_id':'quantifier'})
    def check(self,r,p,expected):
        self.assertEqual('OK',r['status'],r);self.assertEqual(expected,r['claim_verdict'],r)
        t=r['audit_trace'];self.assertEqual('audited',t['verdict'],r)
        self.assertEqual(p,t['claims'][0]['predicate'])
        self.assertEqual(set(t['claims'][0]['evidence_ids']),{e['evidence_id'] for e in t['evidence']})
        self.assertTrue(all(e['provenance']['source_url'].startswith('https://') for e in t['evidence']))
        return t
    def test_formulations_and_types(self):
        cases={'SK':[
            ('Patria všetky štvorce medzi obdĺžniky?','all_members','supported'),
            ('Sú všetky štvorce obdĺžniky?','all_members','supported'),
            ('Všetky štvorce sú obdĺžniky?','all_members','supported'),
            ('Je každý štvorec obdĺžnik?','all_members','supported'),
            ('Patria všetky obdĺžniky medzi štvorce?','not_all_members','contradicted'),
            ('Všetky obdĺžniky sú štvorce?','not_all_members','contradicted'),
            ('Sú všetky hviezdy Slnkom?','not_all_members','contradicted'),
            ('Všetky hviezdy sú Slnkom?','not_all_members','contradicted'),
            ('Sú niektoré obdĺžniky štvorce?','some_members','supported'),
            ('Sú nie všetky obdĺžniky štvorce?','not_all_members','supported'),
            ('Patria všetky kocky medzi hranoly?','all_members','supported')],
            'EN':[
            ('Are all squares rectangles?','all_members','supported'),
            ('All squares are rectangles?','all_members','supported'),
            ('Are all squares in rectangles?','all_members','supported'),
            ('Do all squares belong to rectangles?','all_members','supported'),
            ('Is every square a rectangle?','all_members','supported'),
            ('Are all rectangles squares?','not_all_members','contradicted'),
            ('Are all stars the Sun?','not_all_members','contradicted'),
            ('Are some rectangles squares?','some_members','supported'),
            ('Are not all rectangles squares?','not_all_members','supported'),
            ('Do all cubes belong to prisms?','all_members','supported')]}
        for l,rows in cases.items():
            for q,p,expected in rows:
                with self.subTest(l=l,q=q):self.check(self.ask(l,q),p,expected)
        self.assertFalse(self.legacy)
    def test_existential_negative_natural_forms_and_polarity(self):
        cases={
            'SK': [('Existuje obdĺžnik, ktorý nie je štvorec?',True),
                   ('Existujú obdĺžniky, ktoré nie sú štvorce?',True),
                   ('Je nejaký obdĺžnik, ktorý nie je štvorec?',True),
                   ('Sú niektoré obdĺžniky nie štvorce?',True),
                   ('Niektoré obdĺžniky nie sú štvorce?',True),
                   ('Je to pravda, že existuje obdĺžnik, ktorý nie je štvorec?',True),
                   ('Existuje štvorec, ktorý nie je obdĺžnik?',False)],
            'EN': [('Is there a rectangle that is not a square?',True),
                   ('Are there rectangles that are not squares?',True),
                   ('Are some rectangles not squares?',True),
                   ("Some rectangles aren't squares?",True),
                   ('Is it true that some rectangles are not squares?',True),
                   ('Is there a square that is not a rectangle?',False)],
        }
        for l,rows in cases.items():
            for q,positive in rows:
                with self.subTest(l=l,q=q):
                    result=self.ask(l,q)
                    trace=self.check(result,'not_all_members' if positive else 'all_members',
                                     'supported' if positive else 'contradicted')
                    self.assertTrue(result['message'].startswith(('Áno.' if positive else 'Nie.') if l=='SK' else ('Yes.' if positive else 'No.')))
                    self.assertEqual('check',trace['aspect'][0])
                    self.assertEqual('quantifier',trace['aspect'][1])
                    if positive:self.assertTrue(trace.get('witness'))
                    else:self.assertFalse(trace.get('witness'))
        self.assertFalse(self.legacy)

    def test_existential_negative_synthetic_witness_and_ablation(self):
        from copy import deepcopy
        src={'origin':'fixture','title':'Fixture only','source_url':'https://example.invalid/evidence'}
        for l in ('SK','EN'):
            graph=self.graphs[l]
            for i in range(12):
                a,b,w=(f'rod {chr(97+i)}',f'trieda {chr(97+i)}',f'vzor {chr(97+i)}') if l=='SK' else (f'family {chr(97+i)}',f'class {chr(97+i)}',f'sample {chr(97+i)}')
                graph.entities={n:{} for n in (a,b,w)}
                def edge(x,y,neg=False):return {'source':x,'relation':'is_a','target':y,'negated':neg,**src}
                q=f'Existuje {a}, ktorý nie je {b}?' if l=='SK' else f'Is there a {a} that is not a {b}?'
                # A reverse path and an existing example without exclusion
                # are not proof that the example lies outside B.
                graph.relations=[edge(b,a),edge(w,a)]
                self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
                graph.relations.append(edge(w,b,True))
                before=deepcopy((graph.entities,graph.relations))
                tr=self.check(self.ask(l,q),'not_all_members','supported')
                self.assertEqual(w,tr['witness'])
                self.assertEqual(before,(graph.entities,graph.relations))
                graph.relations.append(edge(w,b)) # contradictory witness
                self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
                graph.relations.pop()
                graph.relations.append(edge(a,b)) # contradicts universal complement
                self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
                graph.relations.pop()
                graph.relations[-1].pop('source_url') # failed source gate
                self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
                graph.relations.pop()  # witness exclusion removed
                self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
                graph.relations=[edge(a,b)]  # directly documented universal
                self.check(self.ask(l,q),'all_members','contradicted')
        self.assertFalse(self.legacy)

    def test_existential_negative_unknown_operands_and_source_followup(self):
        for l,q,source,missing in (
                ('SK','Existuje obdĺžnik, ktorý nie je štvorec?','Odkiaľ to máš?',
                 'Existuje obdĺžnik, ktorý nie je vymyslený pojem?'),
                ('EN','Is there a rectangle that is not a square?','Where did you get that?',
                 'Is there a rectangle that is not an unknown thing?')):
            result=self.ask(l,q)
            self.check(result,'not_all_members','supported')
            followup=self.ask(l,source)
            self.assertEqual('source_only',followup['answer_state'])
            self.assertEqual(result['audit_trace'],followup['audit_trace'])
            self.assertEqual(result['source_details'],followup['source_details'])
            no=self.ask(l,missing)
            self.assertEqual('unknown',no['claim_verdict'])
            self.assertTrue(no['knowledge_gap'])
            self.assertFalse(no.get('audit_trace'))
        for l,q,statement in (
                ('SK','Existuje obdĺžnik, ktorý nie je?','Niektoré obdĺžniky nie sú štvorce.'),
                ('EN','Is there a rectangle that is not?','Some rectangles are not squares.')):
            undecided=self.ask(l,q)
            self.assertEqual('NEEDS_CLARIFICATION',undecided['status'])
            self.assertEqual('unknown',undecided['claim_verdict'])
            self.assertIsNone(logic.existential_negative_operands(statement,l))
        self.assertFalse(self.legacy)

    def test_existential_negative_not_single_element_classification(self):
        # A known specialized category at the sentence end must not cause
        # the ordinary element lookup to consume an existential clause.
        src={'origin':'fixture','title':'Fixture only','source_url':'https://example.invalid/evidence'}
        for l,target,q in (
                ('SK','chemický prvok','Existuje alfabeta, ktorý nie je chemický prvok?'),
                ('EN','chemical element','Are some alphabeta not chemical elements?')):
            a='alfabeta' if l=='SK' else 'alphabeta';w='gamma'
            graph=self.graphs[l];graph.entities={n:{} for n in (a,w,target)}
            graph.relations=[{'source':w,'target':a,'relation':'is_a',**src},
                             {'source':w,'target':target,'relation':'is_a','negated':True,**src}]
            result=self.ask(l,q)
            self.check(result,'not_all_members','supported')
            self.assertEqual('LOGIC_QUERY',result['inspektor']['intent'])
        self.assertFalse(self.legacy)

    def test_real_witness_ablation_and_audit(self):
        for l,phrase in [('SK','obdĺžniky štvorce'),('EN','rectangles squares'),('SK','hviezdy Slnkom'),('EN','stars the Sun')]:
            pair,ev,disputed,denied=snapshot(self.graphs[l],l,phrase)
            self.assertIsNotNone(pair)
            tr=self.check(logic._quantified(l,'all',*pair,ev,disputed,denied),'not_all_members','contradicted')
            c=tr['claims'][0];r=Request(l,pair[0],('check','quantifier'),condition=pair[1],condition_auxiliary=tr['witness'])
            claim=Claim(c['rule_id'],pair[0],c['predicate'],pair[1],tuple(c['evidence_ids']))
            draft=Draft(r,(claim,))
            self.assertEqual('audited',auditor.inspect_quantified(r,ev,draft,denied).status)
            for eid in claim.evidence_ids:
                reduced=tuple(e for e in ev if e.id!=eid)
                self.assertNotEqual('audited',auditor.inspect_quantified(r,reduced,draft,denied).status)
                self.assertTrue(logic._quantified(l,'all',*pair,reduced,disputed,denied)['knowledge_gap'])
                e=next(e for e in ev if e.id==eid)
                blocked=denied|{assertion(l,e.subject,e.predicate,e.value)}
                self.assertNotEqual('audited',auditor.inspect_quantified(r,ev,draft,blocked).status)
            bad=Claim(c['rule_id'],pair[0],'all_members',pair[1],tuple(c['evidence_ids']))
            self.assertNotEqual('audited',auditor.inspect_quantified(r,ev,Draft(r,(bad,)),denied).status)
    def test_synthetic_new_groups_missing_and_conflicting(self):
        # New arbitrary classes and explicit negative witnesses: neither
        # names nor answer pairs occur in the implementation.
        src={'origin':'synthetic fixture','title':'Fixture only','source_url':'https://example.invalid/evidence'}
        for l in ('SK','EN'):
            for i in range(12):
                a,b,c=('modul'+chr(97+i),'prvok'+chr(97+i),'kus'+chr(97+i)) if l=='SK' else ('group'+chr(97+i),'subgroup'+chr(97+i),'sample'+chr(97+i))
                graph=self.graphs[l];graph.entities={n:{} for n in (a,b,c)}
                def edge(x,y,neg=False):return {'source':x,'relation':'is_a','target':y,'negated':neg,**src}
                q=lambda x,y:('Sú všetky {} {}?' if l=='SK' else 'Are all {} {}?').format(x,y)
                graph.relations=[edge(b,a),edge(c,a)]
                self.check(self.ask(l,q(b,a)),'all_members','supported')
                self.assertEqual('unknown',self.ask(l,q(a,b))['claim_verdict'])
                graph.relations.append(edge(c,b,True))
                self.check(self.ask(l,q(a,b)),'not_all_members','contradicted')
                graph.relations.append(edge(a,b))
                self.assertEqual('unknown',self.ask(l,q(a,b))['claim_verdict'])
                graph.relations.pop();graph.relations.pop()
                self.assertEqual('unknown',self.ask(l,q(a,b))['claim_verdict'])
                graph.relations.append(edge(c,b,True));graph.relations[-1].pop('source_url')
                self.assertEqual('unknown',self.ask(l,q(a,b))['claim_verdict'])
        self.assertFalse(self.legacy)
    def test_missing_and_no_unwarranted_reverse(self):
        for l,q in [('SK','Patria všetky štvorce medzi?'),('EN','Are all squares?'),('SK','Sú všetky hranoly kocky?'),('EN','Are all prisms cubes?'),('SK','Sú všetky hviezdy neznámy pojem?'),('EN','Are all stars unknown things?')]:
            r=self.ask(l,q);self.assertEqual('unknown',r['claim_verdict'],r);self.assertTrue(r['knowledge_gap'],r)
        self.assertFalse(self.legacy)
    def test_ambiguity_and_unverified_sources(self):
        for l in ('SK','EN'):
            graph=self.graphs[l];graph.entities={x:{} for x in ('alfa','beta','gamma')}
            src={'origin':'fixture','title':'Fixture','source_url':'https://example.invalid/f'}
            graph.relations=[{'source':'beta','relation':'is_a','target':'alfa',**src},
                             {'source':'gamma','relation':'is_a','target':'alfa',**src},
                             {'source':'gamma','relation':'is_a','target':'beta','negated':True,
                              'verification_status':'user_asserted',**src}]
            q='Sú všetky alfa beta?' if l=='SK' else 'Are all alfa beta?'
            self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
            graph.relations[-1].pop('verification_status')
            self.check(self.ask(l,q),'not_all_members','contradicted')
        graph=self.graphs['SK'];graph.entities={'dóm':{},'dom':{},'budova':{}}
        graph.relations=[{'source':n,'relation':'is_a','target':'budova',**src} for n in ('dóm','dom')]
        self.assertEqual('unknown',self.ask('SK','Sú všetky domy budovy?')['claim_verdict'])
    def test_contradictory_witness_never_proves_some(self):
        for l in ('SK','EN'):
            graph=self.graphs[l];graph.entities={x:{} for x in ('alfa','beta','gamma','delta')}
            src={'origin':'fixture','title':'Fixture','source_url':'https://example.invalid/f'}
            graph.relations=[{'source':'gamma','relation':'is_a','target':x,**src} for x in ('alfa','beta','delta')]
            q='Sú niektoré alfa beta?' if l=='SK' else 'Are some alfa beta?'
            self.check(self.ask(l,q),'some_members','supported')
            graph.relations.append({'source':'beta','relation':'disjoint_with','target':'delta',**src})
            self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
            graph.relations.pop()
            graph.relations.append({'source':'gamma','relation':'is_a','target':'delta','negated':True,**src})
            self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
    def test_sun_direct_membership(self):
        for l,q in [('SK','Je Slnko hviezda?'),('EN','Is the Sun a star?')]:
            r=self.ask(l,q);self.assertEqual('supported',r.get('claim_verdict'),r)
            self.assertEqual('audited',r['audit_trace']['verdict'],r)
            self.assertIn('science.nasa.gov/sun/facts',r['source_details'])
    def test_distinct_individual_is_not_class_disjointness(self):
        for l in ('SK','EN'):
            graph=self.graphs[l];graph.entities={x:{} for x in ('alfa','beta','gamma')}
            src={'origin':'fixture','title':'Fixture','source_url':'https://example.invalid/f'}
            graph.relations=[{'source':'beta','relation':'is_a','target':'alfa',**src},
                             {'source':'gamma','relation':'is_a','target':'alfa',**src},
                             {'source':'gamma','relation':'distinct_individual_from','target':'beta',**src}]
            q='Sú všetky alfa beta?' if l=='SK' else 'Are all alfa beta?'
            self.check(self.ask(l,q),'not_all_members','contradicted')
            graph.relations[-1]['relation']='different_from'  # not a singleton proof
            self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
            graph.relations[-1]['relation']='distinct_individual_from'
            graph.relations.append({'source':'alfa','relation':'is_a','target':'beta',**src})
            self.assertEqual('unknown',self.ask(l,q)['claim_verdict'])
if __name__=='__main__':unittest.main()
