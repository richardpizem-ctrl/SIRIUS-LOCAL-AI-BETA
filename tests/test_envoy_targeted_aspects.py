"""One exact approval, one typed lookup, no inferred sources."""
from copy import deepcopy
from unittest.mock import patch
from unittest import TestCase

import test_envoy_definitions as fixtures
from test_envoy_definitions import page


class TargetedEnvoyTests(TestCase):
    # Reuse the isolated live RuntimeCore and deterministic MediaWiki fake,
    # without inheriting the definition tests a second time.
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask
    accepted = fixtures.EnvoyDefinitions.accepted

    CASES = (
        ("sk", "gyroskop", "Na čo sa používa gyroskop?", "Na čo slúži gyroskop?",
         "Ako funguje gyroskop?", "Gyroskop sa používa na stabilizáciu obrazu."),
        ("en", "gyroscope", "What is a gyroscope used for?", "What purpose does a gyroscope serve?",
         "How does a gyroscope work?", "Gyroscopes are used for camera stabilization."),
    )

    def seed(self, lang, name, text, **kwargs):
        graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
        graph.set_attribute(name, "definition", "Existing local definition.")
        record = page(name.capitalize(), text, lang, **kwargs)
        self.records[lang, name] = record
        return graph, record

    def test_exact_consent_audited_use_and_offline_after_restart(self):
        for lang, name, query, paraphrase, how, use in self.CASES:
            with self.subTest(lang=lang):
                graph, source = self.seed(lang, name, "Unrelated article lead.\n" + use)
                from runtime5.kg_quality_review import digest
                discarded = {"source":"old","relation":"is","target":"wrong"}
                graph.quality_quarantine = [{"kind":"relation","record":discarded,"fingerprint":digest(discarded),"reason":"fixture"}]
                count = len(self.calls)
                offer = self.ask(query, lang)
                self.assertEqual("ENVOY_PROPOSAL", offer["status"], offer)
                self.assertIn(name, offer["message"])
                self.assertEqual(count, len(self.calls))
                before = deepcopy(graph.entities[name])
                preview = self.ask("ÁNO" if lang == "sk" else "YES", lang)
                self.assertEqual("pending_confirmation",preview["status"],preview)
                self.assertEqual(before,graph.entities[name])
                done = self.ask("ÁNO" if lang == "sk" else "YES", lang)
                self.assertEqual("audited", done["audit_trace"]["verdict"], done)
                self.assertEqual(["what", "use"], done["audit_trace"]["aspect"])
                self.assertIn(use, done["message"])
                self.assertNotIn("Unrelated", done["message"])
                self.assertIn(source["canonicalurl"], done["source_details"])
                self.assertIn(source["title"], done["source_details"])
                self.assertEqual(len(self.calls), count + 1)
                self.assertEqual(self.calls[-1][1]["titles"], [name])
                after = deepcopy(graph.entities[name])
                self.assertIn("envoy_aspect_use", after["attributes"])
                del after["attributes"]["envoy_aspect_use"]
                self.assertEqual(before, after)
                self.app = self.runtime()
                saved_graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                self.assertEqual(saved_graph.quality_quarantine, graph.quality_quarantine)
                offline = self.ask(paraphrase, lang)
                self.assertEqual("OK", offline["status"], offline)
                self.assertIn(source["canonicalurl"], offline["source_details"])
                operation = self.ask(how, lang)
                self.assertEqual(["how", "operation"], operation["audit_trace"]["aspect"])
                self.assertNotIn(use, operation["message"])
                self.assertEqual(len(self.calls), count + 1)

    def test_use_can_be_explicit_in_first_sentence_with_abbreviation(self):
        from runtime5.envoy_aspects import aspect_excerpt
        sentence = "Fotoaparát je zariadenie na snímanie obrázkov, resp. fotografií."
        self.assertEqual(sentence, aspect_excerpt("Fotoaparát", sentence, "use", "SK"))

    def test_denial_scope_invalid_confirmation_and_replacement(self):
        for lang, name, query, _, how, use in self.CASES:
            self.seed(lang, name, use)
            yes, no = ("ÁNO", "NIE") if lang == "sk" else ("YES", "NO")
            self.ask(query, lang)
            self.ask(yes, lang, session="someone else")
            other = "en" if lang == "sk" else "sk"
            self.ask("YES" if other == "en" else "ÁNO", other)
            self.assertEqual([], self.calls)
            self.ask(no, lang)
            self.ask(yes, lang)
            self.ask(query, lang)
            self.ask(yes + "?", lang)
            self.ask(yes, lang)
            self.ask(query, lang)
            self.ask("Čo je vzduch?" if lang == "sk" else "What is air?", lang)
            self.ask(yes, lang)
            self.ask(query, lang)
            self.ask(how, lang)
            self.ask(no, lang)
            self.assertEqual([], self.calls)

    def test_mismatch_unusable_or_missing_provenance_never_writes(self):
        for body, title, source, ambiguous in (
            ("Gyroscope is a device.", "Gyroscope", True, False),
            ("Compass is used for navigation.", "Gyroscope", True, False),
            ("Gyroscope is used for navigation.", "Gyroscope", False, False),
            ("Gyroscope is used for navigation.", "Gyroscope", True, True),
            ("Gyroscope is used for navigation.", "Compass", True, False),
        ):
            with self.subTest(body=body, title=title, source=source, ambiguous=ambiguous):
                graph, _ = self.seed("en", "gyroscope", body)
                self.records["en", "gyroscope"] = page(title, body, "en", source=source, ambiguous=ambiguous)
                before = deepcopy(graph.entities)
                result = self.accepted(self.CASES[1][2], "en")
                self.assertEqual("NOT_FOUND", result["status"], result)
                self.assertEqual(before, graph.entities)
                self.assertFalse((self.root / "en.json").exists())

    def test_no_offer_for_supported_ambiguous_or_rejected(self):
        from inspektor_general import general
        graph, _ = self.seed("en", "gyroscope", self.CASES[1][-1])
        q = self.CASES[1][2]
        graph.set_attribute("gyroscope", "use", "Already supported.")
        self.assertEqual("OK", self.ask(q, "en")["status"])
        graph.entities["gyroscope"]["attributes"].pop("use")
        with patch.object(general, "run", return_value=([], {"verdict": "rejected", "gaps": ["denied_by_anti_graph"]})):
            self.assertEqual("NEEDS_CLARIFICATION", self.ask(q, "en")["status"])
        with patch("inspektor_general.question_answering.resolve_topic", return_value=["one", "two"]):
            self.assertEqual("AMBIGUOUS", self.ask(q, "en")["status"])
        self.assertEqual([], self.calls)

    def test_veto_and_failed_atomic_export_leave_graph_unchanged(self):
        graph, _ = self.seed("en", "gyroscope", self.CASES[1][-1])
        q = self.CASES[1][2]
        before = deepcopy(graph.entities)
        with patch.object(self.app.permission_layer, "check_url", return_value={"allowed": False, "decision": "DENY"}):
            self.assertEqual("NOT_FOUND", self.accepted(q, "en")["status"])
        self.assertEqual([], self.calls)
        with patch("inspektor_general.targeted_envoy.os.replace", side_effect=OSError("cannot replace")):
            self.assertEqual("ERROR", self.accepted(q, "en")["status"])
        self.assertEqual(before, graph.entities)
        self.assertFalse((self.root / "en.json").exists())

    def test_offer_expires_and_newly_available_local_evidence_wins(self):
        graph, _ = self.seed("en", "gyroscope", self.CASES[1][-1])
        q = self.CASES[1][2]
        with patch("inspektor_general.targeted_envoy.monotonic", side_effect=[1000, 1121]):
            self.ask(q, "en")
            self.assertEqual("EXPIRED", self.ask("YES", "en")["status"])
        self.ask(q, "en")
        graph.set_attribute("gyroscope", "use", "New local evidence.")
        self.assertIn("New local evidence", self.ask("YES", "en")["message"])
        self.assertEqual([], self.calls)
