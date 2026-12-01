import copy,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
GAMA=ROOT
sys.path.insert(0,str(ROOT))
import sirius_knowledge_exchange as exchange

from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_export_import_5 import KGExportImport5
from runtime5.logging_5 import Logger5
Logger5._safe_print=classmethod(lambda cls,level,message:None)

def tiny(language='sk', graph_id='sirius_beta'):
    return exchange.from_beta({'version':'5.x', 'entities':{
        'testovací pojem': {'number':3, 'nested':{'list':[False,None,1.25,'žltý']}, 'zdroj':'Testovací zdroj'},
        'výsledok':{}, 'ďalší výsledok':{}}, 'relations':[
        {'source':'testovací pojem','relation':'ma','target':'výsledok','source_url':'https://example.invalid/a','confidence':0.5},
        {'source':'testovací pojem','relation':'má','target':'ďalší výsledok','custom':{'a':[1,2]}}]},language,graph_id)

def semantic(data):
    return {'version':data['version'],'entities':data['entities'],
        'relations':sorted(data['relations'],key=lambda x:exchange.canonical(x))}

def snapshot(kg):
    return exchange.canonical({'entities':kg.entities,'relations':kg.relations})

class ContractTests(unittest.TestCase):

    def test_endpoint_text_preserves_case_units_and_punctuation(self):
        data = {'version': '5.x', 'entities': {'prúd': {}, '30 ma.': {}}, 'relations': [{'source': 'PRÚD', 'relation': 'má', 'target': '30 mA.'}]}
        p = exchange.from_beta(data, 'sk')
        self.assertEqual(exchange.to_beta(p), data)
        self.assertEqual(exchange.query(p, 'prúd', 'má')['results'][0]['answer'], '30 mA.')

    def test_exact_inverse_including_metadata_and_types(self):
        p = tiny()
        data = exchange.to_beta(p)
        self.assertEqual(exchange.from_beta(data, 'sk'), p)
        self.assertEqual(data['entities']['testovací pojem']['nested']['list'], [False, None, 1.25, 'žltý'])

    def test_order_independent_and_stable_after_addition(self):
        data = exchange.to_beta(tiny())
        p = exchange.from_beta(data, 'sk')
        data['entities'] = dict(reversed(list(data['entities'].items())))
        data['relations'].reverse()
        self.assertEqual(p, exchange.from_beta(data, 'sk'))
        data['entities']['nový pojem'] = {}
        extended = exchange.from_beta(data, 'sk')
        self.assertTrue(set(p['entities']) <= set(extended['entities']))

    def test_language_and_graph_identity_isolate_ids(self):
        (a, b, c) = (tiny(), tiny('en'), tiny(graph_id='other_graph'))
        self.assertFalse(set(a['entities']) & set(b['entities']))
        self.assertFalse(set(a['entities']) & set(c['entities']))

    def test_hash_collision_is_rejected(self):
        with patch.object(exchange, 'stable_id', return_value='123'):
            with self.assertRaises(exchange.ExchangeError):
                tiny()

    def test_exact_relation_labels_no_diacritic_loss(self):
        p = tiny()
        self.assertEqual(exchange.query(p, 'testovací pojem', 'ma')['results'][0]['answer'], 'výsledok')
        self.assertEqual(exchange.query(p, 'testovací pojem', 'má')['results'][0]['answer'], 'ďalší výsledok')

    def test_sources_missing_not_invented(self):
        p = tiny()
        data = exchange.to_beta(p)
        data['entities']['testovací pojem'].pop('zdroj')
        p = exchange.from_beta(data, 'sk')
        answer = exchange.query(p, 'testovací pojem', 'má')['results'][0]
        self.assertTrue(answer['source_missing'])
        self.assertIn('nie je uvedený', answer['source'])

    def test_tampering_and_structural_damage_rejected(self):
        cases = []
        for (field, value) in [('schema_version', 2), ('schema_version', True), ('language', 'xx'), ('graph_id', '../escape'), ('edges', {}), ('entities', []), ('extra', 1)]:
            p = tiny()
            p[field] = value
            p['checksum'] = exchange.checksum(p)
            cases.append(p)
        p = tiny()
        p['edges'][0]['target'] = '999'
        p['checksum'] = exchange.checksum(p)
        cases.append(p)
        p = tiny()
        p['edges'].append(copy.deepcopy(p['edges'][0]))
        p['checksum'] = exchange.checksum(p)
        cases.append(p)
        p = tiny()
        p['edges'][0]['metadata']['source'] = 'forged'
        p['checksum'] = exchange.checksum(p)
        cases.append(p)
        p = tiny()
        key = next(iter(p['entities']))
        p['entities'][key]['name'] = 'changed'
        p['checksum'] = exchange.checksum(p)
        cases.append(p)
        p = tiny()
        p['checksum'] = '0' * 64
        cases.append(p)
        for (i, p) in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(exchange.ExchangeError):
                exchange.validate(p)

    def test_invalid_json_and_resource_limits(self):
        for raw in ['{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}', b'\xff', '{"x":']:
            with self.subTest(raw=repr(raw)), self.assertRaises(exchange.ExchangeError):
                exchange.strict_json(raw)
        with patch.object(exchange, 'MAX_BYTES', 20):
            with self.assertRaises(exchange.ExchangeError):
                exchange.strict_json('"' + 'x' * 50 + '"')
        with patch.object(exchange, 'MAX_ENTITIES', 1):
            with self.assertRaises(exchange.ExchangeError):
                exchange.validate(tiny())
        deep = {}
        at = deep
        for _ in range(30):
            at['n'] = {}
            at = at['n']
        with self.assertRaises(exchange.ExchangeError):
            exchange.validate_json(deep)

    def test_query_unknown_and_ambiguous_never_guesses(self):
        data = {'version': '5.x', 'entities': {'sud': {}, 'súd': {}, 'odpoveď': {}}, 'relations': []}
        p = exchange.from_beta(data, 'sk')
        self.assertEqual(exchange.query(p, 'sud', 'je')['status'], 'not_found')
        data['entities'] = {'mýš': {}, 'myš': {}, 'odpoveď': {}}
        p = exchange.from_beta(data, 'sk')
        self.assertEqual(exchange.query(p, 'mys', 'je')['status'], 'ambiguous')

