
import unittest

import test_envoy_definitions as fixture


class FollowupRegression(unittest.TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def test_selected_count_carries_only_aspect(self):
        for lang, name, wanted, other, description, body, first, count, follow in (
            ("en", "Crane", "Crane (vehicle)", "Crane (bird)", "equipment",
             "A crane is a lifting vehicle. The crane has six wheels.",
             "What is a crane?", "How many wheels does it have?", "And a passenger car?"),
            ("sk", "\u017deriav", "\u017deriav (stroj)", "\u017deriav (vt\u00e1k)", "stroj",
             "\u017deriav je zdv\u00edhac\u00ed stroj. \u017deriav m\u00e1 \u0161es\u0165 kolies.",
             "\u010co je \u017eeriav?", "Ko\u013eko m\u00e1 kolies?", "A osobn\u00e9 auto?"),
        ):
            with self.subTest(lang=lang):
                f = self.fx
                f._meaning_fixture(lang, name, wanted, other, description, body)
                yes = "YES" if lang == "en" else "\u00c1NO"
                f.ask(first, lang)
                self.assertEqual("ENVOY_MEANING_CHOICE", f.ask(yes, lang)["inspektor"]["intent"])
                self.assertEqual("ENVOY_MEANING_APPROVAL", f.ask(wanted, lang)["inspektor"]["intent"])
                preview = f.ask(yes, lang)
                self.assertEqual("ENVOY_WRITE_CONFIRMATION", preview["inspektor"]["intent"],preview)
                self.assertNotIn(wanted.casefold(),f.app.kg_en.entities if lang=="en" else f.app.kg_sk.entities)
                self.assertEqual("ENVOY_MEANING_COUNT_APPROVAL", f.ask(count, lang)["inspektor"]["intent"])
                answer = f.ask(yes, lang)
                self.assertEqual("ENVOY_MEANING_COUNT_ANSWER", answer["inspektor"]["intent"], answer)
                self.assertIn(": 6.", answer["message"])
                before = len(f.calls)
                answer = f.ask(follow, lang)
                self.assertEqual("CONTEXT_FOLLOWUP", answer["inspektor"]["intent"], answer)
                self.assertEqual(["4"], [c["value"] for c in answer["audit_trace"]["claims"]])
                self.assertNotIn(wanted, answer["source_details"])
                self.assertNotIn("wikipedia.org", answer["source_details"])
                self.assertEqual(before, len(f.calls))
                self.assertEqual("NO_PENDING_REQUEST", f.ask(yes, lang)["inspektor"]["intent"])
                self.assertEqual(before, len(f.calls))

    def test_direct_and_contextual_recipe_use_only_recipe_evidence(self):
        for lang, name, body, definition, short, direct, steps in (
            ("en", "Potato salad", "Potato salad is a dish made from cooked potatoes.",
             "What is potato salad?", "How do I prepare it?", "Recipe for potato salad.",
             ("Cook the potatoes.", "Let them cool.")),
            ("sk", "Zemiakov\u00fd \u0161al\u00e1t", "Zemiakov\u00fd \u0161al\u00e1t je jedlo z varen\u00fdch zemiakov.",
             "\u010co je zemiakov\u00fd \u0161al\u00e1t?", "Ako ho pripravi\u0165?", "Recept na zemiakov\u00fd \u0161al\u00e1t.",
             ("Uvar zemiaky.", "Nechaj ich vychladn\u00fa\u0165.")),
        ):
            with self.subTest(lang=lang):
                f = self.fx
                entity = name.casefold()
                f.records[lang, entity] = fixture.page(name, body, lang)
                f.accepted(definition, lang)
                before = len(f.calls)
                self.assertEqual("NEEDS_CLARIFICATION", f.ask(short, lang, session="other")["status"])
                for q in (short, direct):
                    answer = f.ask(q, lang)
                    self.assertEqual("ENVOY_RECIPE_PROPOSAL", answer["inspektor"]["intent"], answer)
                    self.assertEqual(entity, answer["entity"])
                    self.assertEqual("ENVOY_PROPOSAL", answer["status"])
                    self.assertEqual(["missing_evidence"], answer["audit_trace"]["gaps"], answer)
                    self.assertNotIn(body, answer["message"])
                graph = f.app.kg_en if lang == "en" else f.app.kg_sk
                url = "https://example.test/recipe-fixture"
                graph.set_attribute(entity, "recipe_steps", list(steps))
                graph.set_attribute(entity, "recipe_steps_provenance",
                                    {"origin": "Fixture", "article_title": "Fixture Recipe", "source_url": url})
                f.ask(definition, lang)  # Existing local definition must also establish topic.
                answer = f.ask(short, lang)
                self.assertEqual("audited", answer["audit_trace"]["verdict"], answer)
                self.assertEqual(["C1"], [x["claim_id"] for x in answer["audit_trace"]["claims"]])
                self.assertIn(steps[0], answer["message"])
                self.assertIn(steps[1], answer["message"])
                self.assertIn(url, answer["source_details"])
                self.assertEqual(before, len(f.calls))


    def test_prepare_is_not_always_a_recipe(self):
        for lang, topic, query in (
            ("sk", "kladivo", "Ako pripravit kladivo?"),
            ("en", "hammer", "How do I prepare a hammer?"),
        ):
            graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
            graph.add_entity(topic, {"definition": "A tool."})
            result = self.fx.ask(query, lang)
            self.assertNotEqual("RECIPE_QUESTION", result["inspektor"]["intent"], result)
        self.assertFalse(self.fx.calls)

    def test_existing_definition_with_real_wording_keeps_its_topic(self):
        for lang, name, definition, short, body in (
            ("sk", "Zemiakový šalát", "Čo je zemiakový šalát?", "Ako ho pripraviť?",
             "Zemiakový šalát je druh jedla konzumovaný v mnohých krajinách sveta."),
            ("en", "Potato salad", "What is potato salad?", "How do I prepare it?",
             "Potato salad is a type of dish eaten in many countries."),
        ):
            with self.subTest(lang=lang):
                f = self.fx
                entity = name.casefold()
                f.records[lang, entity] = fixture.page(name, body, lang)
                f.accepted(definition, lang)
                f.app = f.runtime()  # Read the stored Envoy result after restart.
                before = len(f.calls)
                self.assertIn(body, f.ask(definition, lang)["message"])
                provenance = "Aký je zdroj?" if lang == "sk" else "Show source"
                self.assertEqual("PROVENANCE", f.ask(provenance, lang)["inspektor"]["intent"])
                answer = f.ask(short, lang)
                self.assertEqual(entity, answer["entity"], answer)
                self.assertEqual("ENVOY_RECIPE_PROPOSAL", answer["inspektor"]["intent"], answer)
                self.assertEqual(["missing_evidence"], answer["audit_trace"]["gaps"], answer)
                self.assertNotIn(body, answer["message"])
                no = "NIE" if lang == "sk" else "NO"
                self.assertEqual("ENVOY_CANCELLED", f.ask(no, lang)["inspektor"]["intent"])
                self.assertEqual(before, len(f.calls))

    def test_context_binding_does_not_depend_on_description_wording(self):
        for lang, topic, definition, short, body in (
            ("sk", "šalátový tanier", "Čo je šalátový tanier?", "Ako ho pripraviť?", "Šalátový tanier sa podáva studený."),
            ("en", "salad plate", "What is a salad plate?", "How do I prepare it?", "A salad plate is served cold."),
        ):
            graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
            graph.add_entity(topic, {"definition": {"text": body, "source_url": "https://example.test/definition"}})
            self.assertIn(body, self.fx.ask(definition, lang)["message"])
            answer = self.fx.ask(short, lang)
            self.assertEqual(topic, answer["entity"], answer)
            self.assertEqual("PREPARATION_QUESTION", answer["inspektor"]["intent"], answer)
            self.assertEqual(["missing_evidence"], answer["audit_trace"]["gaps"], answer)
            missing = self.fx.ask(short, lang, session="other")
            self.assertEqual("NEEDS_CLARIFICATION", missing["status"], missing)
            self.assertEqual("PREPARATION_QUESTION", missing["inspektor"]["intent"], missing)
        self.assertFalse(self.fx.calls)

    def test_contextual_tool_preparation_is_not_a_recipe(self):
        for lang, topic, definition, short, body in (
            ("sk", "kladivo", "Čo je kladivo?", "Ako ho pripraviť?", "Kladivo je ručný nástroj."),
            ("en", "hammer", "What is a hammer?", "How do I prepare it?", "A hammer is a hand tool."),
        ):
            graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
            graph.add_entity(topic, {"definition": {"text": body, "source_url": "https://example.test/tool"}})
            self.fx.ask(definition, lang)
            answer = self.fx.ask(short, lang)
            self.assertEqual("PREPARATION_QUESTION", answer["inspektor"]["intent"], answer)
            self.assertEqual(topic, answer["entity"], answer)
            self.assertEqual("NOT_FOUND", answer["status"], answer)
        self.assertFalse(self.fx.calls)
