import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from inspektor_general import InspectorGeneral
from inspektor_general.structured_data import parse, snapshot, expected_claim, audit
from inspektor_general.explanation_contract import Request, assertion
from runtime5.chemistry_reference import _elements

class StructuredDataTests(unittest.TestCase):
    def setUp(self):
        root=TemporaryDirectory();self.addCleanup(root.cleanup)
        context=patch('sirius_paths.DATA_ROOT',Path(root.name));context.start();self.addCleanup(context.stop)
        net=patch('socket.socket.connect',side_effect=AssertionError('offline'));net.start();self.addCleanup(net.stop)
        self.graphs={l:SimpleNamespace(entities={},relations=[]) for l in ('SK','EN')}
        self.app=InspectorGeneral(SimpleNamespace(kg_sk=self.graphs['SK'],kg_en=self.graphs['EN'],_process_legacy=lambda x: {'status':'NOT_FOUND','message':'legacy'}))
    def ask(self,l,q):
        return self.app.process({'input':q,'language':l,'session_id':'structured'})
    def check(self,l,q,p,v):
        r=self.ask(l,q)
        self.assertEqual('OK',r['status'],r)
        self.assertEqual('audited',r['audit_trace']['verdict'])
        self.assertEqual(p,r['audit_trace']['claims'][0]['predicate'])
        self.assertEqual(v,r['audit_trace']['claims'][0]['value'])
        self.assertIn('C1',r['source_details'])
        return r
    def test_all_elements_names_symbols_inverse(self):
        for row in _elements().values():
            z=row['protonove_cislo']
            for l in ('SK','EN'):
                for name in (row['nazov' if l=='SK' else 'name_en'],row['znacka']):
                    with self.subTest(l=l,name=name):
                        q=f'Koľko elektrónov má neutrálny atóm {name}?' if l=='SK' else f'How many electrons does a neutral {name} atom have?'
                        self.check(l,q,'neutral_atom_electron_count',z)
                q=f'Čo je prvok s protónovým číslom {z}?' if l=='SK' else f'What element has atomic number {z}?'
                self.check(l,q,'atomic_number',z)
    def test_original_questions(self):
        for l,q in [('SK','Z čoho sa skladá voda?'),('EN','What does water consist of?'),('SK','Z čoho sa skladá H₂O?'),('EN','What is H2O made of?')]:
            self.check(l,q,'atom_counts_in_molecule','2 H + 1 O')
        self.check('SK','Koľko elektrónov má neutrálny atóm uhlíka?','neutral_atom_electron_count','6')
        for l,q,v in [('SK','Je vzduch totožný s kyslíkom?','kyslík'),('EN','Is air identical to oxygen?','oxygen')]:
            r=self.check(l,q,'different_chemical_identity',v)
            self.assertEqual('contradicted',r['claim_verdict'])
        for l,mass,volume in [('SK','Obsahuje suchý vzduch 78 percent dusíka podľa hmotnosti?','Obsahuje suchý vzduch 78 percent dusíka podľa objemu?'),('EN','Does dry air contain 78 percent nitrogen by mass?','Does dry air contain 78 percent nitrogen by volume?')]:
            r=self.ask(l,mass);self.assertEqual('unknown',r['claim_verdict'],r);self.assertTrue(r['knowledge_gap'])
            self.assertEqual('nitrogen_volume_percent',r['audit_trace']['claims'][0]['predicate'])
            self.check(l,volume,'nitrogen_volume_percent','78.08')
    def test_ablation_and_tamper(self):
        for l,q in [('SK','Z čoho sa skladá voda?'),('EN','How many electrons does a neutral carbon atom have?'),('EN','What element has atomic number 8?'),('EN','Is air identical to oxygen?'),('EN','Does dry air contain 78 percent nitrogen by volume?')]:
            kind,s,c=parse(q,l); req=Request(l,s,('what',kind),condition=c)
            es=snapshot(req,kind); claim=expected_claim(req,kind)
            self.assertTrue(audit(req,kind,es,claim,set()))
            for e in es:
                if e.id not in claim.evidence_ids:continue
                self.assertFalse(audit(req,kind,tuple(x for x in es if x!=e),claim,set()))
                self.assertFalse(audit(req,kind,tuple(replace(x,value='wrong') if x==e else x for x in es),claim,set()))
                self.assertFalse(audit(req,kind,es,claim,{assertion(e.language,e.subject,e.predicate,e.value)}))
            self.assertFalse(audit(req,kind,es,replace(claim,value='wrong'),set()))
    def test_conflicting_graph_or_scope(self):
        self.graphs['EN'].relations=[{'source':'carbon','relation':'has atomic number','target':'7'}]
        self.assertTrue(self.ask('EN','How many electrons does a neutral carbon atom have?')['knowledge_gap'])
        self.graphs['EN'].relations=[]
        for q in ['How many electrons does a sodium ion have?','How many electrons does a neutral CO atom have?','What element has atomic number 119?']:
            r=self.ask('EN',q);self.assertTrue(r['knowledge_gap'],r)
if __name__=='__main__':unittest.main()
