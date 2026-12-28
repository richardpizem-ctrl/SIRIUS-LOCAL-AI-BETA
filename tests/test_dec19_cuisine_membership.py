"""Dec 19: offline use of previously accepted cuisine evidence."""
from copy import deepcopy
import unittest

import test_envoy_definitions as fixture


class CuisineMembershipTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixture.EnvoyDefinitions()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()
        self.sk_title = "Slovenská kuchyňa"
        self.sk_question = "Patria bryndzové halušky do slovenskej kuchyne?"
        self.sk_text = ("Slovenská kuchyňa je rozmanitá. Jedným zo slovenských národných jedál sú bryndzové halušky, "
                        "pri ktorých sa na prípravu používa bryndza.")

    def store(self, title, lead, lang="sk"):
        self.fx.records[lang, title.casefold()] = fixture.page(title, lead, lang)
        started = self.fx.accepted(("Čo je " if lang == "sk" else "What is ") + title + "?", lang)
        self.assertIn(started["status"],("OK","PARTIAL"),started)
        self.assertEqual("audited",started["audit_trace"]["verdict"])
        self.assertTrue(self.fx.calls)
        return started

    def audit(self, question, lang="sk", *, verdict="audited"):
        calls = list(self.fx.calls)
        graph = self.fx.app.kg_sk if lang == "sk" else self.fx.app.kg_en
        snapshot = deepcopy(graph.entities)
        result = self.fx.ask(question, lang)
        self.assertEqual(result["audit_trace"]["verdict"], verdict, result)
        self.assertEqual(calls, self.fx.calls)
        self.assertEqual(snapshot, graph.entities)
        return result

    def test_slovak_accepted_summary_survives_restart_and_answers_without_envoy(self):
        accepted = self.store(self.sk_title, self.sk_text)
        self.fx.app = self.fx.runtime()
        answer = self.audit(self.sk_question)
        self.assertTrue(answer["message"].startswith("Áno"), answer)
        self.assertEqual(answer["audit_trace"]["claims"][0]["evidence_ids"], ["E1"])
        self.assertEqual(answer["evidence"][0]["provenance"]["article_title"], self.sk_title)
        self.assertIn(answer["evidence"][0]["provenance"]["source_url"], accepted["source_details"])
        self.assertIn(answer["evidence"][0]["provenance"]["source_url"], answer["source_details"])
        self.assertEqual(self.audit("Je pravda, že bryndzové halušky patria do slovenskej kuchyne?")["claim_verdict"],
                         "supported")

    def test_other_pair_in_english_with_explicit_cuisine_membership(self):
        self.store("Japanese cuisine", "Japanese cuisine includes a range of dishes. Okonomiyaki is part of Japanese cuisine.", "en")
        answer = self.audit("Does okonomiyaki belong to Japanese cuisine?", "en")
        self.assertTrue(answer["message"].startswith("Yes"), answer)
        self.assertEqual(answer["evidence"][0]["provenance"]["article_title"], "Japanese cuisine")
        self.assertEqual(self.audit("Is it true that okonomiyaki is not part of Japanese cuisine?", "en")["claim_verdict"],
                         "contradicted")

    def test_unrelated_negated_or_incomplete_cannot_be_used_as_a_positive(self):
        self.store(self.sk_title, self.sk_text)
        entity = self.fx.app.kg_sk.entities[self.sk_title.casefold()]
        attrs = entity.get("attributes", entity)
        for text in (
            "Bryndzové halušky nie sú slovenské národné jedlo.",
            "Bryndzové halušky sa často spomínajú v spojení so slovenskou kuchyňou.",
            "Jedným z českých národných jedál sú bryndzové halušky.",
            "Jedným zo slovenských národných jedál sú vyprážané bryndzové halušky.",
            "Jedným zo slovenských národných jedál sú bryndzové halušky",
        ):
            with self.subTest(text=text):
                attrs["zhrnutie"] = text
                self.assertEqual([], self.audit(self.sk_question, verdict="gap")["evidence"])

    def test_missing_or_mismatched_citation_and_competing_explicit_evidence(self):
        self.store(self.sk_title, self.sk_text)
        entity = self.fx.app.kg_sk.entities[self.sk_title.casefold()]
        attrs = entity.get("attributes", entity)
        stored = attrs.pop("zhrnutie_provenance")
        self.assertEqual([], self.audit(self.sk_question, verdict="gap")["evidence"])
        attrs["zhrnutie_provenance"] = {**stored, "source_url": "https://sk.wikipedia.org/wiki/Iná_kuchyňa"}
        self.assertEqual([], self.audit(self.sk_question, verdict="gap")["evidence"])
        attrs["zhrnutie_provenance"] = stored
        attrs["zhrnutie"] += " Bryndzové halušky nepatria do slovenskej kuchyne."
        result = self.audit(self.sk_question, verdict="rejected")
        self.assertEqual(["contradictory_evidence"], result["audit_trace"]["gaps"])
