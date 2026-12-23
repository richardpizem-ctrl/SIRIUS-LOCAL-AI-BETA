"""Point 07: independently audited, general two-topic comparisons."""
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from inspektor_general import InspectorGeneral
from inspektor_general.explanation_contract import assertion
from runtime5.chemistry_reference import _elements


class GeneralComparisonTests(unittest.TestCase):
    def setUp(self):
        data=TemporaryDirectory(); self.addCleanup(data.cleanup)
        context=patch("sirius_paths.DATA_ROOT",Path(data.name)); context.start();self.addCleanup(context.stop)
        network=patch("socket.socket.connect",side_effect=AssertionError("offline"));network.start();self.addCleanup(network.stop)
        self.legacy=[]
        self.sk=SimpleNamespace(entities={},relations=[])
        self.en=SimpleNamespace(entities={},relations=[])
        def legacy(payload):
            self.legacy.append(payload["input"])
            return {"status":"NOT_FOUND","message":"legacy"}
        self.app=InspectorGeneral(SimpleNamespace(kg_sk=self.sk,kg_en=self.en,_process_legacy=legacy))

    def ask(self,text,lang="SK",session="s"):
        return self.app.process({"input":text,"language":lang,"session_id":session})

    def check(self,r,terms=()):
        self.assertEqual("LOCAL_COMPARISON",r["inspektor"]["intent"],r)
        self.assertEqual("OK",r["status"],r)
        self.assertFalse(r["knowledge_gap"],r)
        self.assertTrue(r["comparison_audit"],r)
        for part in r["comparison_audit"]:
            trace=part["audit_trace"];self.assertEqual("audited",trace["verdict"],r)
            self.assertFalse(trace["retries"],r)
            ids={e["evidence_id"] for e in trace["evidence"]}
            self.assertEqual(ids,{e for c in trace["claims"] for e in c["evidence_ids"]},r)
        for term in terms:self.assertIn(term,r["message"],r)
        return r

    def test_original_and_alternate_formulations_both_languages(self):
        for lang,qs,needles in (
            ("SK",("Aký je rozdiel medzi železom a oceľou?","Porovnaj oceľ so železom."),("železo","zliatina železa a uhlíka")),
            ("EN",("What is the difference between iron and steel?","Compare steel with iron."),("iron","alloy of iron and carbon")),
            ("SK",("Porovnaj železo a meď.","Porovnaj meďou a železom.","Porovnaj železo s meďou.","Fe vs Cu"),("26","29","Fe","Cu")),
            ("EN",("Compare iron and copper.","Compare Cu with Fe.","How does copper differ from iron?"),("26","29","Fe","Cu")),
            ("SK",("A medzi snehom a ľadom?","Porovnaj ľad so snehom."),("H₂O","kryštáliky")),
            ("EN",("And between snow and ice?","Compare ice with snow."),("H₂O","ice crystals")),
            ("SK",("Porovnaj mačku a psa.","Porovnaj psa s mačkou."),("cicavce","mačkovité","psovité")),
            ("EN",("Compare a cat and a dog.","Compare dog with cat."),("mammals","felids","canids")),
            ("SK",("Porovnaj pavúka s mravcom.",),("článkonožce","pavúkovce","hmyz")),
            ("EN",("Compare a spider with an ant.",),("arthropods","arachnids","insects")),
        ):
            for q in qs:
                with self.subTest(q=q,lang=lang):self.check(self.ask(q,lang),needles)
        self.assertEqual([],self.legacy)

    def test_general_element_pairs_not_hand_written(self):
        table=list(_elements().values()); self.assertEqual(118,len(table))
        for lang,field,form in (("SK","nazov","Porovnaj {} a {}"),("EN","name_en","Compare {} with {}")):
            for i in range(0,len(table),2):
                a,b=table[i:i+2]
                # Exact symbols cover also English Mercury and all newest elements.
                q=form.format(a["znacka"],b["znacka"])
                with self.subTest(q=q,lang=lang):
                    r=self.check(self.ask(q,lang),(a[field],b[field]))
                    props={c["value"] for t in r["comparison_audit"] for c in t["audit_trace"]["claims"]}
                    self.assertTrue({a["znacka"],b["znacka"],a["protonove_cislo"],b["protonove_cislo"]}<=props,r)
        self.assertFalse(self.legacy)

    def test_compound_and_element_keep_exact_distinction(self):
        for lang,q,needles in (("SK","Porovnaj CO a Co",("oxid uhoľnatý","kobalt","zlúčenina")),("EN","Compare CO with Co",("carbon monoxide","cobalt","compound"))):
            r=self.check(self.ask(q,lang),needles)
            self.assertIn("pubchem.ncbi.nlm.nih.gov/compound/281",r["source_details"])
        self.sk.entities.update({"vápnik":{"definition":"Vápnik je prvok."},"vapnik":{"type":"alias"},"vapenec":{"definition":"Hornina."}})
        self.sk.relations.append({"source":"vapnik","relation":"alias","target":"vapenec"})
        self.check(self.ask("Porovnaj K a Ca"),("draslík","vápnik","19","20"))

    def test_context_is_bounded_and_reaudited(self):
        self.check(self.ask("Porovnaj mačku a psa."))
        common=self.check(self.ask("Ktoré vlastnosti majú spoločné?"),("cicavce",))
        self.assertNotIn("Porovnanie: mačka",common["message"])
        self.assertEqual(2,len(common["comparison_audit"]))
        self.assertEqual("NEEDS_CLARIFICATION",self.ask("What do they have in common?","EN")["status"])
        self.assertEqual("NEEDS_CLARIFICATION",self.ask("Čo majú spoločné?",session="other")["status"])
        self.check(self.ask("A medzi snehom a ľadom?"),("H₂O",))
        common=self.check(self.ask("Čo majú spoločné?"),("H₂O",))
        self.assertNotIn("Rozdiel:",common["message"])
        self.ask("Čo je oceľ?")
        self.assertEqual("NEEDS_CLARIFICATION",self.ask("Čo majú spoločné?")["status"])
        self.assertFalse(self.legacy)

    def test_taxonomy_and_element_denials_do_not_make_false_common_claim(self):
        from inspektor_general.auditor import read_anti_graph
        # A denied family link must block a derived common-class answer too.
        denial=assertion("EN","domestic cat","is_a","felids")
        with patch("inspektor_general.auditor.read_anti_graph",side_effect=lambda p: read_anti_graph(p)|{denial}):
            result=self.ask("Compare cat and dog.","EN")
            self.assertNotIn("In common:",result["message"])
            self.assertTrue(result["knowledge_gap"])
        denial=assertion("EN","iron","has atomic number","26")
        with patch("inspektor_general.auditor.read_anti_graph",side_effect=lambda p: read_anti_graph(p)|{denial}):
            result=self.ask("Compare iron and copper.","EN")
            self.assertNotIn("atomic number:",result["message"])
            self.assertIn("chemical element",result["message"])
        self.en.relations.append({"source":"iron","relation":"has atomic number","target":"27","origin":"fixture"})
        r=self.ask("Compare iron and copper.","EN")
        self.assertNotIn("atomic number:",r["message"])

    def test_generic_structured_axes_and_missing_data(self):
        def data(name,count,material):
            return {"definition":{"text":f"Definition of {name}.","origin":"Fixture","source_url":f"https://example.org/{name}"},
                    "leg_count":{"value":count,"origin":"Fixture","source_url":f"https://example.org/{name}/legs"},
                    "material":{"text":material,"origin":"Fixture","source_url":f"https://example.org/{name}/material"}}
        self.en.entities.update({"fixture alpha":data("alpha",3,"wood"),"fixture beta":data("beta",4,"wood")})
        before=deepcopy(self.en)
        r=self.check(self.ask("Compare fixture alpha with fixture beta.","EN"),("number of legs","3","4","material","wood"))
        self.assertIn("https://example.org/alpha/legs",r["source_details"])
        common=self.check(self.ask("What do they have in common?","EN"),("wood",))
        self.assertNotIn("number of legs",common["message"])
        self.assertEqual(before,self.en)
        del self.en.entities["fixture beta"]["leg_count"]
        r=self.check(self.ask("Compare fixture alpha and fixture beta.","EN"),("wood",))
        self.assertNotIn("number of legs",r["message"])
        del self.en.entities["fixture beta"]["material"]
        r=self.ask("Compare fixture alpha and fixture beta.","EN")
        self.assertTrue(r["knowledge_gap"]);self.assertNotIn("In common:",r["message"])
        self.assertFalse(self.legacy)

    def test_no_guessing_from_unknown_or_wrong_alias(self):
        self.sk.entities.update({"salka":{"definition":"Obec."},"šálka":{"type":"alias"}})
        self.sk.relations.append({"source":"šálka","relation":"alias","target":"salka"})
        r=self.ask("Porovnaj šálku a Salka.")
        self.assertNotIn("Spoločné:",r["message"])
        self.assertTrue(r["knowledge_gap"])
        for q in ("Compare co and Co.","Compare Mercury and iron.","Compare xylunknown and iron.","Compare iron and copper and steel."):
            r=self.ask(q,"EN");self.assertTrue(r["knowledge_gap"],r);self.assertNotIn("In common:",r["message"])
        self.assertFalse(self.legacy)
