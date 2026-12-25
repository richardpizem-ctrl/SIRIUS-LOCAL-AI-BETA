"""Independent audit attacks and actual runtime integration, no live data."""
from dataclasses import replace
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from inspektor_general.knowledge_index import build
from inspektor_general.unified_proof import analyze
from inspektor_general.unified_audit import verify,approve_reference
from inspektor_general.unified_questions import reply
from inspektor_general.general import describe_response
from inspektor_general.explanation_contract import assertion
from professor.technic_explanation import relationship_batch,relationship_proposals
from inspektor_general.professor_reference import discover
from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_export_import_5 import KGExportImport5
from runtime5.kg_quality_review import digest
from professor_relationship_cases import document
from unified_proof_cases import graph,edge
import test_envoy_definitions as fixture


class UnifiedAuditTests(TestCase):
    def setUp(self):
        td=TemporaryDirectory();self.addCleanup(td.cleanup);self.root=Path(td.name)
        for p in (patch('sirius_paths.DATA_ROOT',self.root),patch('socket.socket.connect',side_effect=AssertionError('network forbidden'))):
            p.start();self.addCleanup(p.stop)

    def test_independent_proof_attack_matrix(self):
        for lang in ('SK','EN'):
            for k in range(60):
                a,b,c,d=[f'fixture {k} {x}' for x in ('alpha','beta','gamma','delta')]
                rows=[edge(a,'is_a',b),edge(b,'is_a',c),edge(c,'disjoint_with',d)]
                g=graph((a,b,c,d),rows);idx=build(g,lang)
                p=next(x for x in analyze(idx,a,'is_a',c) if not x.negative)
                self.assertEqual(verify(idx,p,frozenset()),'audited')
                for bad in (replace(p,target=d),replace(p,premises=p.premises[::-1]),replace(p,premises=p.premises[:1]),
                            replace(p,premises=p.premises+(p.premises[0],)),replace(p,negative=True),
                            replace(p,premises=(replace(p.premises[0],sources=()),p.premises[1]))):
                    self.assertNotEqual(verify(idx,bad,frozenset()),'audited')
                for denied in (assertion(lang,a,'is_a',c),assertion(lang,b,'is_a',c)):
                    self.assertNotEqual(verify(idx,p,frozenset({denied})),'audited')
                for r in range(2):
                    self.assertNotEqual(verify(build(graph((a,b,c,d),rows[:r]+rows[r+1:]),lang),p,frozenset()),'audited')
                conflict=build(graph((a,b,c,d),rows+[edge(a,'is_a',c,negative=True)]),lang)
                self.assertEqual(verify(conflict,p,frozenset()),'contradictory_evidence')
                q={'kind':'relation','record':rows[0],'reason':'fixture','fingerprint':digest(rows[0])}
                self.assertEqual(verify(idx,p,frozenset(),[q]),'quarantined_assertion')
                neg=next(x for x in analyze(idx,a,'is_a',d) if x.negative)
                self.assertEqual(verify(idx,neg,frozenset()),'audited')
                self.assertNotEqual(verify(idx,replace(neg,premises=neg.premises[:-1]),frozenset()),'audited')

    def test_real_runtime_new_entities_and_reference_answers(self):
        fx=fixture.EnvoyDefinitions();fx.setUp();self.addCleanup(fx.doCleanups)
        for lang in ('SK','EN'):
            g=fx.app.kg_sk if lang=='SK' else fx.app.kg_en
            for k in range(24):
                a,b,c=[f'fixture {k} {x}' for x in ('alpha','beta','gamma')]
                for x in (a,b,c):g.add_entity(x,silent=True)
                for x,y in ((a,b),(b,c)):
                    row=edge(x,'is_a',y);g.add_relation(x,'is_a',y,silent=True,record=row);g.find_relation(x,'is_a',y).update(row)
                q=f'Patrí {a} medzi {c}?' if lang=='SK' else f'Is {a} a type of {c}?'
                result=fx.ask(q,lang.lower(),session=f'heldout-{k}')
                self.assertEqual(result.get('claim_verdict'),'supported',result)
                self.assertEqual(result['audit_trace']['verdict'],'audited')
                self.assertEqual(len(result['audit_trace']['evidence']),2)
                self.assertIn('E2',describe_response(result,lang))
            qs=[('Je pavúk hmyz?','contradicted'),('Je ľad voda?','supported')] if lang=='SK' else [('Is a spider an insect?','contradicted'),('Is ice water?','supported')]
            for q,v in qs:
                r=fx.ask(q,lang.lower(),session='field-test')
                self.assertEqual(r.get('claim_verdict'),v,r)
                self.assertEqual(r['audit_trace']['verdict'],'audited')
                self.assertTrue(describe_response(r,lang))
        self.assertFalse(fx.calls)

    def test_independent_reply_conflicting_or_corrupt_registry_stops(self):
        for lang in ('SK','EN'):
            a,b,c='fixture alpha','fixture beta','fixture gamma'
            rows=[edge(a,'is_a',b),edge(b,'is_a',c)]
            q=f'Patrí {a} medzi {c}?' if lang=='SK' else f'Is {a} a type of {c}?'
            g=graph((a,b,c),rows+[edge(a,'is_a',c,negative=True)])
            r=reply(g,lang,q);self.assertEqual(r['claim_verdict'],'conflict')
            g=graph((a,b,c),rows);f=self.root/'anti_graph.json';f.write_text('{');r=reply(g,lang,q)
            self.assertEqual(r['claim_verdict'],'unknown');self.assertEqual(r['audit_trace']['verdict'],'rejected')
            f.unlink()

    def test_reference_promotion_and_atomic_rollback(self):
        for lang,targets in (('SK',('kyslík','dusík','uhlík','vodík','hélium','neón')),('EN',('oxygen','nitrogen','carbon','hydrogen','helium','neon'))):
            for target in targets:
                g=KnowledgeGraph();s='skúšobná vzorka' if lang=='SK' else 'fixture sample';v='obsahuje' if lang=='SK' else 'contains'
                g.add_entity(s,document(s,f'{s.capitalize()} {v} {target}.',lang),silent=True)
                path=self.root/f'{lang}.json';self.assertEqual(KGExportImport5(g).export_to_file(str(path))['status'],'ok')
                before=path.read_bytes();owner=SimpleNamespace()
                with patch.object(KGExportImport5,'export_to_file',return_value={'status':'error'}):
                    with self.assertRaises(RuntimeError):relationship_batch(owner,g,lang,path,lambda:False)
                self.assertNotIn(target,g.entities);self.assertEqual(before,path.read_bytes())
                relationship_batch(owner,g,lang,path,lambda:False)
                self.assertIn(target,g.entities);self.assertIsNotNone(g.find_relation(s,v,target))
                self.assertTrue(g.get_attributes(target)['reference_identity']['provenance']['source_url'])
                clone=KnowledgeGraph();self.assertEqual(KGExportImport5(clone).import_from_file(str(path))['status'],'ok')
                self.assertIsNotNone(clone.find_relation(s,v,target))
                self.assertEqual(clone.get_attributes(target)['reference_identity'],g.get_attributes(target)['reference_identity'])
