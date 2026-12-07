"""Re-use one canonical local record through approved, sourced alternate names."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_envoy_definitions as fixtures
from inspektor_general.explanation_contract import Request, TopicResolution
from inspektor_general.topic_resolution import check_topic


class DocumentedNameTests(TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask
    accepted = fixtures.EnvoyDefinitions.accepted

    CASES = (
        ("sk", "Chemický dej", "Čo je chemický dej?", "chemická premena", "Čo je chemická premena?",
         "Chemický dej mení zloženie alebo štruktúru látok.", "zskomnam.sk"),
        ("en", "Acetic acid", "What is acetic acid?", "ethanoic acid", "What is ethanoic acid?",
         "Acetic acid is an organic acid.", "pubchem.ncbi.nlm.nih.gov"),
    )

    def test_confirmed_canonical_definition_then_offline_restart_in_both_languages(self):
        for lang, title, direct, alias, question, excerpt, authority in self.CASES:
            with self.subTest(lang=lang):
                self.records[lang, title.lower()] = page = fixtures.page(title, excerpt, lang)
                imported = self.accepted(direct, lang)
                self.assertIn(page["canonicalurl"], imported["source_details"])
                total = len(self.calls)
                self.app = self.runtime()
                graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                before = deepcopy(graph.entities), deepcopy(graph.relations)
                with patch("runtime5.envoy_execution_layer_5.requests.get", side_effect=AssertionError("offline")):
                    direct_answer = self.ask(direct, lang)
                    for text in (alias, question, question.upper()):
                        answer = self.ask(text, lang)
                        trace = answer["audit_trace"]
                        self.assertEqual("audited", trace["verdict"], answer)
                        self.assertEqual(title.lower(), answer["entity"])
                        self.assertEqual("alias", trace["resolution_type"])
                        self.assertEqual(alias, trace["requested_term"].casefold())
                        self.assertIn(authority, trace["name_evidence"]["source_url"])
                        self.assertEqual(direct_answer["evidence"], answer["evidence"])
                        self.assertIn(page["canonicalurl"], answer["source_details"])
                        self.assertIn(authority, answer["source_details"])
                self.assertEqual(total, len(self.calls))
                self.assertNotIn(alias, graph.entities)
                self.assertEqual(before, (graph.entities, graph.relations))

    def test_documented_name_on_a_typed_question(self):
        graph = self.app.kg_en
        graph.set_attribute("acetic acid", "use", {"text": "Food acidity regulation.",
                                                 "source_url": "https://example.invalid/local-fact"})
        answer = self.ask("What is ethanoic acid used for?", "en")
        self.assertEqual(["what", "use"], answer["audit_trace"]["aspect"])
        self.assertIn("Food acidity regulation", answer["message"])
        self.assertIn("pubchem.ncbi.nlm.nih.gov", answer["source_details"])
        self.assertIn("https://example.invalid/local-fact", answer["source_details"])
        self.assertEqual([], self.calls)

    def test_absence_and_scope_do_not_invent_or_send_a_synonym(self):
        absent = self.ask("Čo je chemická premena?")
        self.assertEqual("NOT_FOUND", absent["status"])
        self.assertIn("chemický dej", absent["message"])
        self.assertNotIn("Envoy", absent["message"])
        self.assertEqual([], self.calls)
        graph = self.app.kg_sk
        graph.set_attribute("chemický dej", "definition", "Chemical change.")
        phase = self.ask("Čo je fázová premena?")
        self.assertNotEqual("chemický dej", phase.get("entity"))
        self.assertNotIn("Chemical change", phase["message"])
        operation = self.ask("Ako funguje chemická premena?")
        self.assertNotEqual("chemický dej", operation.get("entity"))
        self.assertNotIn("Chemical change", operation["message"])
        self.assertEqual([], self.calls)

    def test_existing_topic_or_conflicting_alias_blocks_reviewed_route(self):
        graph = self.app.kg_sk
        graph.set_attribute("chemický dej", "definition", "Canonical definition.")
        graph.set_attribute("fázová premena", "definition", "Unrelated definition.")
        graph.set_attribute("chemická premena", "definition", "Separate local definition.")
        self.assertEqual("AMBIGUOUS", self.ask("Čo je chemická premena?")["status"])
        del graph.entities["chemická premena"]
        graph.add_entity("chemická premena", {"type": "alias"})
        graph.add_relation("chemická premena", "alias", "fázová premena")
        self.assertEqual("AMBIGUOUS", self.ask("Čo je chemická premena?")["status"])
        self.assertEqual([], self.calls)

    def test_auditor_rejects_forged_target_language_and_aspect(self):
        resolution = TopicResolution("chemická premena", "chemický dej", "alias", "documented_name")
        self.assertIsNone(check_topic(Request("SK", "chemický dej", ("what", "definition"), resolution)))
        self.assertEqual("alias_topic_mismatch", check_topic(Request("EN", "chemický dej", ("what", "definition"), resolution)))
        self.assertEqual("alias_topic_mismatch", check_topic(Request("SK", "chemický dej", ("what", "use"), resolution)))
        forged = TopicResolution("kvetináč", "kvetnica (poprad)", "alias", "documented_name")
        self.assertEqual("alias_topic_mismatch", check_topic(Request("SK", "kvetnica (poprad)", ("what", "definition"), forged)))
