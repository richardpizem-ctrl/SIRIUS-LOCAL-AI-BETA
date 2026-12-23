"""Point 08: quantified proof, inverse lookup, description and premise ablation."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from inspektor_general import InspectorGeneral, auditor, logical_queries as logic, classification_pack as pack
from inspektor_general.explanation_contract import Request, Claim, Draft, assertion


class TypedLogicTests(unittest.TestCase):
    def setUp(self):
        root=TemporaryDirectory();self.addCleanup(root.cleanup)
        context=patch('sirius_paths.DATA_ROOT',Path(root.name));context.start();self.addCleanup(context.stop)
        net=patch('socket.socket.connect',side_effect=AssertionError('offline'));net.start();self.addCleanup(net.stop)
        self.graphs={l:SimpleNamespace(entities={},relations=[]) for l in ('SK','EN')}
        self.legacy=[]
        def legacy(payload):
            self.legacy.append(payload['input']); return {'status':'NOT_FOUND','message':'legacy'}
        self.app=InspectorGeneral(SimpleNamespace(kg_sk=self.graphs['SK'],kg_en=self.graphs['EN'],_process_legacy=legacy))

    def ask(self,l,q,session='logic'):
        return self.app.process({'input':q,'language':l,'session_id':session})

    def check(self,r,predicate):
        self.assertEqual('OK',r['status'],r)
        self.assertFalse(r['knowledge_gap'],r)
        t=r['audit_trace']; self.assertEqual('audited',t['verdict'],r)
        self.assertEqual(predicate,t['claims'][0]['predicate'],r)
        self.assertEqual(set(t['claims'][0]['evidence_ids']),{e['evidence_id'] for e in t['evidence']})
        self.assertTrue(all(e['provenance']['source_url'].startswith('https://') for e in t['evidence']))
        return t

    def test_original_quantifiers_and_related_forms(self):
        for l,queries in [('SK',[("Sú všetky živočíchy stavovce?",'not_all_members'),('Sú všetky cicavce mäsožravce?','not_all_members'),('Sú všetky cicavce stavovce?','all_members'),('Patria všetky pavúky medzi živočíchy?','all_members'),('Sú niektoré cicavce mäsožravce?','some_members'),('Žiadne bezstavovce nie sú stavovce?','no_members'),('Žiadne cicavce nie sú mäsožravce?','some_members')]),('EN',[('Are all animals vertebrates?','not_all_members'),('Are all mammals carnivores?','not_all_members'),('Are all mammals vertebrates?','all_members'),('Do all spiders belong to animals?','all_members'),('Are some mammals carnivores?','some_members'),('Are no invertebrates vertebrates?','no_members'),('Are no mammals carnivores?','some_members')])]:
            for q,p in queries:
                with self.subTest(l=l,q=q):self.check(self.ask(l,q),p)
        self.assertFalse(self.legacy)

    def test_every_pack_link_and_its_reverse(self):
        data=pack._load(); nodes,_,links,_,_=data
        for l in ('SK','EN'):
            form='Sú všetky {} {}?' if l=='SK' else 'Are all {} {}?'
            for a,b,_ in links:
                a,b=nodes[a][l][0],nodes[b][l][0]
                with self.subTest(l=l,a=a,b=b):
                    self.check(self.ask(l,form.format(a,b)),'all_members')
                    rev=self.ask(l,form.format(b,a))
                    self.assertNotEqual('supported',rev.get('claim_verdict'),rev)
                    if not rev.get('knowledge_gap'): self.assertEqual('not_all_members',rev['audit_trace']['claims'][0]['predicate'],rev)
        self.assertFalse(self.legacy)

    def test_family_and_precise_sources(self):
        for l,same,different,examples in [('SK','Patria lev a leopard do rovnakej čeľade?','Patria mačka a pes do rovnakej čeľade?','Ktoré zvieratá patria medzi mačkovité?'),('EN','Do a lion and a leopard belong to the same family?','Do cat and dog belong to the same family?','Which animals belong to Felidae?')]:
            r=self.ask(l,same);self.assertEqual('supported',r.get('claim_verdict'),r);self.assertIn('183804',r['source_details']);self.assertIn('183803',r['source_details'])
            r=self.ask(l,different);self.assertEqual('contradicted',r.get('claim_verdict'),r)
            self.assertIn('leopard',self.ask(l,examples)['message'])
            q='Patrí pes medzi cicavce?' if l=='SK' else 'Are dogs mammals?'
            self.assertIn('180594',self.ask(l,q)['source_details'])

    def test_unknown_and_missing_never_false(self):
        for l,questions in [('SK',('Sú všetky cicavce všežravce?','Sú všetky živočíchy neznámy pojem?')),('EN',('Are all mammals omnivores?','Are all animals unknown groups?'))]:
            for q in questions:
                r=self.ask(l,q);self.assertTrue(r['knowledge_gap'],r);self.assertEqual('unknown',r['claim_verdict'],r)
        self.assertFalse(self.legacy)

    def test_description_count_and_confirmation(self):
        for l,q,yes in [('SK','Koľko nôh má živočích, ktorý spriada siete?','ÁNO'),('EN','How many legs does the animal that spins webs have?','YES')]:
            r=self.ask(l,q);self.assertEqual('NEEDS_CLARIFICATION',r['status'],r);self.assertIn('8',r['message']);self.assertIn('spider-webs',r['source_details']);self.assertIn('spider-anatomy',r['source_details'])
            r=self.ask(l,yes);self.assertEqual('OK',r['status'],r);self.assertIn('8',r['message']);self.assertIn('spider-webs',r['source_details'])
        self.assertFalse(self.legacy)

    def test_new_graph_entities_not_fixed_pairs(self):
        for l,animal,family,mammals in [('SK','skúšobný tvor','mačkovité','cicavce'),('EN','synthetic animal','felids','mammals')]:
            graph=self.graphs[l]; graph.entities={animal:{},family:{}}
            src={'origin':'synthetic fixture','title':'Fixture only','source_url':'https://example.invalid/taxonomy'}
            graph.relations=[{'source':animal,'relation':'is_a','target':family,**src}]
            form='Sú všetky {} {}?' if l=='SK' else 'Are all {} {}?'
            self.check(self.ask(l,form.format(animal,mammals)),'all_members')
            inv='Ktoré entity patria medzi mačkovité?' if l=='SK' else 'Which entities belong to felids?'
            self.assertIn(animal,self.ask(l,inv)['message'])
            graph.relations[0]['negated']=True
            self.assertTrue(self.ask(l,form.format(animal,mammals))['knowledge_gap'])
            graph.relations[0].pop('negated'); graph.relations[0].pop('source_url')
            self.assertTrue(self.ask(l,form.format(animal,mammals))['knowledge_gap'])

    def test_remove_every_premise_and_deny_or_tamper(self):
        for language,a,b in [('SK','cicavce','mäsožravce'),('EN','mammals','carnivores'),('SK','živočíchy','stavovce'),('EN','animals','vertebrates')]:
            _,ev,disputed,denied=logic._snapshot(self.graphs[language],language)
            r=logic._quantified(language,'all',a,b,ev,disputed,denied);t=self.check(r,'not_all_members');c=t['claims'][0]
            req=Request(language,a,('check','quantifier'),condition=b,condition_auxiliary=t['witness'])
            claim=Claim(c['rule_id'],a,c['predicate'],b,tuple(c['evidence_ids']));draft=Draft(req,(claim,))
            self.assertEqual('audited',auditor.inspect_quantified(req,ev,draft,denied).status)
            for eid in claim.evidence_ids:
                with self.subTest(language=language,eid=eid):
                    reduced=tuple(e for e in ev if e.id!=eid)
                    self.assertNotEqual('audited',auditor.inspect_quantified(req,reduced,draft,denied).status)
                    e=next(x for x in ev if x.id==eid)
                    denied_one=denied|{assertion(language,e.subject,e.predicate,e.value)}
                    self.assertNotEqual('audited',auditor.inspect_quantified(req,ev,draft,denied_one).status)
            bad=Claim(c['rule_id'],a,'all_members',b,claim.evidence_ids)
            self.assertNotEqual('audited',auditor.inspect_quantified(req,ev,Draft(req,(bad,)),denied).status)

    def test_koala_counterexample_missing_any_premise_stops_conclusion(self):
        for l,a,b in [('SK','cicavce','mäsožravce'),('EN','mammals','carnivores')]:
            _,ev,disputed,denied=logic._snapshot(self.graphs[l],l)
            t=self.check(logic._quantified(l,'all',a,b,ev,disputed,denied),'not_all_members')
            for eid in t['claims'][0]['evidence_ids']:
                r=logic._quantified(l,'all',a,b,tuple(e for e in ev if e.id!=eid),disputed,denied)
                self.assertTrue(r['knowledge_gap'],r)

if __name__=='__main__':unittest.main()
