"""A09.8: exact material composition, inverse components and percentage bases."""
import unittest
from copy import deepcopy
from dataclasses import replace
from unittest.mock import patch

from test_shared_question_routing import public_graph
import test_envoy_sense_gate as fixtures
from inspektor_general import scoped_composition as sc
from inspektor_general.explanation_contract import Claim, assertion


class ScopedCompositionTests(unittest.TestCase):
    setUp = fixtures.EnvoySenseGate.setUp
    runtime = fixtures.EnvoySenseGate.runtime
    api = fixtures.EnvoySenseGate.api
    ask = fixtures.EnvoySenseGate.ask
    graph = fixtures.EnvoySenseGate.graph
    state = fixtures.EnvoySenseGate.state
    persist = fixtures.EnvoySenseGate.persist

    def load_public(self):
        for lang, name in (("sk", "autosave_kg.json"), ("en", "autosave_kg_en.json")):
            data = public_graph(name)
            graph = self.graph(lang)
            graph.entities.update(data.entities)
            graph.relations.extend(data.relations)
        self.persist()

    def asserted(self, response, basis, value):
        trace = response["audit_trace"]
        self.assertEqual("audited", trace["verdict"], response)
        self.assertEqual(basis, trace["quantity_basis"], response)
        self.assertEqual(value, trace["claims"][0]["value"], response)
        self.assertTrue(trace["evidence"], response)
        self.assertIn("E1:", response["source_details"])
        self.assertNotEqual("pending", response["answer_state"])
        return trace

    def gap(self, response):
        self.assertNotEqual("audited", response.get("audit_trace", {}).get("verdict"), response)
        self.assertFalse(response.get("audit_trace", {}).get("claims"), response)
        self.assertNotEqual("pending", response.get("answer_state"), response)
        self.assertTrue(response.get("knowledge_gap"), response)

    def test_actual_air_and_followup_basis(self):
        self.load_public()
        before = self.state()
        for lang, queries, follow, unqualified in (
            ("sk", ("Koľko percent objemu suchého vzduchu tvorí dusík?",), "A koľko percent hmotnosti?",
             "Koľko percent dusíka je v suchom vzduchu?"),
            ("en", ("What percentage of dry air is nitrogen by volume?", "What percentage by volume of dry air is nitrogen?"),
             "And what percentage by mass?", "What percentage of dry air is nitrogen?"),
        ):
            session = "fraction-" + lang
            for q in queries:
                t = self.asserted(self.ask(q, lang, session), "volume", "78.08")
                self.assertEqual("nitrogen_volume_percent", t["claims"][0]["predicate"])
                self.assertIn("science.nasa.gov", str(t["evidence"]))
            r = self.ask(follow, lang, session)
            self.gap(r)
            self.assertEqual("mass", r["audit_trace"]["requested_quantity_basis"])
            self.assertNotIn("78", r["message"])
            self.gap(self.ask(follow, lang, "new-" + lang))
            self.gap(self.ask(unqualified, lang))
            for invalid in (
                ("Koľko percent objemu suchého vzduchu tvorí iba dusík?", "Koľko percent objemu suchého vzduchu tvorí CO?")
                if lang == "sk" else ("What percentage by volume of dry air is only nitrogen?", "What percentage of dry air is Co by volume?")
            ):
                self.gap(self.ask(invalid, lang, session))
            self.asserted(self.ask(queries[0], lang, session), "volume", "78.08")
            other = "en" if lang == "sk" else "sk"
            self.ask("Čo je voda?" if other == "sk" else "What is water?", other, session)
            self.gap(self.ask(follow, lang, session))
        self.assertEqual(before, self.state())
        self.assertEqual([], self.calls)

    def test_made_of_composition_fallback_preserves_material_input(self):
        self.load_public()
        before = self.state()
        for question in ("What is air made of?", "What is air composed of?", "What does air consist of?"):
            r = self.ask(question, "en")
            self.assertEqual("audited", r["audit_trace"]["verdict"], r)
            self.assertEqual("composition", r["audit_trace"]["claims"][0]["predicate"], r)
            self.assertIn("by volume", r["message"].lower())
            self.assertIn("science.nasa.gov", r["source_details"])
        for lang, definition, follow in (
            ("en", "What is air?", "What is it made of?"),
            ("sk", "Čo je vzduch?", "Z čoho sa skladá?"),
        ):
            session = "air-context-" + lang
            self.assertEqual("audited", self.ask(definition, lang, session)["audit_trace"]["verdict"])
            r = self.ask(follow, lang, session)
            self.assertEqual("audited", r["audit_trace"]["verdict"], r)
            self.assertEqual("composition", r["audit_trace"]["claims"][0]["predicate"], r)
            self.assertIn("science.nasa.gov", r["source_details"])
        # Explicit manufacture never substitutes a finished composition.
        r = self.ask("What is air made from?", "en")
        self.assertNotEqual("audited", r.get("audit_trace", {}).get("verdict"), r)
        r = self.ask("What is glass made from?", "en")
        self.assertEqual("audited", r["audit_trace"]["verdict"], r)
        self.assertIn("raw materials", r["message"])
        self.assertNotIn("composition", [c["predicate"] for c in r["audit_trace"]["claims"]])
        self.assertEqual(before, self.state())
        self.assertEqual([], self.calls)

    def test_actual_finished_float_glass_uses_only_typed_oxide_evidence(self):
        self.load_public()
        before = self.state()
        for lang, query, raw, component, qualifier in (
            ("sk", "Z čoho sa skladá hotové sklo typu float?", "Z čoho sa vyrába sklo typu float?", "oxid kremičitý", "typicky"),
            ("en", "What is finished float glass composed of?", "What is float glass made from?", "silica", "typical"),
        ):
            r = self.ask(query, lang)
            self.assertEqual("PARTIAL", r["status"], r)
            self.assertEqual("audited", r["audit_trace"]["verdict"], r)
            self.assertEqual(["what", "oxide_composition"], r["audit_trace"]["aspect"], r)
            self.assertEqual({"oxide_composition"}, {c["predicate"] for c in r["audit_trace"]["claims"]})
            self.assertIn(component, r["message"].lower())
            self.assertIn(qualifier, r["message"].lower())
            self.assertIn("pilkington.com", r["source_details"])
            self.assertTrue(r["knowledge_gap"])
            self.assertNotIn("dolomite" if lang == "en" else "dolomit", r["message"].lower())
            material = self.ask(raw, lang)
            self.assertEqual("audited", material["audit_trace"]["verdict"], material)
            self.assertEqual({"materials"}, {c["predicate"] for c in material["audit_trace"]["claims"]})
            self.assertIn("dolomite" if lang == "en" else "dolomit", material["message"].lower())
        self.assertEqual(before, self.state())
        self.assertEqual([], self.calls)

    def test_typed_oxide_fallback_ablation_source_scope_and_no_raw_inputs(self):
        src = {"origin": "Synthetic fixture", "source_url": "https://example.invalid/oxide"}
        for lang, topic, query, oxide, raw in (
            ("sk", "zvoxide", "Z čoho sa skladá zvoxide?", "Typické zloženie zvoxide zahŕňa oxid fiktívneho prvku.",
             "Vstupné suroviny: zmes fiktívnych zložiek."),
            ("en", "eqoxide", "What is eqoxide composed of?", "Typical eqoxide contains a documented fixture oxide.",
             "Raw materials: mixture of fixture compounds."),
        ):
            graph = self.graph(lang)
            graph.add_entity(topic, {"oxide_composition": {"text": oxide, **src}, "materials": {"text": raw, **src}})
        self.persist()
        before = self.state()
        for lang, topic, query, oxide, raw in (
            ("sk", "zvoxide", "Z čoho sa skladá zvoxide?", "Typické zloženie zvoxide zahŕňa oxid fiktívneho prvku.",
             "Vstupné suroviny: zmes fiktívnych zložiek."),
            ("en", "eqoxide", "What is eqoxide composed of?", "Typical eqoxide contains a documented fixture oxide.",
             "Raw materials: mixture of fixture compounds."),
        ):
            graph = self.graph(lang)
            attrs = graph.entities[topic]["attributes"]
            record = deepcopy(attrs["oxide_composition"])
            result = self.ask(query,lang)
            self.assertEqual("audited", result["audit_trace"]["verdict"], result)
            self.assertEqual("oxide_composition", result["audit_trace"]["claims"][0]["predicate"])
            self.assertIn(oxide, result["message"])
            self.assertNotIn(raw, result["message"])
            # Removal / raw input alone / invalid field provenance.
            del attrs["oxide_composition"]
            missing = self.ask(query,lang)
            self.assertNotEqual("audited", missing["audit_trace"]["verdict"], missing)
            self.assertFalse(missing["audit_trace"]["claims"], missing)
            self.assertTrue(missing["knowledge_gap"], missing)

            for variant in (
                {"text": oxide},
                {"text": oxide, **src, "source_url": "https://["},
                {"text": oxide, **src, "origin": "user"},
                {"text": raw, **src},
                {"text": oxide, **src, "subject": "different topic"},
                {"text": oxide, **src, "language": "EN" if lang == "sk" else "SK"},
                {"text": oxide, **src, "scope": "one special sample"},
                {"text": oxide, **src, "negated": True},
                [record, {"text": oxide + " Different.", **src}],
            ):
                attrs["oxide_composition"] = variant
                with self.subTest(lang=lang, variant=variant):
                    self.gap(self.ask(query,lang))
            attrs["oxide_composition"] = record
            with patch("inspektor_general.auditor.read_anti_graph",
                       return_value={assertion(lang.upper(),topic,"oxide_composition",oxide)}):
                self.gap(self.ask(query,lang))
        self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)

    def test_inverse_components_and_no_unsupported_negation(self):
        self.load_public()
        before = self.state()
        for lang, yes, unknown in (
            ("sk", "Je dusík súčasťou vzduchu?", "Je vodík súčasťou vzduchu?"),
            ("en", "Is nitrogen a component of air?", "Is hydrogen a component of air?"),
        ):
            r = self.ask(yes, lang)
            self.assertEqual("supported", r["claim_verdict"], r)
            self.assertEqual("contains", r["audit_trace"]["claims"][0]["predicate"])
            r = self.ask(unknown, lang)
            self.assertEqual("unknown", r["claim_verdict"], r)
        self.assertEqual(before, self.state())
        self.assertEqual([], self.calls)

    def test_generalized_component_names_and_proof_direction(self):
        names = ("lomark", "bexurk", "cazint", "dofrel", "enpakz", "fugnis",
                 "giltev", "harnox", "ivodat", "jeksum", "kulpez", "moxybr")
        source = {"origin": "Synthetic fixture", "title": "Synthetic measured components",
                  "source_url": "https://example.invalid/fixture"}
        for lang in ("sk", "en"):
            graph = self.graph(lang)
            for i, stem in enumerate(names):
                material = ("zv" if lang == "sk" else "ex") + stem
                component = ("vx" if lang == "sk" else "vq") + stem
                graph.add_entity(material, {})
                graph.add_entity(component, {})
                for basis, value in (("volume", str(i+20)), ("mass", str(i+40))):
                    predicate = f"{component}_{basis}_percent"
                    graph.add_relation(material, predicate, value)
                    graph.find_relation(material, predicate, value).update(source)
                graph.add_relation(component, "component_of_mixture", material)
                graph.find_relation(component, "component_of_mixture", material).update(source)
        self.persist()
        before = self.state()
        for lang in ("sk", "en"):
            graph = self.graph(lang)
            for i, stem in enumerate(names):
                material = ("zv" if lang == "sk" else "ex") + stem
                component = ("vx" if lang == "sk" else "vq") + stem
                query = (f"Koľko percent objemu {material} tvorí {component}?" if lang == "sk"
                         else f"What percentage by volume of {material} is {component}?")
                follow = "A koľko percent hmotnosti?" if lang == "sk" else "And what percentage by mass?"
                inverse = (f"Je {component} súčasťou {material}?" if lang == "sk"
                           else f"Is {component} a component of {material}?")
                session = "fixture-" + lang + stem
                with self.subTest(lang=lang, stem=stem):
                    self.asserted(self.ask(query,lang,session),"volume",str(i+20))
                    self.asserted(self.ask(follow,lang,session),"mass",str(i+40))
                    result = self.ask(inverse,lang,session)
                    self.assertEqual("supported", result["claim_verdict"], result)
                    self.assertEqual("inverse_part", result["audit_trace"]["claims"][0]["rule_id"])
                    edge = graph.find_relation(component,"component_of_mixture",material)
                    edge["negated"] = True
                    missing = self.ask(inverse,lang,session)
                    self.assertNotEqual("supported", missing["claim_verdict"], missing)
                    edge.pop("negated")
        self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)

    def test_unseen_components_different_bases_ablation_and_conflict(self):
        pairs = (
            ("sk", "zvark", "plomak", "Koľko percent objemu zvarku tvorí plomak?", "A koľko percent hmotnosti?"),
            ("en", "flarnex", "kervon", "What percentage by volume of flarnex is kervon?", "And what percentage by mass?"),
        )
        for lang, mixture, component, q, follow in pairs:
            graph = self.graph(lang)
            graph.add_entity(mixture,{})
            graph.add_entity(component,{})
            for basis, value in (("volume","31.5"),("mass","52.6")):
                pred = f"{component}_{basis}_percent"
                graph.add_relation(mixture,pred,value)
                graph.find_relation(mixture,pred,value).update(
                    origin="Synthetic fixture", title="Documented percentage",
                    source_url="https://example.invalid/scoped")
        self.persist()
        before = self.state()
        for lang, mixture, component, q, follow in pairs:
            graph = self.graph(lang)
            ident = "synthetic-" + lang
            self.asserted(self.ask(q,lang,ident),"volume","31.5")
            self.asserted(self.ask(follow,lang,ident),"mass","52.6")
            parsed = sc.parse(q,lang.upper())
            _, m, c, records, problem = sc.snapshot(graph,lang.upper(),parsed)
            self.assertIsNone(problem)
            self.assertEqual((mixture,component),(m,c))
            claim = Claim(sc.RULE, mixture, f"{component}_volume_percent", "31.5", ("E1",))
            self.assertTrue(sc.audit(graph,lang.upper(),parsed,records,claim))
            self.assertFalse(sc.audit(graph,lang.upper(),parsed,records,replace(claim,value="52.6")))
            self.assertFalse(sc.audit(graph,lang.upper(),parsed,records,replace(claim,predicate=f"{component}_mass_percent")))
            saved = deepcopy(graph.relations)
            saved_entities = deepcopy(graph.entities)
            edge = graph.find_relation(mixture,f"{component}_volume_percent","31.5")
            edge["source_url"] = ""
            self.gap(self.ask(q,lang,ident))
            self.assertFalse(sc.audit(graph,lang.upper(),parsed,records,claim))
            graph.relations[:] = deepcopy(saved)
            edge = graph.find_relation(mixture,f"{component}_volume_percent","31.5")
            edge["scope"] = "special sample"
            self.gap(self.ask(q,lang,ident))
            graph.relations[:] = deepcopy(saved)
            graph.add_relation(mixture,f"{component}_volume_percent","41")
            self.gap(self.ask(q,lang,ident))
            graph.entities.clear(); graph.entities.update(saved_entities)
            graph.relations[:] = deepcopy(saved)
            graph.relations[:] = [e for e in saved if e["relation"] != f"{component}_volume_percent"]
            self.gap(self.ask(q,lang,ident))
            self.assertFalse(sc.audit(graph,lang.upper(),parsed,records,claim))
            graph.relations[:] = saved
            with patch.object(sc,"registries",return_value=({assertion(lang.upper(),mixture,claim.predicate,"31.5")}, [])):
                self.gap(self.ask(q,lang,ident))
        self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)


if __name__ == "__main__":
    unittest.main()
