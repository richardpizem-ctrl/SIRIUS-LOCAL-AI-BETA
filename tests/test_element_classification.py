"""SK/EN periodic-table membership and atmospheric evidence-gap checks."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from inspektor_general import element_classification as membership, material_presence as presence
from runtime5.chemistry_reference import _elements
from runtime5.runtime_core_5 import RuntimeCore


class ElementClassification(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(redirect_stdout(StringIO()))
        stack.enter_context(patch("sirius_paths.DATA_ROOT", self.root))
        stack.enter_context(patch("socket.socket.connect", side_effect=AssertionError("network not allowed")))
        self.http = stack.enter_context(patch("runtime5.envoy_execution_layer_5.requests.get",
                                              side_effect=AssertionError("Envoy not allowed")))
        with patch.object(RuntimeCore, "_safe_autoload_graph", lambda *_: None), \
                patch("runtime5.runtime_core_5.EnvoyQuarantine5", return_value=SimpleNamespace(store_raw=lambda *_: None)):
            self.app = RuntimeCore()

    def ask(self, query, lang):
        response = self.app.process({"input": query, "language": lang, "session_id": "periodic-regression"})
        self.http.assert_not_called()
        return response

    def test_every_existing_element_in_both_languages(self):
        elements = tuple(_elements().values())
        self.assertEqual(118, len(elements))
        self.assertEqual(set(range(1, 119)), {int(row["protonove_cislo"]) for row in elements})
        for row in elements:
            for lang, name, query in (
                ("SK", row["nazov"], f"Patrí {row['nazov']} medzi chemické prvky?"),
                ("EN", row["name_en"], f"Is {row['name_en']} a chemical element?"),
            ):
                with self.subTest(lang=lang, query=query):
                    response = self.ask(query, lang)
                    self.assertEqual("ELEMENT_CLASSIFICATION_CHECK", response["inspektor"]["intent"])
                    self.assertEqual(name, response["entity"])
                    self.assertFalse(response["knowledge_gap"])
                    trace = response["audit_trace"]
                    self.assertEqual("audited", trace["verdict"])
                    self.assertEqual(["E1"], trace["claims"][0]["evidence_ids"])
                    self.assertEqual("IUPAC", trace["evidence"][0]["provenance"]["origin"])
                    self.assertIn("iupac.org", response["source_details"])
        self.assertFalse(list(self.root.iterdir()))

    def test_variants_negation_and_unlisted_terms(self):
        rows = (
            ("SK", "PATRI DRASLIK MEDZI CHEMICKE PRVKY?", "draslík", None, True),
            ("SK", "Patril draslík medzi chemické prvky?", "draslík", None, True),
            ("SK", "Je vodík chemickým prvkom?", "vodík", None, True),
            ("SK", "Je pravda, že draslík nepatrí medzi chemické prvky?", "draslík", "contradicted", True),
            ("SK", "Patrí hračka medzi chemické prvky?", "hracka", None, False),
            ("EN", "Does gold belong among the chemical elements?", "gold", None, True),
            ("EN", "Is aluminium one of the chemical elements?", "aluminum", None, True),
            ("EN", "Is it true that gold is not a chemical element?", "gold", "contradicted", True),
            ("EN", "Is water a chemical element?", "water", "contradicted", True),
        )
        for lang, query, entity, claim_verdict, supported in rows:
            with self.subTest(query=query):
                answer = self.ask(query, lang)
                self.assertEqual(entity, answer["entity"])
                self.assertEqual(claim_verdict, answer.get("claim_verdict"))
                self.assertEqual(not supported, answer["knowledge_gap"])
                self.assertEqual(supported, bool(answer["evidence"]))
                if supported:
                    self.assertNotIn("Envoy", answer["message"])
                else:
                    self.assertIn("Use Envoy" if lang=="EN" else "Použi Envoy", answer["message"])
                    self.assertNotIn("[YES/NO]", answer["message"])
                    self.assertNotIn("[ÁNO/NIE]", answer["message"])

    def test_requires_source_and_rejects_graph_negation_and_anti_graph(self):
        query = "Is potassium a chemical element?"
        graph = self.app.kg_en
        with patch.object(membership, "_SOURCE", ()):
            bad_source = self.ask(query, "EN")
            self.assertEqual(["invalid_taxonomy"], bad_source["audit_trace"]["gaps"])
        graph.relations.append({"source": "potassium", "relation": "is", "target": "a chemical element",
                                "negated": True})
        negated = self.ask(query, "EN")
        self.assertEqual(["contradictory_evidence"], negated["audit_trace"]["gaps"])
        self.assertFalse(negated["evidence"])
        graph.relations.pop()
        (self.root / "anti_graph.json").write_text(
            '{"schema":"sirius.answer-denials.v1","denied":[{"language":"EN","subject":"potassium",'
            '"predicate":"taxonomy","value":"chemical element"}]}', encoding="utf-8")
        blocked = self.ask(query, "EN")
        self.assertEqual(["denied_by_anti_graph"], blocked["audit_trace"]["gaps"])
        self.assertFalse(blocked["evidence"])

    def test_missing_atmosphere_evidence_is_neither_disproof_nor_envoy(self):
        for lang, query, entity, wrapped in (
            ("SK", "Nachádza sa železo v zemskej atmosfére?", "železo", False),
            ("SK", "Obsahuje zemská atmosféra meď?", "meď", False),
            ("SK", "Je pravda, že zemská atmosféra neobsahuje meď?", "meď", True),
            ("EN", "Is iron present in Earth's atmosphere?", "iron", False),
            ("EN", "Does the atmosphere of Earth contain copper?", "copper", False),
            ("EN", "Is it true that copper is not in Earth’s atmosphere?", "copper", True),
        ):
            with self.subTest(query=query):
                answer = self.ask(query, lang)
                self.assertEqual(entity, answer["entity"])
                self.assertEqual("FACT_CHECK" if wrapped else "MATERIAL_PRESENCE_CHECK",
                                 answer["inspektor"]["intent"])
                self.assertEqual("unknown" if wrapped else None, answer.get("claim_verdict"))
                self.assertEqual(["missing_material_presence_evidence"], answer["audit_trace"]["gaps"])
                self.assertTrue(answer["knowledge_gap"])
                self.assertFalse(answer["evidence"])
                self.assertIn("Use Envoy" if lang=="EN" else "Použi Envoy", answer["message"])
                self.assertNotIn("[YES/NO]", answer["message"])
                self.assertNotIn("[ÁNO/NIE]", answer["message"])
        self.assertEqual("audited", self.ask("Je kyslík v atmosfére Zeme?", "SK")["audit_trace"]["verdict"])

    def test_does_not_consume_other_intents(self):
        for lang, query in (("SK", "Čo je chemický prvok?"), ("SK", "Aké protónové číslo má zlato?"),
                            ("EN", "What is a chemical element?"), ("EN", "Are spiders invertebrates?"), ("EN", "Potassium is a chemical element")):
            self.assertIsNone(membership.reply(None, lang, query), query)
        self.assertIsNone(presence.reply(None, "EN", "Is iron in Mars's atmosphere?"))
        self.assertIsNone(presence.reply(None, "EN", "Is iron present in every layer of Earth's atmosphere?"))