class BetaTests(unittest.TestCase):
    def test_json_type_conflict_not_silently_equal(self):
        kg=KnowledgeGraph();kg.add_entity('testovací pojem',{'number':True});beta=KGExportImport5(kg)
        data=exchange.to_beta(tiny());data['entities']['testovací pojem']['number']=1;p=exchange.from_beta(data,'sk');before=snapshot(kg)
        self.assertEqual(beta.import_exchange(p,language='sk',approved=True,expected_checksum=p['checksum'])['status'],'error')
        self.assertEqual(snapshot(kg),before)

    def test_attributes_named_name_and_attributes_are_not_unwrapped(self):
        data=exchange.to_beta(tiny());data['entities']['výsledok']={'name':'metadata','attributes':{'value':1}}
        p=exchange.from_beta(data,'sk');kg=KnowledgeGraph();beta=KGExportImport5(kg)
        self.assertEqual(beta.import_exchange(p,language='sk',approved=True,expected_checksum=p['checksum'])['status'],'imported')
        self.assertEqual(beta.export_exchange('sk'),p)
    def test_actual_beta_import_and_export(self):
        p=tiny();kg=KnowledgeGraph();adapter=KGExportImport5(kg)
        self.assertEqual(adapter.preview_exchange(p,language='sk')['status'],'preview')
        self.assertFalse(kg.entities)
        self.assertEqual(adapter.import_exchange(p,language='sk',approved=True,expected_checksum=p['checksum'])['status'],'imported')
        self.assertEqual(adapter.export_exchange('sk'),p)
        self.assertEqual(adapter.import_exchange(p,language='sk',approved=True,expected_checksum=p['checksum'])['added_relations'],0)
        for row in kg.relations:
            self.assertTrue(any(row is indexed for indexed in kg.relation_index[row['source']]))

    def test_beta_no_consent_wrong_identity_and_conflicts_are_atomic(self):
        p=tiny();kg=KnowledgeGraph();kg.add_entity('testovací pojem',{'number':9});adapter=KGExportImport5(kg);before=snapshot(kg)
        for options in [dict(language='sk'),dict(language='en',approved=True,expected_checksum=p['checksum']),
                        dict(language='sk',graph_id='wrong',approved=True,expected_checksum=p['checksum']),
                        dict(language='sk',approved=True,expected_checksum=p['checksum'])]:
            with self.subTest(options=options):
                self.assertEqual(adapter.import_exchange(p,**options)['status'],'error')
                self.assertEqual(snapshot(kg),before)

    def test_relation_metadata_conflict_is_atomic(self):
        kg=KnowledgeGraph();adapter=KGExportImport5(kg);p=tiny()
        adapter.import_exchange(p,language='sk',approved=True,expected_checksum=p['checksum']);before=snapshot(kg)
        data=exchange.to_beta(p);data['relations'][0]['new']=1
        data['relations'][0]['confidence']=0.99
        # Select the actual edge with confidence rather than depending on sort order.
        for r in data['relations']:
            if 'source_url' in r:r['source_url']='https://example.invalid/conflict'
        changed=exchange.from_beta(data,'sk')
        self.assertEqual(adapter.import_exchange(changed,language='sk',approved=True,expected_checksum=changed['checksum'])['status'],'error')
        self.assertEqual(snapshot(kg),before)

    def test_beta_guard_still_applies_and_commit_rolls_back(self):
        data={'version':'5.x','entities':{'they':{},'answer':{},'valid':{}},'relations':[{'source':'they','relation':'is','target':'answer'}]}
        p=exchange.from_beta(data,'en');kg=KnowledgeGraph();before=snapshot(kg);adapter=KGExportImport5(kg)
        self.assertEqual(adapter.import_exchange(p,language='en',approved=True,expected_checksum=p['checksum'])['status'],'error')
        self.assertEqual(snapshot(kg),before)

    def test_additive_import_does_not_delete_other_facts(self):
        kg=KnowledgeGraph();kg.add_entity('ponechať',{'x':1});adapter=KGExportImport5(kg);p=tiny()
        self.assertEqual(adapter.import_exchange(p,language='sk',approved=True,expected_checksum=p['checksum'])['status'],'imported')
        self.assertEqual(kg.get_facts('ponechať'),{'x':1})

if __name__=="__main__":unittest.main()
