
import unittest

import test_envoy_definitions as fixture


class IdentityRoutingTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()

    def test_exact_name_questions_use_existing_local_profile(self):
        for language, query in (
            ("sk", "AKO SA VOL\u00c1\u0160?"),
            ("sk", "Ako sa volas?"),
            ("sk", "Jak sa vol\u00e1\u0161?"),
            ("sk", "Ak\u00e9 je tvoje meno?"),
            ("sk", "SIRIUS, ako sa vol\u00e1\u0161?"),
            ("sk", "Kto si?"),
            ("en", "What is your name?"),
            ("en", "What\u2019s your name?"),
            ("en", "What is SIRIUS\u2019s name?"),
            ("en", "What are you called?"),
            ("en", "Who is SIRIUS?"),
        ):
            with self.subTest(query=query):
                answer = self.fx.ask(query, language)
                self.assertEqual("SELF_DESCRIPTION", answer["inspektor"]["intent"], answer)
                self.assertIn("SIRIUS LOCAL AI BETA", answer["message"], answer)
        self.assertFalse(self.fx.calls)
        self.assertFalse((self.fx.root / "sk.json").exists())
        self.assertFalse((self.fx.root / "en.json").exists())

    def test_role_still_uses_profile_but_third_person_and_procedures_do_not(self):
        role = self.fx.ask("\u010co je tvojou \u00falohou?")
        self.assertEqual("SELF_DESCRIPTION", role["inspektor"]["intent"], role)
        for language, query in (
            ("sk", "Ako sa vol\u00e1 hlavn\u00e9 mesto Slovenska?"),
            ("sk", "Ako sa vyr\u00e1ba sklo?"),
            ("en", "What is the capital of Slovakia called?"),
            ("en", "How is glass made?"),
        ):
            with self.subTest(query=query):
                answer = self.fx.ask(query, language)
                self.assertNotEqual("SELF_DESCRIPTION", answer["inspektor"]["intent"], answer)
        self.assertFalse(self.fx.calls)
