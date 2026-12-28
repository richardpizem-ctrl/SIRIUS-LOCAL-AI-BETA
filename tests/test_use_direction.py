from unittest import TestCase
from unittest.mock import patch

import test_envoy_definitions as fixtures


class UseDirectionTests(TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask
    cases = (
        ("sk", "p\u00e1ka", "lis", "klie\u0161te", "pou\u017e\u00edva", "Ktor\u00fd stroj pou\u017e\u00edva p\u00e1ku?",
         "Pou\u017e\u00edva lis p\u00e1ku?", "Pou\u017e\u00edva stol\u00edk p\u00e1ku?"),
        ("en", "lever", "press", "pliers", "uses", "Which machine uses a lever?",
         "Does the press use a lever?", "Does a table use a lever?"),
    )

    def test_inverse_lookup_and_claim_use_only_explicit_correctly_directed_edges(self):
        for lang, tool, first, second, relation, which, polar, unknown in self.cases:
            with self.subTest(lang=lang):
                graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                graph.add_relation(first, relation, tool)
                graph.add_relation(second, relation, tool)
                # Both factual routes now require provenance. A discovery
                # candidate may remain stored, but is not an audited claim.
                graph.find_relation(first, relation, tool)["origin"] = "user"
                graph.add_relation(tool, relation, "force")
                graph.add_relation("fixture", "related to", tool)
                with patch.object(self.app, "_process_legacy", side_effect=AssertionError("unexpected legacy")):
                    inverse = self.ask(which, lang)
                    self.assertEqual("OK", inverse["status"], inverse)
                    claims = inverse["audit_trace"]["claims"]
                    self.assertEqual({first}, {c["subject"] for c in claims})
                    self.assertEqual({tool}, {c["value"] for c in claims})
                    # The exact same edge becomes usable only with provenance.
                    graph.find_relation(second, relation, tool)["source_url"] = "https://example.invalid/inverse"
                    proved = self.ask(which, lang)
                    self.assertEqual({first, second}, {c["subject"] for c in proved["audit_trace"]["claims"]})
                    single = self.ask(polar, lang)
                    self.assertEqual("OK", single["status"], single)
                    self.assertEqual([first], [c["subject"] for c in single["audit_trace"]["claims"]])
                    missing = self.ask(unknown, lang)
                    self.assertEqual("NEEDS_CLARIFICATION", missing["status"], missing)
                    self.assertNotIn("Envoy", missing["message"])
        self.assertEqual([], self.calls)

    def test_unknown_use_relations_never_call_envoy_or_assert_no(self):
        for lang, tool, first, _, _, which, polar, _ in self.cases:
            graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
            graph.set_attribute(first, "definition", "Existing local record.")
            graph.set_attribute(tool, "definition", "Existing local record.")
            for q in (which, polar):
                r = self.ask(q, lang)
                self.assertTrue(r["knowledge_gap"], r)
                self.assertEqual("gap", r["audit_trace"]["verdict"])
                if q==polar:
                    self.assertIn("Use Envoy" if lang=="en" else "Použi Envoy", r["message"])
                    self.assertNotIn("[YES/NO]", r["message"])
                    self.assertNotIn("[ÁNO/NIE]", r["message"])
                else:
                    self.assertNotIn("Envoy", r["message"])
        self.assertEqual([], self.calls)

    def test_slovak_messages_have_correct_diacritics(self):
        for name in ("p\u00e1ka", "lis"):
            self.app.kg_sk.set_attribute(name, "definition", "Existing local record.")
        for query, expected in (
            ("Ktor\u00e9 stroje pou\u017e\u00edvaj\u00fa p\u00e1ku?",
             "V grafe nem\u00e1m \u00fadaj o tom, kto alebo \u010do pou\u017e\u00edva \u201ep\u00e1ka\u201c."),
            ("Pou\u017e\u00edva lis p\u00e1ku?",
             "V grafe nem\u00e1m ulo\u017een\u00fd vz\u0165ah pou\u017eitia medzi pojmami \u201elis\u201c a \u201ep\u00e1ka\u201c."),
            ("Pou\u017e\u00edva mechanick\u00fd stroj p\u00e1ku?",
             "Neviem overi\u0165, \u010di jeden pojem pou\u017e\u00edva druh\u00fd. Spresni oba n\u00e1zvy."),
        ):
            with self.subTest(query=query):
                result = self.ask(query)
                self.assertIn(expected, result["message"])
                for key in ("message", "response", "source_details"):
                    self.assertNotRegex(result[key], r"\\u[0-9a-fA-F]{4}")
                if result.get("audit_trace"):
                    self.assertIn("ch\u00fdba podklad", result["source_details"])
        self.assertEqual([], self.calls)

    def test_extract_exact_sourced_purpose_and_do_not_reuse_whole_definition(self):
        for lang, name, query, sentence, origin, url in (
            ("sk", "p\u00e1ka", "Na \u010do pou\u017e\u00edvame p\u00e1ku?",
             "P\u00e1ka sa vyu\u017e\u00edva naj\u010dastej\u0161ie na zmenu sily.", "Wikip\u00e9dia",
             "https://sk.wikipedia.org/wiki/P%C3%A1ka"),
            ("en", "lever", "What do people use a lever for?",
             "A lever is commonly used to change the force applied.", "Wikipedia",
             "https://en.wikipedia.org/wiki/Lever"),
        ):
            with self.subTest(lang=lang):
                graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                graph.add_relation(name, "pouziva" if lang == "sk" else "uses", "other tool")
                graph.set_attribute(name, "zhrnutie", "Fixture definition only. " + sentence)
                graph.set_attribute(name, "zhrnutie_provenance",
                                    dict(article_title=name.capitalize(), origin=origin, source_url=url))
                result = self.ask(query, lang)
                self.assertEqual("OK", result["status"], result)
                self.assertIn(sentence, result["message"])
                self.assertIn(url, result["source_details"])
                self.assertNotIn("Fixture definition only", result["message"])
                self.assertEqual(["what", "use"], result["audit_trace"]["aspect"])
                graph.get_attributes(name)["zhrnutie_provenance"]["article_title"] = "Incorrect"
                self.assertNotIn(sentence, self.ask(query, lang)["message"])
        self.assertEqual([], self.calls)

    def test_envoy_suggestions_never_rename_or_save_subject(self):
        for lang, term, query, yes, title, expected in (
            ("sk", "mechanick\u00fd stroj", "\u010co je mechanick\u00fd stroj?", "\u00c1NO", "Stroj", "Neoveren\u00e9 n\u00e1vrhy"),
            ("en", "mechanical machine", "What is a mechanical machine?", "YES", "Machine", "Unverified suggestions"),
        ):
            with self.subTest(lang=lang):
                self.results[lang, term] = [title]
                self.results[lang, self.app._strip_accents(term)] = [title]
                self.assertIn("[", self.ask(query, lang)["message"])
                result = self.ask(yes, lang)
                self.assertEqual("NOT_FOUND", result["status"], result)
                self.assertIn(expected, result["message"])
                graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                self.assertFalse(graph.entities)
                self.assertFalse((self.root / (lang + ".json")).exists())
