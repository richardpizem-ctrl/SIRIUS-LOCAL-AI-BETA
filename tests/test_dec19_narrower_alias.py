"""Legacy graph aliases can offer a specific label without equating topics."""
import unittest

import test_envoy_definitions as fixture


class NarrowerAliasTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)

    def test_generic_crocodile_suggests_specific_entry_without_answering_it(self):
        for lang, generic, aliases, specific, quote, explicit, clarify, definition in (
            ("sk", "krokodíl", ("krokodil", "krokodili"), "krokodíl morský",
             "Čo je {}?", "Čo je krokodíl morský?", "Myslím krokodíl morský",
             "Krokodíl morský je veľký plaz."),
            ("en", "crocodile", ("crocodile", "crocodiles"), "saltwater crocodile",
             "What is {}?", "What is a saltwater crocodile?", "I mean saltwater crocodile",
             "A saltwater crocodile is a large reptile."),
        ):
            with self.subTest(lang=lang):
                graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
                graph.add_entity(specific, {"zhrnutie": {"text": definition, "origin": "fixture", "source_url": "https://example.invalid/fixture"}, "summary": definition})
                for alias in aliases:
                    graph.add_entity(alias, {"type": "alias"})
                    graph.add_relation(alias, "alias", specific)
                for term in (aliases[1], generic):
                    result = self.fx.ask(quote.format(term), lang)
                    self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
                    self.assertEqual([term, specific], result.get("candidates"), result)
                    self.assertEqual([], result["evidence"], result)
                    self.assertIn("alias_topic_mismatch", result["audit_trace"]["gaps"], result)
                    self.assertNotIn(definition, result["message"])
                    self.assertFalse(self.fx.calls)
                picked = self.fx.ask(clarify, lang)
                self.assertEqual("OK", picked["status"], picked)
                self.assertIn(definition, picked["message"])
                exact = self.fx.ask(explicit, lang)
                self.assertEqual("OK", exact["status"], exact)
                self.assertIn(definition, exact["message"])
                self.assertFalse(self.fx.calls)

    def test_tracked_slovak_legacy_graph_offers_exact_species_but_not_its_facts(self):
        from pathlib import Path
        from runtime5.kg_export_import_5 import KGExportImport5

        tracked = Path(__file__).resolve().parents[1] / "autosave_kg.json"
        graph = self.fx.app.kg_sk
        KGExportImport5(graph).import_from_file(str(tracked))
        before = len(graph.relations)
        answer = self.fx.ask("Čo je krokodíl?")
        self.assertEqual(["krokodíl", "krokodíl morský"], answer.get("candidates"), answer)
        self.assertEqual("NEEDS_CLARIFICATION", answer["status"], answer)
        self.assertEqual([], answer["evidence"], answer)
        self.assertEqual(before, len(graph.relations))
        self.assertFalse(self.fx.calls)

    def test_unrelated_alias_does_not_suggest_irrelevant_candidate(self):
        graph = self.fx.app.kg_sk
        graph.add_entity("kvetináč", {"type": "alias"})
        graph.add_entity("kvetnica (poprad)", {"zhrnutie": "Kvetnica je časť Popradu."})
        graph.add_relation("kvetináč", "alias", "kvetnica (poprad)")
        result = self.fx.ask("Čo je kvetináč?")
        self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
        self.assertNotIn("candidates", result)
        self.assertFalse(self.fx.calls)
