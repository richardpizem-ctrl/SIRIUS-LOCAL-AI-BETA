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


    def _context_fixture(self,lang,a,b,*,count_a=3,count_b=4):
        graph=self.en if lang=="EN" else self.sk
        def data(name,count):
            origin={"origin":"Synthetic fixture","source_url":"https://example.invalid/"+name.replace(" ","-")}
            return {"definition":{"text":"Definition of "+name+".",**origin},
                    "leg_count":{"value":count,**origin},
                    "material":{"text":"wood" if lang=="EN" else "drevo",**origin}}
        graph.entities.update({a:data(a,count_a),b:data(b,count_b)})
        return graph

    def _context_ask(self,lang,name,session="s"):
        return self.ask(("What is " if lang=="EN" else "\u010co je ")+name+"?",lang,session)

    def test_contextual_pair_real_public_graph_and_property_followup(self):
        from test_shared_question_routing import public_graph
        for lang,f in (("SK","autosave_kg.json"),("EN","autosave_kg_en.json")):
            g=public_graph(f)
            target=self.sk if lang=="SK" else self.en
            target.entities.update(g.entities)
            target.relations.extend(g.relations)
            before=deepcopy(target)
            if lang=="SK":
                questions=("\u010co je \u017eelezo?","\u010co je me\u010f?","Porovnaj ich.")
                property_questions=("Ak\u00fa chemick\u00fa zna\u010dku m\u00e1 \u017eelezo?","A me\u010f?","Porovnaj ich.")
                pair=["\u017eelezo","me\u010f"]
            else:
                questions=("What is the chemical symbol of iron?","What is copper?","Compare them.")
                property_questions=("What is the chemical symbol of iron?","And copper?","Compare them.")
                pair=["iron","copper"]
            for i,seq in enumerate((questions,property_questions)):
                sess=f"public-{lang}-{i}"
                for q in seq[:2]:
                    r=self.ask(q,lang,sess)
                    self.assertEqual("audited",r["audit_trace"]["verdict"],r)
                r=self.check(self.ask(seq[2],lang,sess),("26","29","Fe","Cu"))
                self.assertEqual(pair,r["comparison_terms"],r)
            self.assertEqual(before,target)
        self.assertFalse(self.legacy)

    def test_contextual_pair_is_general_for_unseen_subjects(self):
        for lang in ("SK","EN"):
            for i in range(12):
                a=f"zvpon{i} alpha";b=f"zvpon{i} beta"
                graph=self._context_fixture(lang,a,b,count_a=i+2,count_b=i+3)
                # Same surface in the other language is not used.
                before=deepcopy(graph)
                sess=f"fresh-{lang}-{i}"
                for name in (a,b):
                    r=self._context_ask(lang,name,sess)
                    self.assertEqual("OK",r["status"],r)
                    self.assertEqual("audited",r["audit_trace"]["verdict"],r)
                forms=("Compare them.","How do they differ?","What do they have in common?") if lang=="EN" else (
                    "Porovnaj ich.","Ak\u00fd je medzi nimi rozdiel?","\u010co maj\u00fa spolo\u010dn\u00e9?")
                for q in forms:
                    r=self.check(self.ask(q,lang,sess),("wood" if lang=="EN" else "drevo",))
                    self.assertEqual([a,b],r["comparison_terms"],r)
                    self.assertEqual([a,b],r["context_binding"]["topics"],r)
                    self.assertTrue(all(c["evidence_ids"] for row in r["comparison_audit"] for c in row["audit_trace"]["claims"]),r)
                self.assertEqual(before,graph)
        self.assertFalse(self.legacy)

    def test_contextual_pair_boundaries_and_reset(self):
        for lang in ("SK","EN"):
            a,b,c="zvfirst","zvsecond","zvthird"
            self._context_fixture(lang,a,b);self._context_fixture(lang,c,"zvfourth")
            q="Compare them." if lang=="EN" else "Porovnaj ich."
            unknown="What is zunseen?" if lang=="EN" else "\u010co je zunseen?"
            other="EN" if lang=="SK" else "SK"
            otherq="Compare them." if other=="EN" else "Porovnaj ich."
            def start(session):
                self._context_ask(lang,a,session);self._context_ask(lang,b,session)
            self.assertEqual("NEEDS_CLARIFICATION",self.ask(q,lang,"new")["status"])
            self._context_ask(lang,a,"one")
            self.assertEqual("NEEDS_CLARIFICATION",self.ask(q,lang,"one")["status"])
            start("third");self._context_ask(lang,c,"third")
            self.assertEqual("NEEDS_CLARIFICATION",self.ask(q,lang,"third")["status"])
            start("unknown");self.ask(unknown,lang,"unknown")
            self.assertEqual("NEEDS_CLARIFICATION",self.ask(q,lang,"unknown")["status"])
            start("switch");self.assertEqual("NEEDS_CLARIFICATION",self.ask(otherq,other,"switch")["status"])
            self.assertEqual("NEEDS_CLARIFICATION",self.ask(q,lang,"switch")["status"])
            start("channel")
            self.assertEqual("NEEDS_CLARIFICATION",self.app.process({"input":q,"language":lang,"session_id":"channel","channel":"other"})["status"])
            self.check(self.ask(q,lang,"channel"))
            start("reset");self.app.reset_session("reset")
            self.assertEqual("NEEDS_CLARIFICATION",self.ask(q,lang,"reset")["status"])
            start("named")
            explicit=f"Compare {a} and {c}." if lang=="EN" else f"Porovnaj {a} a {c}."
            self.assertEqual([a,c],self.check(self.ask(explicit,lang,"named"))["comparison_terms"])
            start("thanks")
            self.ask("Thanks for your help." if lang=="EN" else "\u010eakujem za pomoc.",lang,"thanks")
            self.ask("Show source." if lang=="EN" else "Uk\u00e1\u017e zdroj.",lang,"thanks")
            self.check(self.ask(q,lang,"thanks"))
        # Unknown questions can enter the mock legacy route; no real network.

    def test_contextual_pair_rechecks_current_evidence_not_old_answers(self):
        for lang in ("SK","EN"):
            a,b="zvproofa","zvproofb";graph=self._context_fixture(lang,a,b)
            q="Compare them." if lang=="EN" else "Porovnaj ich."
            self._context_ask(lang,a);self._context_ask(lang,b)
            saved=deepcopy(graph.entities[b])
            del graph.entities[b]["leg_count"]
            r=self.check(self.ask(q,lang),("wood" if lang=="EN" else "drevo",))
            self.assertNotIn("number of legs" if lang=="EN" else "po\u010det n\u00f4h",r["message"])
            del graph.entities[b]["material"]
            r=self.ask(q,lang);self.assertTrue(r["knowledge_gap"],r)
            self.assertNotIn("In common:" if lang=="EN" else "Spolo\u010dn\u00e9:",r["message"])
            graph.entities[b]=saved
            # A fully unsupported explicit pair cannot establish a lasting referent.
            self.ask("Compare zvunknown and zvproofb" if lang=="EN" else "Porovnaj zvunknown a zvproofb",lang)
            self.assertEqual("NEEDS_CLARIFICATION",self.ask(q,lang)["status"])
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

    def test_comparison_forms_reference_and_new_operands_real_runtime(self):
        from test_envoy_definitions import EnvoyDefinitions
        from test_shared_question_routing import public_graph
        from inspektor_general.grammar_forms import resolve_entity_form
        fx=EnvoyDefinitions();fx.setUp();self.addCleanup(fx.doCleanups)
        for lang,g in (("sk",fx.app.kg_sk),("en",fx.app.kg_en)):
            baseline=public_graph("autosave_kg.json" if lang=="sk" else "autosave_kg_en.json")
            g.entities.update(baseline.entities)
            g.relations.extend(baseline.relations)
        def compare(lang,query,session):
            r=fx.ask(query,lang,session=session)
            self.assertEqual("LOCAL_COMPARISON",r["inspektor"]["intent"],r)
            return r
        before=deepcopy((fx.app.kg_sk.entities,fx.app.kg_sk.relations,
                         fx.app.kg_en.entities,fx.app.kg_en.relations))
        for lang,plain,variants,labels in (
            ("sk","Porovnaj kocka a kváder",("Porovnaj kocku a kváder","POROVNAJ KOCKU A KVADER"),{"kocka","kváder"}),
            ("sk","Porovnaj ľad a kvapalná voda",("Čím sa odlišuje ľad od kvapalnej vody?",
                "V čom sa líši ľad od kvapalnej vody?","Cim sa odlisuje lad od kvapalnej vody?"),{"ľad","kvapalná voda"}),
            ("en","Compare ice with liquid water",("How does ice differ from liquid water?",),{"ice","liquid water"}),
        ):
            baseline=compare(lang,plain,"baseline-"+lang)
            for q in variants:
                with self.subTest(q=q):
                    result=compare(lang,q,"variant-"+q)
                    self.assertEqual(baseline["status"],result["status"],result)
                    self.assertEqual(baseline["knowledge_gap"],result["knowledge_gap"],result)
                    self.assertEqual(baseline["message"],result["message"],result)
                    parts=result["comparison_audit"]
                    self.assertEqual(labels,{row["label"] for row in parts})
                    for part in parts:
                        trace=part["audit_trace"]
                        self.assertEqual("audited",trace["verdict"],part)
                        self.assertTrue(all(e["provenance"]["source_url"].startswith("https://")
                                            for e in trace["evidence"]),part)
            if "kocka" in labels:
                # The two descriptions are supported, not a proof of
                # equal or different values on some unspecified axis.
                self.assertTrue(baseline["knowledge_gap"],baseline)
        self.assertEqual(before,(fx.app.kg_sk.entities,fx.app.kg_sk.relations,
                                 fx.app.kg_en.entities,fx.app.kg_en.relations))
        def add(g,name,lang,n):
            src={"origin":"Synthetic fixture","source_url":"https://example.invalid/"+str(n)}
            g.entities[name]={"attributes":{"definition":{"text":"Definition of "+name+".",**src},
                                  "material":{"text":"drevo" if lang=="sk" else "wood",**src}}}
        for lang,g in (("sk",fx.app.kg_sk),("en",fx.app.kg_en)):
            for idx,letter in enumerate("abcdefghijkl"):
                if lang=="sk":
                    a,b=f"drevená zvpon{letter}ka",f"oceľová zvpon{letter}na"
                    aacc,bacc=f"drevenú zvpon{letter}ku",f"oceľovú zvpon{letter}nu"
                    bgen=f"oceľovej zvpon{letter}ny"
                    qs=(f"Porovnaj {aacc} a {bacc}",f"Čím sa odlišuje {a} od {bgen}?")
                else:
                    a,b=f"wooden zvpon{letter} box",f"steel zvpon{letter} tray"
                    qs=(f"Compare {a}s with {b}s", f"How does {a} differ from {b}?")
                    # Regular -es for box; do not make a typo a supported alias.
                    qs=(qs[0].replace("boxs","boxes"),qs[1])
                add(g,a,lang,idx);add(g,b,lang,idx+100)
                for q in qs:
                    with self.subTest(q=q):
                        r=compare(lang,q,"synthetic-"+q)
                        self.check(r,("drevo" if lang=="sk" else "wood",))
                        self.assertEqual({a,b},{p["label"] for p in r["comparison_audit"]},r)
        # Collision in generated grammatical forms: never pick the candidate
        # with more evidence or issue a false assertion about the pair.
        g=fx.app.kg_sk
        for n in ("zvponkart","zvponkarta","zvponnádoba"):
            add(g,n,"sk",777)
        tier,hits=resolve_entity_form("zvponkartu","SK",{"zvponkart":"zvponkart","zvponkarta":"zvponkarta"},role="comparison")
        self.assertEqual("ambiguous",tier);self.assertEqual(2,len(hits))
        for q in ("Porovnaj zvponkartu a zvponnádobu","Porovnaj neexistujucu a zvponnádobu",
                  "Porovnaj wooden zvpona boxes a zvponnádobu"):
            r=compare("sk",q,"guard-"+q)
            self.assertTrue(r["knowledge_gap"],r)
            self.assertNotEqual("OK",r["status"],r)
            self.assertNotIn("Spoločné:",r["message"])
            self.assertTrue(all(p["label"] not in {"zvponkart","zvponkarta","wooden zvpona box"}
                                for p in r["comparison_audit"]),r)
        # A local generated form must not silently win over a different
        # reviewed geometry identity in the shared comparison inventory.
        add(g,"kock","sk",778)
        r=compare("sk","Porovnaj kocku a kváder","reference-collision")
        self.assertTrue(r["knowledge_gap"],r)
        self.assertNotEqual("OK",r["status"],r)
        self.assertTrue(all(p["label"] not in {"kock","kocka"}
                            for p in r["comparison_audit"]),r)
        self.assertFalse(fx.calls)
