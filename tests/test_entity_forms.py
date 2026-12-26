
import unittest
from types import SimpleNamespace
from inspektor_general.grammar_forms import (resolve_entity_form,entity_forms,
    graph_form_matches,resolve_index_form)
from inspektor_general import geometry_reference as geometry
from inspektor_general.explanation_contract import Request, TopicResolution
from inspektor_general.topic_resolution import check_topic
import test_envoy_definitions as fixture

class EntityFormTests(unittest.TestCase):
    def test_generated_membership_and_comparison(self):
        cases=[
            ("hranol","hranoly","membership"),
            ("ihlan","ihlany","definition"),
            ("valec","valce","membership"),
            ("\u0161tvorec","\u0161tvorce","membership"),
            ("obd\u013a\u017enik","obd\u013a\u017eniky","membership"),
            ("geometrick\u00e9 teleso","geometrick\u00e9 teles\u00e1","membership"),
            ("rovinn\u00fd \u00fatvar","rovinn\u00e9 \u00fatvary","membership"),
            ("kocka","kockami","comparison"),
            ("\u017eelezo","\u017eelezom","comparison"),
            ("oce\u013e","oce\u013eou","comparison"),
            ("hranol","hranoloch","overview"),
            ("hranol","hranolov","overview"),
            ("turista","turisti","definition"),
            ("gu\u013ea","gule","definition"),
            ("ku\u017ee\u013e","ku\u017eele","membership"),
            ("valec","valcom","comparison"),
            ("zelen\u00e1 kocka","zelen\u00e9 kocky","membership"),
        ]
        for n,q,role in cases:
            with self.subTest(n=n,q=q,role=role):
                self.assertEqual(("form",(n,)),resolve_entity_form(q,"SK",{n:n},role=role))
                self.assertEqual(("missing",()),resolve_entity_form(q+"xxx","SK",{n:n},role=role))
        for n,q in [("box","boxes"),("class","classes"),("city","cities"),
                    ("prism","prisms"),("brush","brushes"),("toy","toys"),
                    ("red cube","red cubes"),("quiz","quizzes")]:
            with self.subTest(n=n,q=q):
                self.assertEqual(("form",(n,)),resolve_entity_form(q,"EN",{n:n},role="definition"))
                self.assertEqual(("missing",()),resolve_entity_form(q+"x","EN",{n:n},role="definition"))
    def test_exact_alias_and_collision_precedence(self):
        labels={"kocka":"kocka","kocky":"kocky"}
        self.assertEqual(("exact",("kocky",)),resolve_entity_form("kocky","SK",labels))
        self.assertEqual(("alias",("kocka",)),resolve_entity_form("hranoly","SK",{"kocka":"kocka","hranol":"hranol"},{"hranoly":"kocka"}))
        self.assertEqual(("ambiguous",("A","B")),resolve_entity_form("hranoly","SK",{"A":"hranol","B":"hranol"}))
        self.assertEqual(("ambiguous",("sud","s\u00fad")),resolve_entity_form("sud","SK",{"sud":"sud","s\u00fad":"s\u00fad"}))
        self.assertEqual(("exact",("s\u00fad",)),resolve_entity_form("s\u00fad","SK",{"sud":"sud","s\u00fad":"s\u00fad"}))
    def test_graph_changes_rechecked_not_cached(self):
        entities={"karta":{"attributes":{}}}
        self.assertEqual(("karta",),graph_form_matches("karty",entities,[],"SK","membership"))
        entities["kart"]={"attributes":{}}
        self.assertEqual(("kart","karta"),graph_form_matches("karty",entities,[],"SK","membership"))
        del entities["kart"];del entities["karta"]
        self.assertEqual((),graph_form_matches("karty",entities,[],"SK","membership"))
    def test_distinct_labels_same_generated_form(self):
        self.assertEqual(("ambiguous",("kart","karta")),resolve_entity_form("karty","SK",{"kart":"kart","karta":"karta"}))
        for i in range(20):
            # Synthetic nonce labels: no entity names hardcoded in resolver.
            stem="novotvar"+chr(97+i)+"lan"
            for lang,n,q in (("SK",stem,stem+"y"),("EN",stem,stem+"s")):
                with self.subTest(lang=lang,name=n):
                    self.assertEqual(("form",(n,)),resolve_entity_form(q,lang,{n:n}))
                    self.assertEqual(("missing",()),resolve_entity_form(q,lang,{}))
    def test_proper_names_and_irregular_forms_do_not_guess(self):
        for token,label in [("mesiace","Mesiac"),("zviery","zviera"),("diev\u010de","diev\u010da")]:
            with self.subTest(token=token,label=label):
                self.assertEqual(("missing",()),resolve_entity_form(token,"SK",{label:label}))
    def test_unknown_language_and_notation(self):
        for token in ("CO","Co","H2O","H\u2082O","Zn","Fe"):
            self.assertEqual(("missing",()),resolve_entity_form(token,"EN",{token:token}))
        self.assertEqual(("missing",()),resolve_entity_form("prisms","SK",{"hranoly":"hranoly"}))
        self.assertEqual(("missing",()),resolve_entity_form("hranoly","EN",{"prism":"prism"}))
        self.assertEqual(("missing",()),resolve_entity_form("kocky","XX",{"kocka":"kocka"}))
        self.assertEqual(("missing",()),resolve_entity_form("hranoly","SK",{}))
        self.assertEqual(("missing",()),resolve_entity_form("hnranoly","SK",{"hranol":"hranol"}))
    def test_no_semantic_shape_guess_or_undocumented_alias(self):
        self.assertEqual(("missing",()),resolve_entity_form("mrkva","SK",{"ku\u017ee\u013e":"ku\u017ee\u013e"}))
        self.assertEqual((),graph_form_matches("hranoly",{"hranol":{"attributes":{"type":"alias"}}},[],"SK","membership"))
        entities={"hranol":{"attributes":{}},"other":{"attributes":{}}}
        graph=SimpleNamespace(entities=entities,relations=[{"source":"hranoly","relation":"alias","target":"other"}])
        self.assertIsNone(resolve_index_form({"hranol":"prism"},"hranoly","SK","membership",labels={"prism":"hranol"},graph=graph))
        graph=SimpleNamespace(entities={"hranoly":{"attributes":{}}},relations=[])
        self.assertIsNone(resolve_index_form({"hranol":"prism"},"hranoly","SK","membership",labels={"prism":"hranol"},graph=graph))
    def test_original_term_independently_checked(self):
        def request(term,entity,label,language="SK",role="definition"):
            return Request(language,entity,("what","definition"),
                TopicResolution(term,entity,"normalized","entity_form_"+role,label))
        self.assertIsNone(check_topic(request("hranoly","hranol","hranol")))
        self.assertIsNone(check_topic(request("oce\u013eou","ocel","oce\u013e",role="comparison")))
        self.assertIsNotNone(check_topic(request("hranoly","kocka","kocka")))
        self.assertIsNotNone(check_topic(request("hranoly","kocka","hranol")))
        self.assertIsNotNone(check_topic(request("hranoly","hranol","hranol","EN")))

class EntityFormRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.fx=fixture.EnvoyDefinitions();self.fx.setUp();self.addCleanup(self.fx.doCleanups)
    def test_held_out_geometry_bilingual(self):
        qs=[
            ("sk","Patr\u00ed kocka medzi hranoly?","supported"),
            ("sk","Patria kocky medzi hranoly?","supported"),
            ("sk","Patria \u0161tvorce medzi obd\u013a\u017eniky?","supported"),
            ("sk","S\u00fa valce geometrick\u00e9 teles\u00e1?","supported"),
            ("sk","S\u00fa ihlany rovinn\u00e9 \u00fatvary?","contradicted"),
            ("en","Do squares belong to rectangles?","supported"),
            ("en","Are cylinders geometric solids?","supported"),
            ("en","Are pyramids plane figures?","contradicted"),
        ]
        before=[(len(g.entities),len(g.relations)) for g in (self.fx.app.kg_sk,self.fx.app.kg_en)]
        for lang,q,wanted in qs:
            with self.subTest(q=q):
                r=self.fx.ask(q,lang);self.assertEqual(wanted,r.get("claim_verdict"),r)
                self.assertEqual("audited",r["audit_trace"]["verdict"],r)
                self.assertTrue(all(e["provenance"]["source_url"].startswith("https://") for e in r["audit_trace"]["evidence"]))
        self.assertEqual(before,[(len(g.entities),len(g.relations)) for g in (self.fx.app.kg_sk,self.fx.app.kg_en)])
        self.assertFalse(self.fx.calls)
    def test_definitions_and_direction_controls(self):
        for lang,q in [("sk","\u010co s\u00fa valce?"),("sk","\u010co s\u00fa hranoly?"),("en","What are cylinders?")]:
            with self.subTest(q=q):
                r=self.fx.ask(q,lang);self.assertEqual("audited",r["audit_trace"]["verdict"],r)
        for lang,q in [("sk","Patria hranoly medzi kocky?"),("en","Are prisms cubes?")]:
            with self.subTest(q=q):
                r=self.fx.ask(q,lang);self.assertNotEqual("supported",r.get("claim_verdict"),r)
        self.assertFalse(self.fx.calls)

    def test_live_graph_definition_and_comparison_forms(self):
        self.fx.app.kg_en.entities["box"]={"attributes":{"definition":"A box is a container with sides."}}
        self.fx.app.kg_sk.entities["dreven\u00e1 krabica"]={"attributes":{"definition":"Dreven\u00e1 krabica je n\u00e1doba z dreva."}}
        self.fx.app.kg_sk.entities["oce\u013eov\u00e1 n\u00e1doba"]={"attributes":{"definition":"Oce\u013eov\u00e1 n\u00e1doba je n\u00e1doba z ocele."}}
        for lang,q,entity in [("en","What are boxes?","box"),("sk","\u010co s\u00fa dreven\u00e9 krabice?","dreven\u00e1 krabica")]:
            with self.subTest(q=q):
                r=self.fx.ask(q,lang);self.assertEqual(entity,r.get("entity"),r)
                self.assertEqual("audited",r["audit_trace"]["verdict"],r)
        r=self.fx.ask("Ak\u00fd je rozdiel medzi drevenou krabicou a oce\u013eovou n\u00e1dobou?")
        self.assertEqual({"dreven\u00e1 krabica","oce\u013eov\u00e1 n\u00e1doba"},{p["label"] for p in r["comparison_audit"]},r)
        for part in r["comparison_audit"]:
            self.assertEqual("audited",part["audit_trace"]["verdict"],part)
        self.assertFalse(self.fx.calls)

    def test_unknown_plural_membership_is_question_not_learning(self):
        before=(len(self.fx.app.kg_sk.entities),len(self.fx.app.kg_sk.relations))
        for q in ["Patria blargy medzi hranoly?","Nepatria blargy medzi hranoly?","Blargy patria medzi hranoly?"]:
            with self.subTest(q=q):
                r=self.fx.ask(q);self.assertEqual("unknown",r.get("claim_verdict"),r)
                self.assertNotEqual("pending_confirmation",r.get("status"),r)
        self.assertEqual(before,(len(self.fx.app.kg_sk.entities),len(self.fx.app.kg_sk.relations)))
        self.assertFalse(self.fx.calls)
