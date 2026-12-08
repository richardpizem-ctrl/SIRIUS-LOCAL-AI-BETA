"""Run grounded claim checks through the public runtime entry point."""
from copy import deepcopy
import csv
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_envoy_definitions as fixtures


class FactCheckTests(TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask

    def checked(self, query, lang, verdict):
        result = self.ask(query, lang)
        self.assertEqual("FACT_CHECK", result["inspektor"]["intent"], result)
        self.assertEqual(verdict, result["claim_verdict"], result)
        self.assertNotIn("Envoy", result["message"])
        self.assertNotIn("[YES/NO]", result["message"])
        self.assertNotIn("[ÁNO/NIE]", result["message"])
        if verdict in {"supported", "contradicted"}:
            self.assertEqual("audited", result["audit_trace"]["verdict"], result)
            self.assertIn("E1:", result["source_details"])
        else:
            self.assertFalse(result["audit_trace"]["claims"], result)
        return result

    def test_learn_once_then_read_back_without_write_or_network(self):
        for lang, tool, stmt, yes, positive, negative, absent, origin in (
            ("sk", "páka", "Nožnice používajú páku.", "ÁNO",
             "Je pravda, že nožnice používajú páku?", "Je pravda, že nožnice nepoužívajú páku?",
             "Je pravda, že lis používa páku?", "používateľ"),
            ("en", "lever", "Scissors use a lever.", "YES",
             "Is it true that scissors use a lever?", "Is it true that scissors do not use a lever?",
             "Is it true that a press uses a lever?", "user"),
        ):
            graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
            graph.set_attribute(tool, "definition", "Existing local record.")
            graph.set_attribute("lis" if lang == "sk" else "press", "definition", "Another known subject.")
            self.assertEqual("pending_confirmation", self.ask(stmt, lang)["status"])
            self.assertEqual("OK", self.ask(yes, lang)["status"])
            self.app = self.runtime()
            graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
            path = self.root / (lang + ".json")
            before = path.read_bytes()
            snapshot = deepcopy((graph.entities, graph.relations))
            with patch.object(self.app, "_process_legacy", side_effect=AssertionError("legacy dispatch")):
                result = self.checked(positive, lang, "supported")
                self.assertIn(origin, result["source_details"])
                where = "Odkiaľ to máš?" if lang == "sk" else "Show source"
                self.assertEqual(result["source_details"], self.ask(where, lang)["source_details"])
                self.checked(negative, lang, "contradicted")
                self.checked(absent, lang, "unknown")
                self.assertIn(self.ask(yes, lang)["status"], {"OK", "NO_PENDING_REQUEST"})
            self.assertEqual(snapshot, (graph.entities, graph.relations))
            self.assertEqual(before, path.read_bytes())
        self.assertEqual([], self.calls)

    def test_claim_clears_previous_envoy_and_teaching_confirmation(self):
        question = "Je pravda že neznámy lis používa páku?"
        self.assertIn("Envoy", self.ask("Čo je fixtúra neznáma?")["message"])
        self.checked(question, "sk", "unknown")
        self.assertIn(self.ask("ÁNO")["status"], {"OK", "NO_PENDING_REQUEST"})
        self.checked("Je pravda?", "sk", "unknown")
        self.checked("Is it true?", "en", "unknown")
        graph = self.app.kg_sk
        graph.set_attribute("páka", "definition", "Stored test record")
        self.assertEqual("pending_confirmation", self.ask("Nožnice používajú páku.")["status"])
        self.checked(question, "sk", "unknown")
        self.assertIn(self.ask("ÁNO")["status"], {"OK", "NO_PENDING_REQUEST"})
        self.assertEqual([], graph.relations)
        self.assertEqual([], self.calls)

    def test_dry_air_qualifier_volume_numbers_species_and_citation(self):
        cases = {
            "sk": ("Je pravda, že ", (
                ("suchý vzduch obsahuje približne 78 % dusíka", "supported"),
                ("suchý vzduch obsahuje asi 78 % kyslíka", "contradicted"),
                ("suchy vzduch obsahuje asi 21 % objemu kyslika", "supported"),
                ("suchý vzduch neobsahuje asi 21 % kyslíka", "contradicted"),
                ("suchý vzduch obsahuje 78 % dusíka", "unknown"),
                ("suchý vzduch obsahuje asi 1 % argónu", "unknown"),
                ("vlhký vzduch obsahuje asi 78 % dusíka", "unknown"),
                ("suchý vzduch vždy obsahuje asi 78 % dusíka", "unknown"),
                ("suchý vzduch obsahuje asi 78 % hmotnosti dusíka", "unknown"),
                ("suchý vzduch obsahuje asi 78 % oxidu uhličitého", "unknown"),
            )),
            "en": ("Is it true that ", (
                ("dry air contains about 78% nitrogen by volume", "supported"),
                ("dry air contains about 78% oxygen", "contradicted"),
                ("dry air contains approximately 21% by volume of oxygen", "supported"),
                ("dry air does not contain about 21% oxygen", "contradicted"),
                ("dry air contains 78% nitrogen", "unknown"),
                ("dry air contains about 80% nitrogen", "unknown"),
                ("dry air contains about 1% argon", "unknown"),
                ("air contains about 78% nitrogen", "unknown"),
                ("dry air contains about 78% nitrogen by mass", "unknown"),
                ("dry air contains more than 78% nitrogen", "unknown"),
                ("dry air contains about 780% nitrogen", "unknown"),
            )),
        }
        for lang, (header, rows) in cases.items():
            for claim, verdict in rows:
                with self.subTest(claim=claim):
                    result = self.checked(header + claim + "?", lang, verdict)
                    if verdict != "unknown":
                        self.assertIn("https://science.nasa.gov/", result["source_details"])
        self.assertEqual([], self.calls)

    def test_conflicting_composition_and_directional_edges_do_not_get_a_yes(self):
        graph = self.app.kg_en
        graph.set_attribute("air", "composition", [
            {"text": "By volume, dry air is about 78% nitrogen, 21% oxygen, and just under 1% argon."},
            {"text": "By volume, dry air is about 76% nitrogen, 23% oxygen, and just under 1% argon."},
        ])
        self.checked("Is it true that dry air contains about 78% nitrogen?", "en", "conflict")
        graph.add_relation("lever", "uses", "scissors")
        self.checked("Is it true that scissors use a lever?", "en", "unknown")
        graph.add_relation("scissors", "uses", "lever")
        graph.add_relation("scissors", "use", "lever")
        graph.find_relation("scissors", "use", "lever")["negated"] = True
        self.checked("Is it true that scissors use a lever?", "en", "conflict")
        self.assertEqual([], self.calls)

    def test_proposed_fact_and_unsafe_aliases_are_not_evidence(self):
        graph = self.app.kg_sk
        graph.add_relation("nožnice", "používa", "páka")
        edge = graph.find_relation("nožnice", "používa", "páka")
        edge["status"] = "proposed"
        self.checked("Je pravda, že nožnice používajú páku?", "sk", "unknown")
        edge.pop("status")
        graph.add_relation("noznice", "alias", "lis")
        self.checked("Je pravda, že noznice pouzivaju paku?", "sk", "unknown")
        self.assertEqual([], self.calls)

    def test_all_reference_elements_both_languages_with_positive_and_negative_controls(self):
        csv_path = Path(__file__).resolve().parents[1] / "knowledge_packs/chemistry/iupac_sk.csv"
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            elements = list(csv.DictReader(stream))
        self.assertEqual(118, len(elements))
        for row in elements:
            n, sym = int(row["protonove_cislo"]), row["znacka"]
            for lang, name, number_head, symbol_head in (
                ("sk", row["nazov"], "má protónové číslo", "má značku"),
                ("en", row["name_en"], "has atomic number", "has symbol"),
            ):
                head = "Je pravda, že " if lang == "sk" else "Is it true that "
                with self.subTest(lang=lang, name=name):
                    for prop, value, verdict in ((number_head, n, "supported"),
                                                  (number_head, n + 1, "contradicted"),
                                                  (symbol_head, sym, "supported")):
                        result = self.checked(f"{head}{name} {prop} {value}?", lang, verdict)
                        self.assertIn("IUPAC", result["source_details"])
        self.checked("Is it true that cobalt has symbol co?", "en", "unknown")
        self.checked("Is it true that cobalt has symbol C?", "en", "contradicted")
        self.checked("Is it true that nobelium does not have 102 protons?", "en", "contradicted")
        self.assertEqual([], self.calls)

    def test_anti_graph_veto_is_not_a_fact(self):
        import json
        graph = self.app.kg_en
        graph.add_relation("scissors", "uses", "lever")
        (self.root / "anti_graph.json").write_text(json.dumps({
            "schema": "sirius.answer-denials.v1",
            "denied": [{"language": "EN", "subject": "scissors", "predicate": "uses", "value": "lever"}],
        }), encoding="utf-8")
        for claim in ("Is it true that scissors use a lever?", "Is it true that scissors do not use a lever?"):
            result = self.checked(claim, "en", "unknown")
            self.assertIn("denied_by_anti_graph", result["audit_trace"]["gaps"])
