from unittest import TestCase
from unittest.mock import patch

import test_envoy_definitions as fixtures


class QualifiedTitleTests(TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask

    def seed(self):
        for graph, name, definition in (
            (self.app.kg_sk, "kvetnica (poprad)", "Kvetnica je lokalita pri Poprade."),
            (self.app.kg_sk, "kvetnica (rastlina)", "Tento testovac\u00ed pojem je rastlina."),
            (self.app.kg_sk, "zliatina (\u0161tandard)", "Referen\u010dn\u00e1 zliatina."),
            (self.app.kg_en, "mercury (planet)", "Mercury is a planet."),
            (self.app.kg_en, "mercury (element)", "Mercury is a metal."),
        ):
            graph.set_attribute(name, "definition", definition)

    def test_exact_qualified_names_keep_both_parentheses(self):
        self.seed()
        for lang, query, entity in (
            ("sk", "\u010co je Kvetnica (Poprad)?", "kvetnica (poprad)"),
            ("sk", "\u010co je zliatina (\u0161tandard)?", "zliatina (\u0161tandard)"),
            ("en", "What is Mercury (planet)?", "mercury (planet)"),
            ("en", 'What is "Mercury (element)"?', "mercury (element)"),
        ):
            with self.subTest(query=query):
                result = self.ask(query, lang)
                self.assertEqual("OK", result["status"], result)
                self.assertEqual(entity, result["entity"])
                self.assertEqual("audited", result["audit_trace"]["verdict"])
                self.assertNotIn("input_repair", result)
        self.assertEqual([], self.calls)

    def test_one_missing_closer_requires_unique_proven_local_title(self):
        self.seed()
        for lang, query, entity in (
            ("sk", "\u010co je Kvetnica (Poprad?", "kvetnica (poprad)"),
            ("en", "What is Mercury (element?", "mercury (element)"),
        ):
            with self.subTest(query=query):
                result = self.ask(query, lang)
                self.assertEqual("OK", result["status"], result)
                self.assertEqual(entity, result["entity"])
                self.assertEqual(entity, result["input_repair"]["resolved_topic"])
        self.assertEqual([], self.calls)

    def test_stem_requests_clarification_without_guessing(self):
        self.seed()
        for lang, query, candidates in (
            ("sk", "\u010co je Kvetnica?", ["kvetnica (poprad)", "kvetnica (rastlina)"]),
            ("en", "What is Mercury?", ["mercury (element)", "mercury (planet)"]),
        ):
            with self.subTest(query=query):
                result = self.ask(query, lang)
                self.assertEqual("AMBIGUOUS", result["status"], result)
                self.assertEqual(candidates, result["candidates"])
        self.assertEqual([], self.calls)

    def test_malformed_unknown_and_wrong_alias_do_not_fall_back(self):
        self.seed()
        self.app.kg_en.add_relation("mercury (liquid)", "alias", "mercury (planet)")
        for lang, query in (
            ("sk", "\u010co je Kvetnica (Nitra?"),
            ("sk", "\u010co je Kvetnica (Poprad))?"),
            ("en", "What is Mercury (gas?"),
            ("en", "What is Mercury (liquid?"),
            ("en", "What is Mercury (liquid)?"),
        ):
            with self.subTest(query=query), patch.object(
                    self.app, "_process_legacy", side_effect=AssertionError("legacy must not run")):
                result = self.ask(query, lang)
                self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
        self.assertEqual([], self.calls)

    def test_ordinary_unknown_definition_retains_envoy_confirmation(self):
        self.seed()
        result = self.ask("What is an unknown everyday object?", "en")
        self.assertIn("[YES/NO]", result["message"])
        self.assertEqual([], self.calls)
