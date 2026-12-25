"""Held-out reference identity discovery; fictional examples only."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import json
from inspektor_general.professor_reference import discover,reference_catalog
from professor.technic_explanation import relationship_proposals,relationship_batch,relationship_queue_summary
from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_export_import_5 import KGExportImport5
from runtime5.chemistry_reference import _elements
from professor_relationship_cases import document


class ProfessorReferenceTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        for p in (patch('sirius_paths.DATA_ROOT',self.root),patch('socket.socket.connect',side_effect=AssertionError('network forbidden'))):
            p.start();self.addCleanup(p.stop)
        out=redirect_stdout(StringIO());out.__enter__();self.addCleanup(out.__exit__,None,None,None)

    def make(self,lang,target,verb=None):
        name='skúšobná vzorka' if lang=='SK' else 'fixture sample'
        verb=verb or ('obsahuje' if lang=='SK' else 'contains')
        graph=KnowledgeGraph();graph.add_entity(name,document(name,f'{name.capitalize()} {verb} {target}.',lang),silent=True)
        proposals=relationship_proposals(name,graph.get_attributes(name),lang)
        self.assertEqual(len(proposals),1,proposals)
        return graph,proposals[0]

    def test_all_chemical_targets_without_manual_pair_teaching(self):
        for lang in ('SK','EN'):
            catalog=reference_catalog(lang)
            for row in _elements().values():
                target=row['nazov' if lang=='SK' else 'name_en'].lower()
                with self.subTest(lang=lang,target=target):
                    g,p=self.make(lang,target)
                    before=deepcopy((g.entities,g.relations))
                    result=discover(g,lang,p,catalog=catalog)
                    self.assertIsNotNone(result,(target,p))
                    label,anchor,edge=result
                    self.assertEqual(label,target);self.assertEqual(edge['target'],target)
                    self.assertTrue(anchor.traceable);self.assertEqual(anchor.layer,'chemistry')
                    self.assertEqual(before,(g.entities,g.relations))

    def test_pending_until_confirmed_and_then_existing_batch_links(self):
        for lang,target in (('SK','kyslík'),('EN','oxygen')):
            g,p=self.make(lang,target);owner=SimpleNamespace();path=self.root/f'{lang}.json'
            self.assertEqual(KGExportImport5(g).export_to_file(str(path))['status'],'ok')
            before=path.read_bytes()
            with patch("inspektor_general.unified_audit.approve_reference",return_value=False):
                relationship_batch(owner,g,lang,path,lambda:False)
            self.assertEqual(before,path.read_bytes());self.assertNotIn(target,g.entities)
            data=json.loads((self.root/'professor_relationship_proposals.json').read_text(encoding='utf-8'))
            row=next(i for i in data['items'] if i['language']==lang)
            self.assertEqual(row['target'],target);self.assertEqual(row['reason'],'reference_target_ready')
            self.assertIn(target,relationship_queue_summary(lang))
            g.add_entity(target,silent=True)
            relationship_batch(owner,g,lang,path,lambda:False)
            self.assertIsNotNone(g.find_relation(p['source'],p['relation'],target))
            self.assertNotEqual(before,path.read_bytes())

    def test_no_candidate_from_tampering_denial_unknown_or_ambiguous_identity(self):
        for lang,target in (('SK','kyslík'),('EN','oxygen')):
            g,p=self.make(lang,target);catalog=reference_catalog(lang)
            bad=deepcopy(p);bad['evidence']='Different sentence.'
            self.assertIsNone(discover(g,lang,bad,catalog=catalog))
            bad=deepcopy(p);bad['target']='unrelated';self.assertIsNone(discover(g,lang,bad,catalog=catalog))
            anti=self.root/'anti_graph.json'
            anti.write_text(json.dumps({'schema':'sirius.answer-denials.v1','denied':[{'language':lang,'subject':p['source'],'predicate':p['relation'],'value':target}]}),encoding='utf-8')
            self.assertIsNone(discover(g,lang,p,catalog=catalog));anti.unlink()
            g.add_entity(target+' (fixture)',silent=True)
            self.assertIsNone(discover(g,lang,p,catalog=catalog))
            g,p=self.make(lang,'unknownfixture');self.assertIsNone(discover(g,lang,p,catalog=catalog))
