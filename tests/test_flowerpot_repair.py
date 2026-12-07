"""Test the exact repair, preserving unrelated graph data and the backup."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from inspektor_general.question_answering import answer_question
from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_export_import_5 import KGExportImport5
from runtime5.kg_flowerpot_repair import DEFINITION, FLOWERPOT, WRONG, repair_flowerpot


def row(source, relation, target):
    return dict(source=source, relation=relation, target=target)


class FlowerpotRepairTests(TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "autosave_kg.json"
        self.backup = self.path.with_name("autosave_kg.before-flowerpot-repair.json")
        self.bad = row(FLOWERPOT, "alias", WRONG)
        self.good = row(WRONG, "je", "part of Poprad")
        self.data = {"version": "5.x", "entities": {FLOWERPOT: {"type": "alias"},
                     WRONG: {"origin": "test", "definition": "Locality."}},
                     "relations": [self.bad, self.good], "unrelated_metadata": {"keep": True}}

    def write(self):
        self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        return self.path.read_bytes()

    def read(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_exact_repair_is_answered_offline_and_idempotent(self):
        original = self.write()
        self.assertTrue(repair_flowerpot(self.path))
        self.assertEqual(original, self.backup.read_bytes())
        fixed = self.read()
        self.assertEqual([self.good], fixed["relations"])
        self.assertEqual(self.data["entities"][WRONG], fixed["entities"][WRONG])
        self.assertEqual(self.data["unrelated_metadata"], fixed["unrelated_metadata"])
        self.assertNotIn("type", fixed["entities"][FLOWERPOT])
        graph = KnowledgeGraph()
        KGExportImport5(graph).import_from_file(str(self.path))
        question = {"topic": FLOWERPOT, "kind": "what", "aspect": "definition"}
        result = answer_question(graph, question, "SK", raw_text="Co je " + FLOWERPOT + "?")
        self.assertEqual("OK", result["status"], result)
        self.assertEqual("audited", result["audit_trace"]["verdict"])
        self.assertIn(DEFINITION, result["message"])
        self.assertEqual(FLOWERPOT, result["entity"])
        self.assertFalse(repair_flowerpot(self.path))
        self.assertEqual(fixed, self.read())

    def test_no_alias_means_no_file_change(self):
        self.data["relations"] = [self.good]
        before = self.write()
        self.assertFalse(repair_flowerpot(self.path))
        self.assertEqual(before, self.path.read_bytes())
        self.assertFalse(self.backup.exists())

    def test_existing_definition_is_kept(self):
        definition = {"text": "Existing definition", "origin": "test"}
        self.data["entities"][FLOWERPOT]["definition"] = definition
        self.write()
        self.assertTrue(repair_flowerpot(self.path))
        self.assertEqual(definition, self.read()["entities"][FLOWERPOT]["definition"])

    def test_other_alias_relationship_is_not_changed(self):
        other = row(FLOWERPOT, "alias", "another documented target")
        self.data["relations"].append(other)
        self.write()
        self.assertTrue(repair_flowerpot(self.path))
        self.assertEqual([self.good, other], self.read()["relations"])
        self.assertEqual({"type": "alias"}, self.read()["entities"][FLOWERPOT])

    def test_conflicting_backup_prevents_write(self):
        original = self.write()
        self.backup.write_bytes(b"older data")
        with self.assertRaises(OSError):
            repair_flowerpot(self.path)
        self.assertEqual(original, self.path.read_bytes())
        self.assertEqual(b"older data", self.backup.read_bytes())
