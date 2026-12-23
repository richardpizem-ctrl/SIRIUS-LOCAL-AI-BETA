"""Animalia paths use existing TECHNIC and Auditor, not an extra explorer."""
from pathlib import Path
from types import SimpleNamespace
import json
import tempfile
import unittest
from unittest.mock import patch

from inspektor_general import classification_pack as pack


class AnimalTaxonomy(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        mock = patch("sirius_paths.DATA_ROOT", self.root)
        mock.start()
        self.addCleanup(mock.stop)
        self.graph = SimpleNamespace(relations=[])

    def test_existing_tree_and_directions_sk_en(self):
        for lang, query, length in [
            ("SK", "Patrí vlk medzi živočíchy?", 4),
            ("SK", "Patria pavúky medzi zvieratá?", 4),
            ("SK", "Patrí lev medzi cicavce?", 2),
            ("EN", "Are wolves animals?", 4),
            ("EN", "Are spiders animals?", 4),
            ("EN", "Does a lion belong to Felidae?", 1),
        ]:
            with self.subTest(lang=lang, q=query):
                answer = pack.reply(self.graph, lang, query)
                self.assertEqual("audited", answer["audit_trace"]["verdict"], answer)
                self.assertEqual(length, len(answer["evidence"]))
        for lang, query in [
            ("SK", "Patria živočíchy medzi stavovce?"),
            ("SK", "Patrí vlk medzi mačkovité?"),
            ("EN", "Are animals vertebrates?"),
            ("EN", "Are spiders mammals?"),
        ]:
            answer = pack.reply(self.graph, lang, query)
            self.assertTrue(answer["knowledge_gap"], answer)
            self.assertFalse(answer["evidence"])

    def test_d_new_sourced_species_can_be_listed_not_inherit_diet(self):
        data = json.loads(pack._PATH.read_text(encoding="utf-8"))
        data["nodes"].pop("leopard", None)
        path = self.root / "extended_pack.json"
        name = "panthera pardus"
        data["nodes"][name] = {"SK": ["leopard"], "EN": ["leopard"]}
        data["sources"][name] = ("ITIS", "Panthera pardus", "https://www.itis.gov/servlet/SingleRpt/SingleRpt?search_topic=TSN&search_value=183804")
        links = [edge for edge in data["links"] if edge[0] != "leopard"]
        candidate = [name, "felids", name]
        self.addCleanup(pack._load.cache_clear)
        for lang, query, inverse, diet in [
            ("SK", "Patrí leopard medzi živočíchy?", "Ktoré zvieratá patria medzi mačkovité?", "Je leopard mäsožravec?"),
            ("EN", "Is a leopard an animal?", "Which animals belong to Felidae?", "Is a leopard carnivorous?"),
        ]:
            for revised in (links, links + [["felids", name, name]], links + [candidate]):
                with self.subTest(lang=lang, candidate=revised == links + [candidate]), patch.object(
                    pack, "_PATH", path
                ):
                    path.write_text(json.dumps(dict(data, links=revised)), encoding="utf-8")
                    pack._load.cache_clear()
                    answer = pack.reply(self.graph, lang, query)
                    supported = revised == links + [candidate]
                    self.assertEqual(supported, not answer["knowledge_gap"], answer)
                    listing = pack.reply(self.graph, lang, inverse)
                    self.assertEqual(supported, "leopard" in listing["message"])
                    if supported:
                        self.assertEqual(len(answer["evidence"]), 4)
                        self.assertIsNone(pack.reply(self.graph, lang, diet))

    def test_same_family_requires_two_independent_direct_proofs(self):
        data = json.loads(pack._PATH.read_text(encoding="utf-8"))
        data["nodes"].pop("leopard", None)
        path = self.root / "shared_family.json"
        data["nodes"]["leopard"] = {"SK": ["leopard"], "EN": ["leopard"]}
        data["sources"]["leopard"] = ["ITIS", "Panthera pardus", "https://www.itis.gov/servlet/SingleRpt/SingleRpt?search_topic=TSN&search_value=183804"]
        links = [edge for edge in data["links"] if edge[0] != "leopard"]
        novel = ["leopard", "felids", "leopard"]
        self.addCleanup(pack._load.cache_clear)
        for lang, query, second in (
            ("SK", "Patria leopard a lev do rovnakej čeľade?", "lev"),
            ("EN", "Do the leopard and lion belong to the same family?", "lion"),
        ):
            for supplied in (links, links + [novel], [edge for edge in links if edge[0] != "lion"] + [novel]):
                with self.subTest(lang=lang), patch.object(pack, "_PATH", path):
                    path.write_text(json.dumps(dict(data, links=supplied)), encoding="utf-8")
                    pack._load.cache_clear()
                    answer = pack.reply(self.graph, lang, query)
                    audited = answer["comparison_audit"]
                    if supplied == links + [novel]:
                        self.assertEqual(["leopard", second], [result["label"] for result in audited])
                        self.assertTrue(all(result["audit_trace"]["verdict"] == "audited" for result in audited))
                        urls = [result["audit_trace"]["evidence"][0]["provenance"]["source_url"] for result in audited]
                        self.assertTrue(urls[0].endswith("183804") and urls[1].endswith("183803"), urls)
                    else:
                        self.assertTrue(answer["knowledge_gap"])
                        self.assertFalse(audited)

    def test_conflict_and_denial_block_forward_and_inverse(self):
        for lang, wolf, family, query, inverse in [
            ("SK", "vlk", "psovité", "Patrí vlk medzi živočíchy?", "Príklady psovitých šeliem"),
            ("EN", "wolf", "canids", "Is a wolf an animal?", "Examples of canids"),
        ]:
            with self.subTest(lang=lang):
                self.graph.relations = [
                    {"source": wolf, "relation": "is_a", "target": family, "negated": True},
                ]
                answer = pack.reply(self.graph, lang, query)
                self.assertTrue(answer["knowledge_gap"])
                self.assertNotIn(wolf, pack.reply(self.graph, lang, inverse)["message"])
                self.graph.relations.clear()
                deny = {"schema": "sirius.answer-denials.v1",
                        "denied": [{"language": lang, "subject": wolf, "predicate": "is_a", "value": family}]}
                (self.root / "anti_graph.json").write_text(json.dumps(deny), encoding="utf-8")
                self.assertTrue(pack.reply(self.graph, lang, query)["knowledge_gap"])
                self.assertNotIn(wolf, pack.reply(self.graph, lang, inverse)["message"])
                (self.root / "anti_graph.json").unlink()
