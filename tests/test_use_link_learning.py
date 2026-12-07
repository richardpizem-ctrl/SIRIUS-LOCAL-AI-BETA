"""Exercise the same input and confirmation boundary used by the panel."""
from copy import deepcopy
from unittest import TestCase

import test_envoy_definitions as fixtures
from runtime5.use_link_learning import parse_use_link


class UseLinkLearningTests(TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask

    cases = (
        ("sk", "páka", "Nožnice používajú páku.", "Kliešte používajú páku.",
         "Ktoré stroje používajú páku?", "Čo využíva páku?", "nožnice", "kliešte",
         "používa", "ÁNO", "NIE", "používateľ"),
        ("en", "lever", "Scissors use a lever.", "A press uses a lever.",
         "Which machines use a lever?", "What uses a lever?", "scissors", "press",
         "uses", "YES", "NO", "user"),
    )

    def graph(self, lang):
        return self.app.kg_sk if lang == "sk" else self.app.kg_en

    def test_confirm_then_query_and_reload_in_each_language(self):
        for lang, target, first, second, q1, q2, s1, s2, rel, yes, no, origin in self.cases:
            with self.subTest(lang=lang):
                graph = self.graph(lang)
                graph.set_attribute(target, "definition", "Existing local record.")
                result = self.ask(first, lang)
                self.assertEqual("pending_confirmation", result["status"], result)
                self.assertIn(f"{s1} — {rel} → {target}", result["message"])
                self.assertNotIn("Envoy", result["message"])
                self.assertFalse((self.root / (lang + ".json")).exists())
                self.assertEqual([], graph.relations)
                self.assertIn(self.ask(yes, lang, session="other")["status"], {"OK", "NO_PENDING_REQUEST"})
                self.assertEqual([], graph.relations)
                self.assertEqual("OK", self.ask(yes, lang)["status"])
                self.assertEqual(origin, graph.find_relation(s1, rel, target)["origin"])
                self.assertEqual("pending_confirmation", self.ask(second, lang)["status"])
                self.assertEqual("OK", self.ask(no, lang)["status"])
                self.assertIsNone(graph.find_relation(s2, rel, target))
                self.assertEqual("pending_confirmation", self.ask(second, lang)["status"])
                self.assertEqual("OK", self.ask(yes, lang)["status"])
                self.assertEqual("OK", self.ask(first, lang)["status"])
                self.assertEqual(2, len(graph.relations))
                self.app = self.runtime()
                for question in (q1, q2):
                    answer = self.ask(question, lang)
                    self.assertEqual("OK", answer["status"], answer)
                    self.assertEqual({s1, s2}, {c["subject"] for c in answer["audit_trace"]["claims"]})
                    self.assertEqual({target}, {c["value"] for c in answer["audit_trace"]["claims"]})
                    self.assertIn(origin, answer["source_details"])
        self.assertEqual([], self.calls)

    def test_accentless_input_uses_existing_canonical_names(self):
        graph = self.graph("sk")
        for topic in ("nožnice", "páka"):
            graph.set_attribute(topic, "definition", "Existing local record.")
        result = self.ask("NOZNICE POUZIVAJU PAKU")
        self.assertEqual("pending_confirmation", result["status"], result)
        self.assertIn("nožnice — používa → páka", result["message"])
        self.assertEqual("OK", self.ask("ÁNO")["status"])
        self.assertIsNotNone(graph.find_relation("nožnice", "používa", "páka"))
        self.assertNotIn("pak", graph.entities)
        self.assertNotIn("paku", graph.entities)
        self.assertEqual([], self.calls)

    def test_unknown_or_wrong_alias_does_not_send_envoy_or_write(self):
        graph = self.graph("sk")
        graph.set_attribute("kvetnica (poprad)", "definition", "Existing local record.")
        graph.add_relation("kvetináč", "alias", "kvetnica (poprad)")
        before = deepcopy((graph.entities, graph.relations))
        for statement in ("Kliešte používajú páku.", "Lis používa kvetináč."):
            result = self.ask(statement)
            self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
            self.assertNotIn("Envoy", result["message"])
            self.ask("ÁNO")
            self.assertEqual(before, (graph.entities, graph.relations))
        self.assertEqual([], self.calls)

    def test_target_identity_is_rechecked_after_proposal(self):
        graph = self.graph("sk")
        graph.set_attribute("páka", "definition", "Existing local record.")
        self.assertEqual("pending_confirmation", self.ask("Lis používa páku.")["status"])
        graph.add_relation("páka", "alias", "kladivo")
        self.assertEqual("NEEDS_CLARIFICATION", self.ask("ÁNO")["status"])
        self.assertEqual(1, len(graph.relations))
        self.assertFalse((self.root / "sk.json").exists())
        self.assertEqual([], self.calls)

    def test_unsupported_statement_shapes_never_parse_as_affirmative_links(self):
        for statement in ("Nožnice používajú páku?", "Ktoré stroje používajú páku",
                          "Používa lis páku", "Nožnice nepoužívajú páku.",
                          "Je pravda že lis používa páku", "Vieš či lis používa páku",
                          "Kliešte možno používajú páku.", "Lis a stroj používajú páku.",
                          "Does the press use a lever", "The press does not use a lever.",
                          "If a press uses a lever", "Please use a lever.", "Use a lever.",
                          "A press might use a lever.", "I use a lever."):
            with self.subTest(statement=statement):
                self.assertIsNone(parse_use_link(statement))

    def test_wrong_interface_does_not_save_or_offer_envoy(self):
        answer = self.ask("Scissors use a lever.", "sk")
        self.assertEqual("NEEDS_CLARIFICATION", answer["status"], answer)
        self.assertIn("EN", answer["message"])
        self.assertNotIn("Envoy", answer["message"])
        self.assertEqual([], self.calls)
