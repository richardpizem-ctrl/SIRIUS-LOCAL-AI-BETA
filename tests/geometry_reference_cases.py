"""Geometry is sourced, bilingual and read-only; shape is not identity."""
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import test_envoy_definitions as fixture
from inspektor_general import geometry_reference as geometry, auditor
from inspektor_general.explanation_contract import Claim, Draft, Request, assertion


class GeometryReferenceTests(TestCase):
    def setUp(self):
        self.fx=fixture.EnvoyDefinitions();self.fx.setUp();self.addCleanup(self.fx.doCleanups)

    def ask(self,q,lang):
        result=self.fx.ask(q,lang.lower())
        self.assertEqual("GEOMETRY_REFERENCE",result.get("inspektor",{}).get("intent"),result)
        self.assertFalse(self.fx.calls)
        self.assertNotIn("[YES/NO]",result.get("message",""))
        self.assertNotIn("[ÁNO/NIE]",result.get("message",""))
        return result

    def audited(self,result):
        trace=result["audit_trace"]
        self.assertEqual("audited",trace["verdict"],result)
        self.assertTrue(trace["claims"]); evidence={e["evidence_id"]:e for e in trace["evidence"]}
        for c in trace["claims"]:
            self.assertTrue(c["evidence_ids"])
            for i in c["evidence_ids"]:
                self.assertIn(i,evidence);self.assertTrue(evidence[i]["provenance"]["source_url"].startswith("https://"))
        return trace

    def test_exact_pack_definitions_and_aliases_offline_restart(self):
        data=geometry.load(); self.assertIsNotNone(data)
        nodes,_,facts,_=data
        before=[(len(g.entities),len(g.relations)) for g in (self.fx.app.kg_sk,self.fx.app.kg_en)]
        for lang in ("SK","EN"):
            for sid,p,val,_ in facts:
                if p!="definition" or sid in {"solid","plane"}:continue
                for name in nodes[sid][lang][:3]:
                    result=self.ask(("Čo je " if lang=="SK" else "What is ")+name+"?",lang)
                    trace=self.audited(result);self.assertEqual(val[lang],trace["claims"][0]["value"])
        self.assertEqual(before,[(len(g.entities),len(g.relations)) for g in (self.fx.app.kg_sk,self.fx.app.kg_en)])
        self.fx.app=self.fx.runtime()
        for lang,q in [("SK","Čo je ihlan?"),("EN","What is a pyramid?")]:self.audited(self.ask(q,lang))

    def test_group_examples_each_has_real_proof_and_bilingual_hierarchy(self):
        for lang,q,example in [("SK","Čo sú geometrické telesá?","kocka"),("EN","What are geometric solids?","cube"),("SK","Čo sú rovinné útvary?","trojuholník"),("EN","What are plane figures?","triangle")]:
            r=self.ask(q,lang);self.assertIn(example,r["message"]);parts=r["comparison_audit"]
            self.assertGreaterEqual(len(parts),5)
            for p in parts:self.audited({"audit_trace":p["audit_trace"]})
            # Different C/E identifiers after presentation, not shared across traces.
            from inspektor_general.presentation import numbered_parts
            ids=[c["claim_id"] for _,t in numbered_parts(parts) for c in t["claims"]]
            self.assertEqual(len(ids),len(set(ids)))
        for lang,q in [("SK","Je kocka geometrické teleso?"),("EN","Is a cube a geometric solid?"),("SK","Je štvorec rovinný útvar?"),("EN","Is a square a plane figure?")]:
            r=self.ask(q,lang);t=self.audited(r);self.assertEqual("supported",r["claim_verdict"]);self.assertGreaterEqual(len(t["evidence"]),2)

    def test_all_numeric_properties_and_formulas(self):
        sk={"dimension":"Koľko rozmerov má {}?","sides":"Koľko strán má {}?","vertices":"Koľko vrcholov má {}?","apices":"Koľko vrcholov má {}?","faces":"Koľko stien má {}?","edges":"Koľko hrán má {}?","bases":"Koľko podstáv má {}?","angle_sum":"Aký je súčet vnútorných uhlov {}?","volume_formula":"Aký je vzorec objemu {}?"}
        en={"dimension":"How many dimensions does {} have?","sides":"How many sides does {} have?","vertices":"How many vertices does {} have?","apices":"How many vertices does {} have?","faces":"How many faces does {} have?","edges":"How many edges does {} have?","bases":"How many bases does {} have?","angle_sum":"What is the interior angle sum of {}?","volume_formula":"What is the volume formula of {}?"}
        nodes,_,facts,_=geometry.load()
        for lang,templates in [("SK",sk),("EN",en)]:
            for sid,p,val,_ in facts:
                if p not in templates:continue
                with self.subTest(lang=lang,subject=sid,predicate=p):
                    q=templates[p].format(nodes[sid][lang][0]); t=self.audited(self.ask(q,lang))
                    self.assertIn((p,val[lang]),[(x["predicate"],x["value"]) for x in t["claims"]])

    def test_scope_and_nonidentity(self):
        for lang,pairs in [("SK",[("Aký tvar má strom?","crown_shape"),("Aký tvar má Mesiac?","approximate_shape"),("Aký tvar má Mesiac pri splne?","apparent_shape"),("Aký tvar má mladý strom?","often_approximate_crown_shape")]),("EN",[("What shape is a tree?","crown_shape"),("What shape is the Moon?","approximate_shape"),("What does the Moon at full moon look like?","apparent_shape"),("What shape is a young tree?","often_approximate_crown_shape")])]:
            for q,wanted in pairs:
                trace=self.audited(self.ask(q,lang));preds={x["predicate"] for x in trace["claims"]}
                self.assertIn(wanted,preds);self.assertNotIn("is_a",preds)
                if wanted=="apparent_shape":self.assertNotIn("approximate_shape",preds)
        for lang,q in [("SK","Má strom tvar kužeľa?"),("EN","Is a tree cone-shaped?"),("SK","Je mladý strom kužeľ?"),("EN","Is a young tree a cone?")]:
            r=self.ask(q,lang);self.assertEqual("unknown",r["claim_verdict"])
        for lang,q in [("SK","Je Mesiac kruh?"),("EN","Is the Moon a circle?"),("SK","Je trojuholník geometrické teleso?"),("EN","Is a triangle a geometric solid?")]:
            r=self.ask(q,lang);t=self.audited(r);self.assertEqual("contradicted",r["claim_verdict"]);self.assertEqual(2,len(t["evidence"]));self.assertEqual("geometry_dimension_distinction",t["claims"][0]["rule_id"])
        for lang,q in [("SK","Má Mesiac tvar gule?"),("EN","Does the Moon have the shape of a sphere?")]:
            r=self.ask(q,lang);self.assertEqual("supported",r["claim_verdict"]);self.assertIn("približne" if lang=="SK" else "approximately",r["message"].lower())

    def test_independent_dimension_audit_ablation_tamper_and_denial(self):
        for lang in ("SK","EN"):
            labels,ev=geometry.snapshot(geometry.load(),lang);a,b=labels["moon"],labels["circle"]
            ee=tuple(e for e in ev if e.predicate=="dimension" and e.subject in (a,b)); by={e.subject:e for e in ee}; a1,b1=by[a],by[b]
            req=Request(lang,a,("check","geometry_identity"),condition=b)
            claim=Claim("geometry_dimension_distinction",a,"different_spatial_dimension",b,(a1.id,b1.id));draft=Draft(req,(claim,))
            self.assertEqual("audited",auditor.inspect(req,ee,draft,set()).status)
            for invalid in [(a1,),(b1,),(replace(a1,value="2"),b1),(a1,replace(b1,sources=(("origin","wrong"),("source_url","https://example.invalid/")))),(replace(a1,negative=True),b1)]:
                self.assertNotEqual("audited",auditor.inspect(req,invalid,draft,set()).status)
            for e in ee:self.assertEqual("rejected",auditor.inspect(req,ee,draft,{assertion(e.language,e.subject,e.predicate,e.value)}).status)
            self.assertNotEqual("audited",auditor.inspect(req,ee,Draft(req,(replace(claim,value=a),)),set()).status)

    def test_local_conflict_and_unrelated_questions(self):
        g=self.fx.app.kg_en;g.add_entity("cube",{"dimension":"2"})
        r=self.ask("How many dimensions does a cube have?","EN");self.assertEqual("rejected",r["audit_trace"]["verdict"]);self.assertIn("contradictory_evidence",r["audit_trace"]["gaps"])
        for q,lang in [("What is a ball valve?","EN"),("What is monthly rent?","EN"),("Čo je mesačný plat?","SK"),("Čo je kvetináč?","SK"),("What does a laser do?","EN"),("Čo je voda?","SK")]:
            self.assertIsNone(geometry.reply(g,lang,q))
        for lang,q in [("SK","Je valec kocka?"),("EN","Is a cylinder a cube?")]:
            r=self.ask(q,lang);self.assertEqual("unknown",r["claim_verdict"])
