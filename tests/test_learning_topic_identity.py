"""Regression tests for the topic identity used by interactive learning."""
from copy import deepcopy
from unittest import TestCase

import test_envoy_definitions as fixtures


class LearningIdentityTests(TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask

    CASES = (
        ("sk", "kvetináč", "kvetnica (poprad)", "Kvetináč je nádoba na pestovanie rastlín.", "ÁNO", "Čo je kvetináč?", "Myslím kvetináč, nádobu na pestovanie rastlín."),
        ("sk", "šálka", "salka", "Šálka je nádoba na čaj.", "ÁNO", "Čo je šálka?", "Myslím šálka, nádoba na čaj."),
        ("sk", "sánky", "sánka", "Sánky sú vozidlo na sneh.", "ÁNO", "Čo sú sánky?", "Myslím sánky, vozidlo na sneh."),
        ("en", "flowerpot", "flower garden", "Flowerpot is a container for plants.", "YES", "What is a flowerpot?", "I mean flowerpot, a container for plants."),
    )

    def graph(self, lang):
        return self.app.kg_en if lang == "en" else self.app.kg_sk

    def test_bad_alias_never_reaches_proposal_or_write(self):
        for lang, source, wrong, declaration, yes, _, _ in self.CASES:
            with self.subTest(source=source):
                graph = self.graph(lang)
                graph.add_relation(source, "alias", wrong)
                before = deepcopy((graph.entities, graph.relations))
                result = self.ask(declaration, lang)
                self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
                self.assertEqual("alias_topic_mismatch", result["resolution_reason"])
                self.assertIn(self.ask(yes, lang)["status"], {"OK", "NO_PENDING_REQUEST"})
                self.assertEqual(before, (graph.entities, graph.relations))
                self.assertFalse((self.root / (lang + ".json")).exists())
        self.assertEqual([], self.calls)

    def test_clarification_is_read_only_without_envoy(self):
        for lang, source, wrong, _, yes, question, follow in (self.CASES[0], self.CASES[-1]):
            with self.subTest(source=source):
                graph = self.graph(lang)
                graph.add_relation(source, "alias", wrong)
                before = deepcopy((graph.entities, graph.relations))
                self.assertEqual("NEEDS_CLARIFICATION", self.ask(question, lang)["status"])
                result = self.ask(follow, lang)
                self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
                self.assertIn(source, result["message"])
                self.assertNotIn("Envoy", result["message"])
                self.assertIn(self.ask(yes, lang)["status"], {"OK", "NO_PENDING_REQUEST"})
                self.assertEqual(before, (graph.entities, graph.relations))
                self.assertFalse((self.root / (lang + ".json")).exists())
        self.assertEqual([], self.calls)

    def test_identity_change_between_proposal_and_confirmation_blocks_write(self):
        for lang, source, wrong, declaration, yes, _, _ in (self.CASES[0], self.CASES[-1]):
            with self.subTest(source=source):
                graph = self.graph(lang)
                self.assertEqual("pending_confirmation", self.ask(declaration, lang)["status"])
                graph.add_relation(source, "alias", wrong)
                before = deepcopy((graph.entities, graph.relations))
                self.assertEqual("NEEDS_CLARIFICATION", self.ask(yes, lang)["status"])
                self.assertFalse((self.root / (lang + ".json")).exists())
                self.assertEqual(before, (graph.entities, graph.relations))
        self.assertEqual([], self.calls)

    def test_safe_declaration_still_saves_with_consent_and_survives_restart(self):
        for lang, source, _, declaration, yes, _, _ in (self.CASES[0], self.CASES[-1]):
            with self.subTest(source=source):
                graph = self.graph(lang)
                self.assertEqual("pending_confirmation", self.ask(declaration, lang)["status"])
                self.assertEqual([], graph.relations)
                self.assertIn(self.ask(yes, lang, session="other")["status"], {"OK", "NO_PENDING_REQUEST"})
                self.assertEqual("OK", self.ask(yes, lang)["status"])
                self.assertEqual([source], [row["source"] for row in graph.relations])
                self.app = self.runtime()
                self.assertEqual([source], [row["source"] for row in self.graph(lang).relations])
        self.assertEqual([], self.calls)

    def test_conflicting_multiple_targets_and_accentless_redirect_are_rejected(self):
        graph = self.graph("sk")
        graph.add_relation("kvetináč", "alias", "kvetnica (poprad)")
        graph.add_relation("kvetináč", "alias", "váza")
        self.assertEqual("NEEDS_CLARIFICATION", self.ask("Kvetinac je nádoba na kvety.")["status"])
        self.assertIn(self.ask("ÁNO")["status"], {"OK", "NO_PENDING_REQUEST"})
        self.assertEqual(2, len(graph.relations))
        self.assertEqual([], self.calls)

    def test_usage_declarations_also_respect_the_binding(self):
        for lang, source, wrong, sentence, yes in (
            ("sk", "kvetináč", "kvetnica (poprad)", "Človek používa kvetináč na pestovanie rastlín.", "ÁNO"),
            ("en", "flowerpot", "flower garden", "Humans use flowerpot for gardening.", "YES"),
        ):
            graph = self.graph(lang)
            graph.add_relation(source, "alias", wrong)
            self.assertEqual("NEEDS_CLARIFICATION", self.ask(sentence, lang)["status"])
            self.assertIn(self.ask(yes, lang)["status"], {"OK", "NO_PENDING_REQUEST"})
            self.assertEqual(1, len(graph.relations))
        self.assertEqual([], self.calls)
