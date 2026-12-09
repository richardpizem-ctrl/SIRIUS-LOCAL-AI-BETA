import unittest
from unittest.mock import patch

import test_envoy_definitions as fixture


class ComparisonProfileTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def test_snow_and_ice_bilingual_reversed_and_without_diacritics(self):
        for lang, query, common, difference in (
            ("sk", "Aký je rozdiel medzi snehom a ľadom?", "Spoločné:", "Rozdiel:"),
            ("sk", "CIM SA LISI LAD OD SNEHU?", "Spoločné:", "Rozdiel:"),
            ("en", "What’s the difference between snow and ice?", "In common:", "Difference:"),
            ("en", "How does ice differ from snow?", "In common:", "Difference:"),
        ):
            with self.subTest(query=query):
                result = self.fx.ask(query, lang)
                self.assertEqual("OK", result["status"], result)
                self.assertEqual("LOCAL_COMPARISON", result["inspektor"]["intent"])
                self.assertEqual(3, len(result["message"].splitlines()))
                self.assertIn(common, result["message"])
                self.assertIn(difference, result["message"])
                self.assertIn("ice crystals" if lang == "en" else "kryštáliky ľadu", result["message"])
                self.assertIn("https://nsidc.org/learn/parts-cryosphere/snow", result["source_details"])
                self.assertIn("https://www.usgs.gov/water-science-school/science/water-density",
                              result["source_details"])
                self.assertEqual([2, 2], [len(row["audit_trace"]["claims"]) for row in result["comparison_audit"]])
        self.assertFalse(self.fx.calls)

    def test_old_envoy_definition_is_not_rewritten_or_used_for_comparison(self):
        graph = self.fx.app.kg_sk
        graph.add_entity("sneh", {"zhrnutie": "Sneh. Lavína nie je odpoveď na porovnanie.",
                                 "stav": "obohatené_cez_envoy"})
        before = repr(graph.entities["sneh"])
        answer = self.fx.ask("Aký je rozdiel medzi snehom a ľadom?")
        self.assertNotIn("Lavína", answer["message"])
        self.assertNotIn("Lavína", answer["source_details"])
        self.assertNotIn("wikipedia.org", answer["source_details"])
        self.assertEqual(before, repr(graph.entities["sneh"]))
        self.assertFalse(self.fx.calls)

    def test_reuses_profiles_for_different_pairs_and_separate_source_domains(self):
        for lang, query, shared in (
            ("en", "Difference between liquid water and snow?", "Both concepts concern water"),
            ("sk", "Aký je rozdiel medzi vzduchom a zemskou atmosférou?", "plynov v okolí Zeme"),
            ("en", "What's the difference between air and Earth's atmosphere?", "gases around Earth"),
        ):
            with self.subTest(query=query):
                result = self.fx.ask(query, lang)
                self.assertIn(shared, result["message"], result)
        result = self.fx.ask("Difference between snow and air?", "en")
        self.assertNotIn("In common:", result["message"])
        self.assertFalse(self.fx.calls)

    def test_denied_premise_blocks_comparison_summary(self):
        from inspektor_general.auditor import read_anti_graph
        from inspektor_general.explanation_contract import assertion
        denial = assertion("EN", "snow", "comparison_common",
                           "The ice crystals in snow are made of water.")
        with patch("inspektor_general.auditor.read_anti_graph",
                   side_effect=lambda path: read_anti_graph(path) | {denial}):
            result = self.fx.ask("Difference between snow and ice?", "en")
        self.assertNotIn("In common:", result["message"])
        self.assertNotIn("https://nsidc.org/learn/parts-cryosphere/snow", result["source_details"])
        self.assertFalse(self.fx.calls)
