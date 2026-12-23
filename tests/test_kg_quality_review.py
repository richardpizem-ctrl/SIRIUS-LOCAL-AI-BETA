import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from runtime5.kg_quality_review import inventory, preview, stage, restore, digest, quarantine_records
from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_export_import_5 import KGExportImport5
from professor.atomic_committer import AtomicCommitter
from inspektor_general.question_answering import _collect_evidence
from inspektor_general.explanation_contract import Request


def relation(origin):
    return {"source":"sample", "relation":"is", "target":"category", "provenance":{"origin":origin}}


class QualityReviewTests(unittest.TestCase):
    def setUp(self):
        self.bad, self.good = relation("old"), relation("independent")
        self.raw = {"entities":{"sample":{"definition":"A stored definition.",
                    "professor_explanation":{"text":"old cache","premises":[self.bad]}},
                    "category":{}}, "relations":[self.bad,self.good]}
        self.review = preview(self.raw,"EN",[{"index":0,"fingerprint":digest(self.bad),"reason":"reviewed old record"}])
        self.candidate,self.receipt = stage(self.raw,self.review,approved_checksum=digest(self.review))

    def test_exact_record_and_cache_restore(self):
        before=deepcopy(self.raw)
        self.assertEqual(self.candidate["relations"],[self.good])
        self.assertEqual(self.candidate["entities"]["sample"]["definition"],"A stored definition.")
        self.assertNotIn("professor_explanation",self.candidate["entities"]["sample"])
        self.assertEqual(len(quarantine_records(self.candidate)),2)
        self.assertEqual(self.candidate["quality_quarantine"][0]["record"],self.bad)
        self.assertEqual(restore(self.candidate,self.raw,self.receipt),before)
        self.assertEqual(self.raw,before)
        self.assertEqual(inventory(self.raw,"EN")["entities"],2)

    def test_stale_review_and_restore(self):
        updated=deepcopy(self.raw);updated["entities"]["new"]={}
        with self.assertRaises(ValueError):stage(updated,self.review,approved_checksum=digest(self.review))
        with self.assertRaises(ValueError):stage(self.raw,self.review,approved_checksum="invalid")
        changed=deepcopy(self.candidate);changed["entities"]["new"]={}
        with self.assertRaises(ValueError):restore(changed,self.raw,self.receipt)
        with self.assertRaises(ValueError):preview(self.raw,"EN",[{"index":0,"fingerprint":digest(self.good),"reason":"wrong"}])
        broken=deepcopy(self.candidate);broken["quality_quarantine"][0]["record"]["target"]="changed"
        with self.assertRaises(ValueError):quarantine_records(broken)

    def test_roundtrip_and_reimport(self):
        with TemporaryDirectory() as d:
            root=Path(d); current=root/"current.json"; old=root/"old.json"; exported=root/"export.json"
            current.write_text(json.dumps(self.candidate),encoding="utf-8")
            old.write_text(json.dumps({"entities":{"sample":self.raw["entities"]["sample"]},"relations":[self.bad]}),encoding="utf-8")
            graph=KnowledgeGraph();loader=KGExportImport5(graph)
            self.assertEqual(loader.import_from_file(str(current))["status"],"ok")
            self.assertEqual(graph.relations,[self.good])
            self.assertEqual(loader.import_from_file(str(old))["loaded_relations"],0)
            self.assertFalse(graph.add_relation("sample","is","category"))
            self.assertNotIn("professor_explanation", graph.entities["sample"]["attributes"])
            self.assertFalse(graph.set_fact("sample","professor_explanation",self.raw["entities"]["sample"]["professor_explanation"]))
            self.assertEqual(graph.relations,[self.good])
            self.assertEqual(loader.export_to_file(str(exported))["status"],"ok")
            self.assertEqual(json.loads(exported.read_text(encoding="utf-8"))["quality_quarantine"],self.candidate["quality_quarantine"])
            restored=KnowledgeGraph();KGExportImport5(restored).import_from_file(str(exported))
            self.assertEqual(restored.relations,[self.good])
            self.assertEqual(restored.quality_quarantine,graph.quality_quarantine)

    def test_exchange_blocks_exact_old_record(self):
        from runtime5.kg_exchange_5 import KGExchangeAdapter5
        import sirius_knowledge_exchange as exchange
        kg=KnowledgeGraph();kg.import_json(self.candidate)
        package=exchange.from_beta({"version":"5.x","entities":{"sample":{},"category":{}},"relations":[self.bad]},"en")
        r=KGExchangeAdapter5(kg).preview_exchange(package,language="en")
        self.assertEqual(r["status"],"error")
        self.assertEqual(r["reason"],"quarantined_relation_record")
        self.assertEqual(kg.relations,[self.good])

    def test_legacy_import_keeps_registry(self):
        from runtime5.workflow_step_kg_import_5 import WorkflowStepKGImport5
        with TemporaryDirectory() as d:
            old=Path(d)/"old.json";old.write_text(json.dumps(self.raw),encoding="utf-8")
            kg=KnowledgeGraph();kg.import_json(self.candidate)
            out=WorkflowStepKGImport5(SimpleNamespace(kg=kg)).execute({"entity":str(old)})
            self.assertEqual(out["status"],"ok")
            self.assertEqual(kg.relations,[self.good])
            self.assertNotIn("professor_explanation",kg.entities["sample"]["attributes"])
            self.assertEqual(kg.export_json()["quality_quarantine"],self.candidate["quality_quarantine"])

    def test_professor_does_not_readmit_unsourced(self):
        with TemporaryDirectory() as d:
            root=Path(d); graph=root/"kg.json"
            graph.write_text(json.dumps(self.candidate),encoding="utf-8")
            self.assertTrue(AtomicCommitter(lock_file=root/"lock",kg_path=graph).commit_triplets([self.bad]))
            self.assertEqual(json.loads(graph.read_text(encoding="utf-8"))["relations"],[self.good])

    def test_valid_definition_after_rejected_preferred(self):
        for lang,name in (("EN","sample"),("SK","vzorka")):
            entities={name:{"attributes":{"definition_brief":{"text":"rejected","status":"quarantined"},
                             "definition":{"text":"valid evidence","origin":"local"}}}}
            rows=_collect_evidence(Request(lang,name,("what","definition")),entities,[])
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0].value,"valid evidence")

    def test_formula_is_not_article_heading(self):
        from runtime5.envoy_normalizer_5 import article_lead, complete_article_excerpt
        for text in ("Electric current is charge per time: I = Q / t, where Q is charge and t is time.",
                     "Elektrický prúd je náboj za jednotku času: I = Q / t, kde Q je náboj a t je čas."):
            self.assertEqual(article_lead(text),text)
            self.assertEqual(complete_article_excerpt(article_lead(text),len(text)),text)
            self.assertEqual(article_lead(text+" == History == More text."),text)

    def test_inventory_preserves_meaning_and_signals(self):
        for lang in ("SK","EN"):
            data={"entities":{"sample":{"zhrnutie":"Sample may refer to: A, B.","stav":"obohatené_cez_envoy"},
                              "real":{"definition":"A clear stored definition."},"edge":{},"other":{}},
                  "relations":[{"source":"edge","relation":"is_a","target":"other"}]}
            before=deepcopy(data);r=inventory(data,lang)
            self.assertEqual(r["topics"]["sample"]["definition"],"ambiguous_summary")
            self.assertEqual(r["topics"]["real"]["category"],"definition_present")
            self.assertEqual(r["topics"]["edge"]["category"],"edge_only")
            self.assertEqual(data,before)

if __name__=="__main__":unittest.main()
