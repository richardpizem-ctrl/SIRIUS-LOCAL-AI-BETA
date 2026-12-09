from types import SimpleNamespace
import unittest

from inspektor_general.earth_reference import SOURCE, reply


class EarthReferenceTests(unittest.TestCase):
    def assert_sourced(self, language, text, intent, word):
        result = reply(SimpleNamespace(relations=[]), language, text)
        self.assertEqual(result["inspektor"]["intent"], intent)
        self.assertIn(word, result["message"])
        trace = result["audit_trace"]
        self.assertEqual(trace["verdict"], "audited")
        self.assertEqual(trace["claims"][0]["evidence_ids"], ["E1"])
        self.assertEqual(trace["evidence"][0]["provenance"]["source_url"], dict(SOURCE)["source_url"])

    def test_explicit_definition(self):
        for language, text, word in [
            ("SK", "Čo je Zem?", "kamenná planéta"),
            ("SK", "CO JE PLANETA ZEM?", "kamenná planéta"),
            ("EN", "What is Earth?", "rocky planet"),
            ("EN", "What is the planet Earth?", "rocky planet"),
        ]:
            with self.subTest(text=text):
                self.assert_sourced(language, text, "EARTH_DEFINITION", word)

    def test_ordinals(self):
        for language, text, word in [
            ("SK", "Ktorá planéta od Slnka je Zem?", "tretia planéta"),
            ("SK", "KOLKATA PLANETA JE ZEM OD SLNKA?", "tretia planéta"),
            ("SK", "Aké poradie má planéta Zem od Slnka?", "tretia planéta"),
            ("EN", "What number planet from the Sun is Earth?", "third planet"),
            ("EN", "What position does Earth occupy from the Sun?", "third planet"),
        ]:
            with self.subTest(text=text):
                self.assert_sourced(language, text, "EARTH_ORDER", word)

    def test_lower_case_and_all_caps_ambiguous(self):
        for language, text in [("SK", "Čo je zem?"), ("SK", "CO JE ZEM?"), ("EN", "What is earth?")]:
            result = reply(SimpleNamespace(relations=[]), language, text)
            self.assertEqual(result["status"], "AMBIGUOUS")
            self.assertNotIn("audit_trace", result)

    def test_no_interference(self):
        for language, text in [
            ("SK", "Čo je pôda?"), ("SK", "Čo je zemská atmosféra?"),
            ("SK", "Ktorá planéta od Slnka je Mars?"), ("EN", "What is soil?"),
            ("EN", "What is Earth science?"), ("EN", "Is Earth a planet?"),
        ]:
            with self.subTest(text=text):
                self.assertIsNone(reply(SimpleNamespace(relations=[]), language, text))

    def test_old_graph_conflict_explained(self):
        edge = {"source": "zem", "relation": "je", "target": "prvá planéta slnka"}
        clean = {"source": "zem", "relation": "je", "target": "treťou planétou slnečnej sústavy"}
        graph = SimpleNamespace(relations=[edge, clean])
        result = reply(graph, "SK", "Ktorá planéta od Slnka je Zem?")
        self.assertIn("tretia planéta", result["message"])
        self.assertIn("rozporný údaj", result["message"])
        self.assertEqual(result["audit_trace"]["verdict"], "audited")
        self.assertEqual(result["audit_trace"]["conflicting_local_records"], [
            {"value": edge["target"], "negated": False, "documented": False},
        ])
        self.assertEqual(graph.relations, [edge, clean])

    def test_documented_conflict_blocks_order_but_not_definition(self):
        edge = {"source": "earth", "relation": "is", "target": "first planet from the Sun",
                "provenance": {"source_url": "https://example.test/record"}}
        graph = SimpleNamespace(relations=[edge])
        result = reply(graph, "EN", "Which planet from the Sun is Earth?")
        self.assertIn("evidence conflicts", result["message"])
        self.assertEqual(result["audit_trace"]["gaps"], ["contradictory_evidence"])
        self.assertNotIn("third planet", result["message"])
        self.assertEqual(result["audit_trace"]["claims"], [])
        self.assertEqual(reply(graph, "EN", "What is Earth?")["audit_trace"]["verdict"], "audited")


if __name__ == "__main__":
    unittest.main()
