"""Offline checks for Professor scheduling and the unchanged save gate."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from professor.technic_explanation import idle_topic_priority, is_incomplete_target
from runtime5 import TECHNIC
from professor_relationship_cases import ProfessorRelationshipTests
from professor_reference_cases import ProfessorReferenceTests


def fact(subject, target, relation="has use", **metadata):
    return {"source": subject, "relation": relation, "target": target, **metadata}


def graph(names, relations):
    kg = SimpleNamespace(entities={name: {"attributes": {}} for name in names},
                         relations=relations)
    kg.get_attributes = lambda subject: kg.entities.get(subject, {}).get("attributes")
    return kg


class PriorityTests(unittest.TestCase):
    def score(self, subject, facts, language="EN"):
        return idle_topic_priority(subject, language, facts)

    def test_multiple_distinct_facts_outrank_single_fact(self):
        for language, subject in (("EN", "pump"), ("SK", "čerpadlo")):
            with self.subTest(language=language):
                one = fact(subject, "water")
                two = fact(subject, "fluid")
                self.assertLess(self.score(subject, [one, two], language),
                                self.score(subject, [one], language))

    def test_repeated_facts_and_equivalent_membership_do_not_raise_priority(self):
        one = fact("pump", "device", "belongs to")
        duplicate = fact("PUMP", "device", "is_a")
        self.assertEqual(self.score("pump", [one, one, duplicate]), self.score("pump", [one]))

    def test_recorded_source_outranks_unknown_source(self):
        for provenance in ({}, {"origin": "unknown"}, {"origin": "neznámy"}, {"origin": " "}):
            with self.subTest(provenance=provenance):
                row = fact("pump", "water")
                self.assertLess(self.score("pump", [{**row, "provenance": {"origin": "fixture"}}]),
                                self.score("pump", [{**row, "provenance": provenance}]))

    def test_explicit_evidence_counts_even_for_one_passage(self):
        row = fact("pump", "water", evidence="A fixture passage")
        self.assertEqual(self.score("pump", [row]), (False, -2))

    def test_fragments_sort_after_valid_topics_even_with_multiple_facts(self):
        for subject, language in (("tabuľka zatiaľ", "SK"), ("table so far", "EN"),
                                  ("derived from", "EN"), ("pomenované", "SK")):
            with self.subTest(subject=subject):
                rows = [fact(subject, "alpha"), fact(subject, "beta")]
                self.assertLess(self.score("pump", [], language), self.score(subject, rows, language))

    def test_unscoped_english_example_is_not_scored(self):
        self.assertEqual(self.score("pump", [fact("an example", "pump", "is", evidence="x")]),
                         self.score("pump", []))

    def test_inventory_preserves_provenance_and_ignores_alias_and_incomplete_edge(self):
        rows = [fact("pump", "liquid", source_url="https://example.invalid/fixture"),
                fact("pump", "machine", "alias"), fact("pump", "list (")]
        kg = graph(["pump", "liquid", "machine", "list ("], rows)
        inventory = TECHNIC.topic_fact_inventory(kg, "EN", lambda s: not is_incomplete_target(s, "EN"))
        self.assertEqual(set(inventory), {"pump", "liquid"})
        self.assertEqual(inventory["pump"][0]["provenance"], {"source_url": rows[0]["source_url"]})
        self.assertEqual(kg.relations, rows)

    def test_periodic_table_and_explicit_definition_passage_are_ranked(self):
        kg = graph(["sodík", "rieka", "oblasť"], [])
        kg.entities["oblasť"]["attributes"].update(
            stav="obohatené_cez_envoy", zhrnutie="Rieka prechádza cez oblasť.")
        inventory = TECHNIC.topic_fact_inventory(kg, "SK", lambda s: True)
        for name in kg.entities:
            with self.subTest(name=name):
                self.assertEqual(self.score(name, inventory[name], "SK"), (False, -2))


class IdleBatchTests(unittest.TestCase):
    def setUp(self):
        import sirius_orchestrator as orch

        self.orch = orch
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.sk = self.directory / "sk.json"
        self.en = self.directory / "en.json"
        self.request = self.directory / "request.json"
        for path in (self.sk, self.en):
            path.write_text("{}", encoding="utf-8")
        self.start_patch(patch.object(orch, "REQ_FILE", str(self.request)))
        self.start_patch(patch.object(orch, "shutdown_requested", Event()))
        self.start_patch(patch("socket.socket.connect", side_effect=AssertionError("idle must stay offline")))

    def start_patch(self, context):
        result = context.start()
        self.addCleanup(context.stop)
        return result

    def app(self, sk=None, en=None):
        instance = self.orch.SiriusOrchestrator.__new__(self.orch.SiriusOrchestrator)
        instance.runtime = SimpleNamespace(kg_sk=sk or graph([], []), kg_en=en or graph([], []),
                                           sk_file=self.sk, en_file=self.en)
        instance._professor_scan = {}
        instance._professor_language = "SK"
        return instance

    def batch(self, app, *, explore=None):
        with patch.object(TECHNIC, "explore", wraps=explore or TECHNIC.explore) as visits:
            with redirect_stdout(StringIO()) as log:
                app._professor_idle_batch()
        return [call.args[1] for call in visits.call_args_list], log.getvalue()

    def fixture(self):
        pieces = [f"fragment {n:02d}" for n in range(36)]
        strong = "water pump"
        rows = [fact(subject, "unsupported detail") for subject in pieces]
        rows.extend([fact(strong, "carries liquid", source_url="https://example.invalid/one"),
                     fact(strong, "delivers pressure", source_url="https://example.invalid/two")])
        return pieces, strong, graph(pieces + [strong], rows)

    def test_batches_alternate_and_supported_topic_saves_before_weak_topics(self):
        pieces, strong, kg = self.fixture()
        sk_rows = [fact("ventil", "prúd", "reguluje"), fact("ventil", "prietok", "riadi")]
        app = self.app(sk=graph(["ventil"], sk_rows), en=kg)
        visits, _ = self.batch(app)
        self.assertEqual(visits, ["ventil"])
        first, log = self.batch(app)
        self.assertEqual(first[0], strong)
        self.assertEqual(len(first), 32)
        self.assertIn("saved=1", log)
        saved = json.loads(self.en.read_text(encoding="utf-8"))
        self.assertIn("professor_explanation", saved["entities"][strong])
        self.assertEqual(saved["relations"], kg.relations)
        self.assertFalse(any("professor_explanation" in saved["entities"][name] for name in pieces))
        self.batch(app)
        remaining, log = self.batch(app)
        self.assertEqual(len(remaining), 5)
        self.assertIn("saved=0", log)
        self.assertCountEqual(first + remaining, pieces + [strong])
        self.batch(app)
        again, log = self.batch(app)
        self.assertEqual(first, again)
        self.assertIn("saved=0", log)

    def test_related_weak_topic_cannot_jump_a_stronger_topic(self):
        strong = ["alpha pump", "omega pump"]
        weak = "bridge pipe"
        rows = [fact(strong[0], weak), fact(strong[0], "pressure"),
                fact(strong[1], "water"), fact(strong[1], "oil")]
        app = self.app(en=graph([weak, *strong], rows))
        self.batch(app)
        visits, log = self.batch(app)
        self.assertEqual(visits, [*strong, weak])
        self.assertIn("related topic alpha pump -> bridge pipe", log)

    def test_request_pauses_professor_before_any_write(self):
        _, _, kg = self.fixture()
        app = self.app(en=kg)
        self.batch(app)
        self.request.touch()
        visits, log = self.batch(app)
        self.assertEqual(visits, [])
        self.assertIn("checked=0, saved=0", log)
        self.assertEqual(self.en.read_bytes(), b"{}")

    def test_pending_request_rolls_back_unsaved_explanation(self):
        _, _, kg = self.fixture()
        before = deepcopy(kg.entities)
        app = self.app(en=kg)
        self.batch(app)
        real_explore = TECHNIC.explore

        def create_request(*args, **kwargs):
            result = real_explore(*args, **kwargs)
            self.request.touch()
            return result

        self.batch(app, explore=create_request)
        self.assertEqual(kg.entities, before)
        self.assertEqual(self.en.read_bytes(), b"{}")

    def test_question_during_preparation_skips_inventory_and_leaves_scan_unchanged(self):
        _, _, kg = self.fixture()
        for language in ("SK", "EN"):
            with self.subTest(language=language):
                app = self.app(sk=kg, en=kg)
                app._professor_language = language
                def enqueue(*args, **kwargs):
                    self.request.write_text(json.dumps({"input": "test", "language": language}),
                                            encoding="utf-8")
                    return {}
                with patch("professor.content_quality.classify_content", side_effect=enqueue), \
                     patch.object(TECHNIC, "topic_fact_inventory") as inventory:
                    visits, log = self.batch(app)
                self.assertEqual(visits, [])
                self.assertIn("foreground pending", log)
                inventory.assert_not_called()
                self.assertEqual(app._professor_scan, {})
                self.assertEqual(app._professor_language, language)
                self.assertEqual(self.sk.read_bytes(), b"{}")
                self.assertEqual(self.en.read_bytes(), b"{}")
                self.request.unlink()

    def test_question_during_export_prevents_graph_replacement(self):
        _, _, kg = self.fixture()
        before = deepcopy(kg.entities)
        app = self.app(en=kg)
        app._professor_language = "EN"
        from runtime5.kg_export_import_5 import KGExportImport5
        export = KGExportImport5.export_to_file
        def enqueue(adapter, path):
            result = export(adapter, path)
            self.request.touch()
            return result
        with patch.object(KGExportImport5, "export_to_file", autospec=True, side_effect=enqueue):
            visits, _ = self.batch(app)
        self.assertTrue(visits)
        self.assertEqual(kg.entities, before)
        self.assertEqual(self.en.read_bytes(), b"{}")
        self.assertEqual(app._professor_scan, {})
        self.assertEqual(set(self.directory.iterdir()), {self.sk, self.en, self.request})

    def test_failed_export_does_not_change_graph_or_advance_scan(self):
        _, _, kg = self.fixture()
        before = deepcopy(kg.entities)
        app = self.app(en=kg)
        self.batch(app)
        with patch("runtime5.kg_export_import_5.KGExportImport5.export_to_file",
                   return_value={"status": "error", "error": "fixture failure"}):
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                self.batch(app)
        self.assertEqual(kg.entities, before)
        self.assertNotIn("EN", app._professor_scan)
        self.assertEqual(self.en.read_bytes(), b"{}")
        self.assertEqual(set(self.directory.iterdir()), {self.sk, self.en})


    def test_idle_entry_preserves_definition_and_dew_proposal(self):
        description = "najjednoduchší uhľovodík"
        steps = "1. Otvoriť dokument. 2. Uložiť kópiu."
        title = "uložiť dokument"
        kg = graph([description, steps, title, "metán", "rosa"], [
            fact("metán", description, "je", origin="document"),
            fact(title, steps, "postup"),
        ])
        kg.entities[title]["attributes"]["kroky"] = ["Otvoriť dokument", "Uložiť kópiu"]
        kg.entities["rosa"]["attributes"]["formation"] = (
            "Rosa vzniká kondenzáciou vodnej pary. "
            "Rosa vzniká vtedy, keď teplota klesne pod rosný bod.")
        app = self.app(sk=kg)
        with patch("runtime5.diagnostics.professor_decision") as decisions:
            visits, log = self.batch(app)
        self.assertEqual(visits, ["metán"])
        self.assertIn("procedures=2, definition_only=1", log)
        self.assertIn("saved=1", log)
        exported = json.loads(self.sk.read_bytes())
        self.assertIn(description, exported["entities"]["metán"]["professor_explanation"]["text"])
        self.assertEqual(exported["relations"], kg.relations)
        self.assertTrue(all("professor_explanation" not in exported["entities"][key]
                            for key in (description, steps, title)))
        proposal = next(call.kwargs["proposal"] for call in decisions.call_args_list
                        if call.args[2] == "formation_relation_proposed")
        self.assertEqual(proposal["target"], "kondenzácia vodnej pary")
        self.assertNotIn(proposal["target"], exported["entities"])


if __name__ == "__main__":
    unittest.main()
