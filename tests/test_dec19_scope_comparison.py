"""Regression: present a scope contrast only when a typed, sourced edge exists."""
from copy import deepcopy
import unittest

from inspektor_general.comparison_profiles import SCOPE_PART, comparison_view
from runtime5.TECHNIC import _attributes
import test_envoy_definitions as fixture


class ScopedComparisonTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def test_scoped_magnetism_comparison_bilingual_and_reversed(self):
        for lang, query, expected in (
            ("sk", "Aký je rozdiel medzi magnetizmom a elektromagnetizmom?", "Rozdiel v rozsahu"),
            ("sk", "Čím sa líši elektromagnetizmus od magnetizmu?", "Rozdiel v rozsahu"),
            ("en", "What is the difference between magnetism and electromagnetism?", "Difference in scope"),
            ("en", "How does electromagnetism differ from magnetism?", "Difference in scope"),
        ):
            with self.subTest(query=query):
                answer = self.fx.ask(query, lang)
                self.assertIn(expected, answer["message"], answer)
                details = answer["source_details"]
                self.assertIn("22-section-summary", details)
                self.assertIn("20-1-magnetic-fields-field-lines-and-force", details)
                self.assertEqual(3, len(answer["comparison_audit"]))
        self.assertFalse(self.fx.calls)

    def test_uses_existing_envoy_definition_without_citations_reconstructed(self):
        graph = self.fx.app.kg_sk
        definition = "Elektromagnetizmus opisuje spoločné zákonitosti elektrických a magnetických javov."
        existing = {
            "stav": "obohatené_cez_envoy",
            "zhrnutie": definition,
            "zhrnutie_provenance": {
                "origin": "Envoy fixture", "article_title": "Elektromagnetizmus",
                "source_url": "https://example.org/stored-electromagnetism",
            },
        }
        graph.add_entity("elektromagnetizmus", existing)
        before = deepcopy(graph.entities["elektromagnetizmus"])
        result = self.fx.ask("Aký je rozdiel medzi magnetizmom a elektromagnetizmom?")
        self.assertIn("Rozdiel v rozsahu", result["message"])
        self.assertIn(definition, result["message"])
        self.assertIn("https://example.org/stored-electromagnetism", result["source_details"])
        self.assertEqual(before, graph.entities["elektromagnetizmus"])
        self.assertFalse(self.fx.calls)

    def test_unrelated_pair_can_use_typed_scope_without_a_new_rule(self):
        for lang, a, b, q in (
            ("sk", "akustika", "fyzika", "Aký je rozdiel medzi akustikou a fyzikou?"),
            ("en", "acoustics", "physics", "What is the difference between acoustics and physics?"),
        ):
            with self.subTest(lang=lang):
                graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
                for name, source in ((a, "acoustics"), (b, "physics")):
                    graph.add_entity(name, {"definition": {"text": name + " supporting definition.",
                                                            "origin": "Fixture", "source_url": f"https://example.org/{source}"}})
                edge = {"source": a, "target": b, "relation": SCOPE_PART, "origin": "Fixture",
                        "source_url": "https://example.org/scope"}
                graph.relations.append(edge)
                accepted = self.fx.ask(q, lang)
                self.assertEqual(3, len(accepted["comparison_audit"]), accepted)
                self.assertIn("https://example.org/scope", accepted["source_details"])
                opposing = {**edge, "source": b, "target": a}
                graph.relations.append(opposing)
                conflict = self.fx.ask(q, lang, session="conflict")
                self.assertEqual(2, len(conflict["comparison_audit"]), conflict)
                graph.relations.remove(opposing)
                graph.relations.remove(edge)
                rejected = self.fx.ask(q, lang, session="other")
                self.assertEqual(2, len(rejected["comparison_audit"]), rejected)
                self.assertIn("https://example.org/acoustics", rejected["source_details"])
                self.assertIn("https://example.org/physics", rejected["source_details"])
                self.assertNotIn("https://example.org/scope", rejected["source_details"])
        self.assertFalse(self.fx.calls)

    def test_accent_duplicate_does_not_discard_definition_or_relationship(self):
        graph = self.fx.app.kg_sk
        graph.add_entity("chemia", {"nazov": "Chémia", "zhrnutie": {"text": "Chémia skúma látky.",
                                                "origin": "Fixture", "source_url": "https://example.org/chemistry"}})
        graph.add_entity("chémia", {"nazov": "Chémia"})
        graph.add_entity("fyzika", {"definition": {"text": "Fyzika skúma prírodné javy.",
                                                  "origin": "Fixture", "source_url": "https://example.org/physics"}})
        edge = {"source": "chémia", "relation": "má vzťah", "target": "fyzika"}
        graph.relations.append(edge)
        view = comparison_view(graph, "SK")
        self.assertNotIn("chemia", view.entities)
        self.assertIn(edge, view.relations)
        self.assertIn("zhrnutie", _attributes(view.entities["chémia"]))
        answer = self.fx.ask("Aký je rozdiel medzi chémiou a fyzikou?")
        self.assertIn("Chémia sa sústreďuje na zloženie", answer["message"])
        self.assertNotIn("Nejednoznačný", answer["message"])
        self.assertIn("https://openstax.org/books/chemistry-2e/pages/1-1-chemistry-in-context", answer["source_details"])
        self.assertIn("chemia", graph.entities)
        self.assertIn(edge, graph.relations)
        self.assertFalse(self.fx.calls)

    def test_conflicting_accented_spelling_preserves_both_records(self):
        graph = self.fx.app.kg_sk
        graph.add_entity("salka", {"definition": "Obec."})
        graph.add_entity("šálka", {"definition": "Nádoba."})
        view = comparison_view(graph, "SK")
        self.assertIn("salka", view.entities)
        self.assertIn("šálka", view.entities)
        graph.add_entity("sud", {"definition": "Nádoba."})
        graph.add_entity("súd", {})
        view = comparison_view(graph, "SK")
        self.assertIn("sud", view.entities)
        self.assertIn("súd", view.entities)

    def test_scientific_disciplines_share_matter_but_differ_in_scope(self):
        for lang, query, contrast in (
            ("sk", "Aky je rozdiel medzi chemiou a fyzikou?", "premeny"),
            ("en", "What is the difference between physics and chemistry?", "chemical transformations"),
        ):
            with self.subTest(lang=lang):
                answer = self.fx.ask(query, lang)
                self.assertEqual("OK", answer["status"], answer)
                self.assertIn(contrast, answer["message"])
                self.assertIn("chemistry-2e/", answer["source_details"])
                self.assertIn("physics/pages/1-section-summary", answer["source_details"])
        self.assertFalse(self.fx.calls)
