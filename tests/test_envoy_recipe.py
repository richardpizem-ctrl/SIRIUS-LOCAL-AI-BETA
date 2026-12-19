"""Regression tests for consent, source identity and completeness of a recipe."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_envoy_definitions as fixture


class EnvoyRecipeTests(TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def cases(self):
        return (
            ("sk", "Zemiakový šalát", "Čo je zemiakový šalát?", "Ako ho pripraviť?", "ÁNO", "NIE",
             "Zemiakový šalát je druh jedla.",
             "<h2>Recept</h2><h3>Suroviny</h3><ul><li>500 g zemiakov</li><li>1 uhorka</li></ul>"
             "<h3>Postup</h3><ol><li>Uvarte zemiaky a nechajte ich vychladnúť.</li>"
             "<li>Nakrájajte zemiaky a uhorku a všetko premiešajte.</li></ol>"),
            ("en", "Potato salad", "What is potato salad?", "How do I prepare it?", "YES", "NO",
             "Potato salad is a type of dish.",
             "<h2>Recipe</h2><h3>Ingredients</h3><ul><li>500 g potatoes</li><li>1 cucumber</li></ul>"
             "<h3>Directions</h3><ol><li>Boil the potatoes and let them cool.</li>"
             "<li>Chop the potatoes and cucumber, then combine them.</li></ol>"),
        )

    def setup_case(self, case):
        lang, title, definition, followup, yes, no, body, html = case
        graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
        entity = title.casefold()
        graph.add_entity(entity, {"definition": {"text": body, "source_url": "https://example.test/definition"}})
        self.fx.records[lang, entity] = fixture.page(title, html, lang)
        return graph, entity

    def offer(self, case):
        lang, title, definition, followup, *_ = case
        snapshot = len(self.fx.calls)
        self.fx.ask(definition, lang)
        row = self.fx.ask(followup, lang)
        self.assertEqual("ENVOY_PROPOSAL", row["status"], row)
        self.assertEqual("ENVOY_RECIPE_PROPOSAL", row["inspektor"]["intent"])
        self.assertIn(title.casefold(), row["message"])
        self.assertEqual(snapshot, len(self.fx.calls))

    def test_exact_consent_checks_one_article_and_audits_without_saving(self):
        for case in self.cases():
            lang, title, definition, followup, yes, no, body, html = case
            with self.subTest(lang=lang):
                graph, entity = self.setup_case(case)
                baseline = deepcopy(graph.entities)
                self.offer(case)
                before = len(self.fx.calls)
                self.assertEqual("NO_PENDING_REQUEST", self.fx.ask(yes, lang, session="other")["inspektor"]["intent"])
                self.assertEqual(before, len(self.fx.calls))
                answer = self.fx.ask(yes, lang)
                self.assertEqual("ENVOY_RECIPE_RESULT", answer["inspektor"]["intent"], answer)
                self.assertEqual("audited", answer["audit_trace"]["verdict"], answer)
                self.assertIn("Ingredients:" if lang == "en" else "Suroviny:", answer["message"])
                self.assertIn("1.", answer["message"])
                self.assertIn(self.fx.records[lang, entity]["canonicalurl"], answer["source_details"])
                self.assertEqual([entity], self.fx.calls[before][1]["titles"])
                self.assertNotIn("explaintext", self.fx.calls[before][1])
                self.assertEqual(before + 1, len(self.fx.calls))
                self.assertEqual("NO_PENDING_REQUEST", self.fx.ask(yes, lang)["inspektor"]["intent"])
                self.assertEqual(before + 1, len(self.fx.calls))
                self.assertEqual(baseline, graph.entities)
                self.assertFalse((self.fx.root / (lang + ".json")).exists())

    def test_no_expiry_replacement_and_policy_denial_never_send_http(self):
        for case in self.cases():
            lang, title, definition, followup, yes, no, body, html = case
            self.setup_case(case)
            self.offer(case)
            self.assertEqual("ENVOY_CANCELLED", self.fx.ask(no, lang)["inspektor"]["intent"])
            self.offer(case)
            with patch("inspektor_general.recipe_envoy.monotonic", return_value=float("inf")):
                self.assertEqual("EXPIRED", self.fx.ask(yes, lang)["status"])
            self.offer(case)
            self.fx.ask(definition, lang)
            self.assertEqual("NO_PENDING_REQUEST", self.fx.ask(yes, lang)["inspektor"]["intent"])
            self.offer(case)
            with patch.object(self.fx.app.envoy_execution_layer.permission, "check_url",
                              return_value={"allowed": False, "decision": "DENY"}):
                self.assertEqual("NOT_FOUND", self.fx.ask(yes, lang)["status"])
        self.assertFalse(self.fx.calls)

    def test_definition_partial_recipe_and_wrong_article_are_not_answers(self):
        for case in self.cases():
            lang, title, definition, followup, yes, no, body, html = case
            graph, entity = self.setup_case(case)
            for extract, actual in (
                (body, title),
                (html.replace("</li><li>", "</li>", 1).replace("</ol>", "", 1), title),
                (html.split("<ol>", 1)[0] + "<ol><li>Boil potatoes.</li></ol>", title),
                (html, "An unrelated dish"),
            ):
                with self.subTest(lang=lang, actual=actual, extract=extract[:35]):
                    self.fx.records[lang, entity] = fixture.page(actual, extract, lang)
                    self.offer(case)
                    answer = self.fx.ask(yes, lang)
                    self.assertEqual("NOT_FOUND", answer["status"], answer)
                    self.assertEqual(["missing_evidence"], answer["audit_trace"]["gaps"])
                    self.assertNotIn(body, answer["message"])
                    self.assertNotIn("1.", answer["message"])
                    self.assertNotIn("recipe_steps", graph.entities[entity].get("attributes", {}))

    def test_tools_and_already_sourced_local_recipe_do_not_prompt_or_call(self):
        case = self.cases()[1]
        graph, entity = self.setup_case(case)
        graph.set_attribute(entity, "recipe_steps", ["Boil the potatoes.", "Let them cool."])
        graph.set_attribute(entity, "recipe_steps_provenance",
                            {"origin":"Fixture", "article_title":"Potato salad", "source_url":"https://example.test/recipe"})
        self.fx.ask(case[2], "en")
        answer = self.fx.ask(case[3], "en")
        self.assertEqual("OK", answer["status"], answer)
        self.assertNotIn("[YES/NO]", answer["message"])
        graph.add_entity("hammer", {"definition":"A hammer is a hand tool."})
        self.fx.ask("What is a hammer?", "en")
        answer = self.fx.ask("How do I prepare it?", "en")
        self.assertEqual("PREPARATION_QUESTION", answer["inspektor"]["intent"], answer)
        self.assertFalse(self.fx.calls)
