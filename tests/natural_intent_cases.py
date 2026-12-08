import unittest

import test_envoy_definitions as fixture


class NaturalIntentTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def test_self_description_and_language_bilingual(self):
        for lang, query, expected in (
            ("sk", "Ovládaš slovenčinu?", "language"),
            ("sk", "OVLADAS ANGLICTINU", "language"),
            ("sk", "Ovládaš?", "abilities"),
            ("sk", "Čo je tvojou úlohou?", "abilities"),
            ("sk", "Aká je tvoja úloha?", "abilities"),
            ("en", "What is your role?", "abilities"),
            ("en", "Do you speak English?", "language"),
        ):
            with self.subTest(query=query):
                result = self.fx.ask(query, lang)
                self.assertEqual(expected, result.get("self_topic"), result)
                self.assertEqual("SELF_DESCRIPTION", result["inspektor"]["intent"])
        self.assertFalse(self.fx.calls)

    def test_water_and_ice_bilingual_and_inflected(self):
        for lang, query in (
            ("sk", "Aký je rozdiel medzi vodou a ľadom?"),
            ("sk", "ROZDIEL MEDZ VODA A LAD"),
            ("sk", "Čím sa líši ľad od vody?"),
            ("en", "What's the difference between liquid water and ice?"),
            ("en", "How does ice differ from water?"),
        ):
            with self.subTest(query=query):
                answer = self.fx.ask(query, lang)
                self.assertEqual("LOCAL_COMPARISON", answer["inspektor"]["intent"], answer)
                self.assertEqual("OK", answer["status"], answer)
                self.assertIn("H₂O", answer["message"])
                self.assertIn("USGS", answer["source_details"])
                self.assertIn("https://www.usgs.gov/water-science-school/science/water-density",
                              answer["source_details"])
        self.assertFalse(self.fx.calls)

    def test_comparison_generalizes_and_clears_previous_web_approval(self):
        for lang, missing, query, yes in (
            ("sk", "Čo je kyselina?", "Aký je rozdiel medzi pákou a rotačným strojom?", "ÁNO"),
            ("en", "What is frost?", "Difference between a lever and a mystery machine?", "YES"),
        ):
            with self.subTest(lang=lang):
                graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
                name = "páka" if lang == "sk" else "lever"
                graph.add_entity(name, {"definition": "known description"})
                self.fx.ask(missing, lang)
                result = self.fx.ask(query, lang)
                self.assertEqual("PARTIAL", result["status"], result)
                self.assertIn("known description", result["message"])
                self.fx.ask(yes, lang)
        self.assertFalse(self.fx.calls)

    def test_incomplete_or_multiple_comparison_does_not_schedule_envoy(self):
        for lang, query, yes in (
            ("sk", "Aký je rozdiel medzi vodou?", "ÁNO"),
            ("en", "Difference between water and ice and salt?", "YES"),
        ):
            result = self.fx.ask(query, lang)
            self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
            self.fx.ask(yes, lang)
        self.assertFalse(self.fx.calls)

    def test_missing_definition_retains_explicit_envoy_approval(self):
        for lang, query, title, no in (
            ("sk", "Čo je kyselina?", "Kyselina", "NIE"),
            ("en", "What is an acid?", "Acid", "NO"),
        ):
            self.fx.records[lang, title.lower()] = fixture.page(title, f"{title} is a fixture chemical.", lang)
            asked = self.fx.ask(query, lang)
            self.assertIn("[YES/NO]" if lang == "en" else "[ÁNO/NIE]", asked["message"])
            self.assertFalse(self.fx.calls)
            self.fx.ask(no, lang)
            self.assertFalse(self.fx.calls)

    def test_comparison_does_not_follow_unrelated_alias(self):
        graph = self.fx.app.kg_sk
        graph.add_entity("kvetnica (poprad)", {"definition": "wrong municipality"})
        graph.add_relation("kvetináč", "alias", "kvetnica (poprad)")
        result = self.fx.ask("Aký je rozdiel medzi kvetináčom a vodou?", "sk")
        self.assertNotIn("wrong municipality", result["message"])
        self.assertFalse(self.fx.calls)
