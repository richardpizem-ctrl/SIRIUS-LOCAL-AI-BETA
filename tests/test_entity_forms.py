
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

    def test_natural_membership_same_audited_evidence(self):
        # Reproduce the old inert plural node from the public SK seed, then
        # verify that a reviewed grammatical alias is usable without merging it.
        g=self.fx.app.kg_sk
        g.entities["hviezdy"]={}
        g.relations.append({"source":"hviezdy","relation":"patria","target":"medzi najpočetnejšie objekty"})
        from copy import deepcopy
        before=deepcopy((g.entities,g.relations,self.fx.app.kg_en.entities,self.fx.app.kg_en.relations))
        groups=[
            ("sk",("Je Slnko hviezda?","Patrí Slnko medzi hviezdy?"),"supported"),
            ("sk",("Sú pavúky hmyz?","Sú pavúky hmyzom?","Patria pavúky medzi hmyz?"),"contradicted"),
            ("sk",("Je oceľ chemický prvok?","Patrí oceľ medzi chemické prvky?"),"contradicted"),
            ("en",("Is the Sun a star?","Does the Sun belong to stars?"),"supported"),
            ("en",("Are spiders insects?","Do spiders belong to insects?"),"contradicted"),
            ("en",("Is steel a chemical element?","Does steel belong to chemical elements?"),"contradicted"),
        ]
        for lang,questions,verdict in groups:
            expected=None
            for q in questions:
                with self.subTest(q=q):
                    result=self.fx.ask(q,lang)
                    self.assertEqual(verdict,result.get("claim_verdict"),result)
                    t=result["audit_trace"];self.assertEqual("audited",t["verdict"],result)
                    # Compare underlying claims/evidence, not only the displayed verdict.
                    fact=(t["claims"],t["evidence"])
                    if expected is None:expected=fact
                    else:self.assertEqual(expected,fact,q)
        self.assertEqual(before,(g.entities,g.relations,self.fx.app.kg_en.entities,self.fx.app.kg_en.relations))
        self.assertFalse(self.fx.calls)

    def test_unseen_membership_forms_directions_ablation_and_conflict(self):
        from copy import deepcopy
        src={"origin":"Synthetic fixture","title":"Synthetic fixture only","source_url":"https://example.invalid/membership"}
        for lang,g in (("sk",self.fx.app.kg_sk),("en",self.fx.app.kg_en)):
            def question(a,b,negative=False):
                if lang=="sk":return f'{"Nepatrí" if negative else "Patrí"} {a} medzi {b}?'
                return f'Does {a} {"not " if negative else ""}belong to {b}?'
            def expected(q,verdict):
                snapshot=deepcopy((g.entities,g.relations))
                r=self.fx.ask(q,lang)
                self.assertEqual(verdict,r.get("claim_verdict"),(q,r))
                t=r["audit_trace"]
                self.assertEqual(snapshot,(g.entities,g.relations))
                if verdict in {"supported","contradicted"}:
                    self.assertEqual("audited",t["verdict"],r)
                    self.assertTrue(t["evidence"] and t["claims"])
                    self.assertTrue(all(e["provenance"].get("source_url") for e in t["evidence"]))
                else:self.assertFalse(t.get("claims"),r)
            for i in range(12):
                a,b,c=(f"vorn{chr(97+i)}{suffix}" for suffix in ("lan","bar","tan"))
                g.entities.update({x:{} for x in (a,b,c)})
                first={"source":a,"relation":"is_a","target":b,**src}
                second={"source":b,"relation":"is_a","target":c,**src}
                g.relations.extend((first,second))
                plural=c+("y" if lang=="sk" else "s")
                q=question(a,plural)
                expected(q,"supported")
                expected(question(a,plural,True),"contradicted")
                expected(question(c,a),"unknown")
                if lang=="sk":expected(f'Je {a} {c}om?',"supported")
                g.relations.remove(second)
                expected(q,"unknown")
                g.relations.append(second)
                conflict={"source":a,"relation":"is_a","target":c,"negative":True,**src}
                g.relations.append(conflict)
                expected(q,"conflict")
                g.relations.remove(conflict)
                g.relations.remove(first);g.relations.remove(second)
        self.assertFalse(self.fx.calls)

    def test_membership_shadow_collision_and_nonclass_relations(self):
        from copy import deepcopy
        src={"origin":"Synthetic fixture","title":"Synthetic fixture only","source_url":"https://example.invalid/membership"}
        g=self.fx.app.kg_sk
        q="Patrí Slnko medzi hviezdy?"
        g.entities["hviezdy"]={}
        g.entities["neznáma trieda"]={}
        # An explicit typed homograph must not be silently treated as a class alias.
        for edge in ({"source":"hviezdy","relation":"is_a","target":"neznáma trieda",**src},
                     {"source":"hviezdy","relation":"alias","target":"neznáma trieda"},
                     {"source":"HVIEZDY","relation":"patrí medzi","target":"neznáma trieda"},
                     {"source":"slnko","relation":"is_a","target":"hviezdy","negative":True}):
            g.relations.append(edge)
            snapshot=deepcopy((g.entities,g.relations))
            result=self.fx.ask(q)
            self.assertTrue(result["knowledge_gap"],result)
            self.assertFalse(result["audit_trace"].get("claims"))
            self.assertEqual(snapshot,(g.entities,g.relations))
            g.relations.remove(edge)
        # Exact reviewed alias is available again after removal, but no
        # generic unknown/colliding form is allowed to grant identity.
        self.assertEqual("supported",self.fx.ask(q)["claim_verdict"])
        for n in ("vorlan","karta","kart"):g.entities[n]={}
        g.relations.append({"source":"vorlan","relation":"is_a","target":"kart",**src})
        self.assertTrue(self.fx.ask("Patrí vorlan medzi karty?")["knowledge_gap"])
        # A sourced membership/ownership edge can answer the exact relation;
        # it is never promoted into a transitive subclass link.
        en=self.fx.app.kg_en
        for n in ("vorlan","borrower","club"):en.entities[n]={}
        en.relations.extend((
            {"source":"vorlan","relation":"belongs to","target":"borrower",**src},
            {"source":"borrower","relation":"belongs to","target":"club",**src},
        ))
        self.assertEqual("supported",self.fx.ask("Does vorlan belong to borrower?","en")["claim_verdict"])
        for q in ("Does vorlan belong to club?","Is vorlan a borrower?"):
            r=self.fx.ask(q,"en");self.assertTrue(r["knowledge_gap"],r)
            self.assertFalse(r["audit_trace"].get("claims"),r)
        self.assertFalse(self.fx.calls)
