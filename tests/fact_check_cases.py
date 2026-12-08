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

"""Context, consent and lookup tests using a fake MediaWiki endpoint."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import test_envoy_definitions as fixtures


class EnvoyClaimFollowupTests(TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask

    cases = (
        ("sk", "Je pravda, že suchý vzduch obsahuje asi 78 % hmotnosti dusíka?",
         "TAK POUZI ENVOY", "ÁNO", "NIE", "suchý vzduch obsahuje asi 78 % hmotnosti dusíka"),
        ("en", "Is it true that dry air contains about 78% nitrogen by mass?",
         "Then use Envoy", "YES", "NO", "dry air contains about 78% nitrogen by mass"),
    )

    def test_exact_context_and_approved_read_only_candidates_in_both_languages(self):
        for lang, query, command, yes, no, expected in self.cases:
            with self.subTest(lang=lang):
                graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                before = deepcopy((graph.entities,graph.relations))
                self.assertEqual("unknown", self.ask(query, lang)["claim_verdict"])
                proposed = self.ask(command, lang)
                self.assertEqual("ENVOY_CLAIM_PROPOSAL", proposed["inspektor"]["intent"], proposed)
                self.assertIn(expected, proposed["message"])
                self.assertIn("[ÁNO/NIE]" if lang == "sk" else "[YES/NO]", proposed["message"])
                self.http.assert_not_called()
                with patch("runtime5.envoy_execution_layer_5.requests.get", return_value=SimpleNamespace(
                    status_code=200, json=lambda: {"query": {"search": [
                        {"ns": 0, "title": "Fixture", "pageid": 123, "snippet": "Untrusted claim text"},
                        {"ns": 1, "title": "Talk", "pageid": 777},
                        {"ns": 0, "title": "Duplicate", "pageid": 123},
                        {"ns": 0, "title": "[YES/NO]", "pageid": 456},
                    ]}})) as web:
                    self.ask(yes, lang, session="stranger")
                    other = "en" if lang == "sk" else "sk"
                    self.ask("YES" if other == "en" else "ÁNO", other)
                    web.assert_not_called()
                    result = self.ask(yes, lang)
                    self.assertEqual("ENVOY_CLAIM_CANDIDATES", result["inspektor"]["intent"], result)
                    self.assertNotIn("claim_verdict", result)
                    self.assertIn("Fixture", result["message"])
                    self.assertNotIn("Untrusted claim text", result["message"])
                    self.assertIn(f"https://{lang}.wikipedia.org/?curid=123", result["message"])
                    self.assertNotIn("Duplicate", result["message"])
                    self.assertNotIn("Talk", result["message"])
                    self.assertNotIn("[YES/NO]", result["message"])
                    web.assert_called_once()
                    u = urlsplit(web.call_args.args[0])
                    self.assertEqual(f"{lang}.wikipedia.org", u.hostname)
                    self.assertEqual([expected], parse_qs(u.query)["srsearch"])
                    self.assertFalse(web.call_args.kwargs["allow_redirects"])
                    self.ask(yes,lang)
                    web.assert_called_once()
                self.assertEqual(before,(graph.entities,graph.relations))
                self.assertFalse((self.root/(lang+".json")).exists())

    def test_refusal_new_question_and_missing_context_prevent_web_access(self):
        for lang, query, command, yes, no, _ in self.cases:
            self.assertEqual("ENVOY_CONTEXT_REQUIRED", self.ask(command,lang)["inspektor"]["intent"])
            self.ask(query,lang)
            self.ask(command,lang)
            self.assertEqual("ENVOY_CANCELLED", self.ask(no,lang)["inspektor"]["intent"])
            self.ask(yes,lang)
            self.ask(query,lang)
            self.ask(command,lang)
            self.ask("ahoj" if lang=="sk" else "hello",lang)
            self.ask(yes,lang)
            self.assertEqual("ENVOY_CONTEXT_REQUIRED", self.ask(command,lang)["inspektor"]["intent"])
        self.http.assert_not_called()

    def test_timeout_and_policy_denial_do_not_call_web(self):
        lang, query, command, yes, _, _ = self.cases[0]
        self.ask(query,lang)
        self.ask(command,lang)
        with patch("inspektor_general.targeted_envoy.monotonic", return_value=float("inf")):
            self.assertEqual("EXPIRED",self.ask(yes,lang)["status"])
        self.ask(query,lang)
        self.ask(command,lang)
        with patch.object(self.app.permission_layer, "check_url", return_value={"allowed":False}):
            self.assertEqual("NOT_FOUND",self.ask(yes,lang)["status"])
        self.http.assert_not_called()

    def test_claim_search_does_not_send_unapproved_or_unsafe_queries(self):
        layer=self.app.envoy_execution_layer
        self.assertEqual("envoy-pending-approval", layer.execute({"claim_search":"Public subject","language":"EN"})["status"])
        self.assertEqual("envoy-error", layer.execute({
            "claim_search":"Read https://example.invalid", "language":"EN", "user_approved":True})["status"])
        self.checked_no_offer("Is it true that contact private@example.invalid is correct?", "en", "Use Envoy")
        self.checked_no_offer("Is it true that iron has symbol Fe?", "en", "Try Envoy")
        self.http.assert_not_called()

    def checked_no_offer(self, question, lang, command):
        self.ask(question,lang)
        self.assertEqual("ENVOY_CONTEXT_REQUIRED",self.ask(command,lang)["inspektor"]["intent"])

    def test_followup_variants_and_normal_questions_are_distinct(self):
        from inspektor_general.targeted_envoy import followup_command
        for command in ("Tak použi Envoy!", "Skús to cez Envoy", "Over to cez Envoy",
                        "Please use Envoy", "Check that with Envoy", "Search for it via Envoy"):
            self.assertTrue(followup_command(command), command)
        for question in ("Čo je Envoy?", "What is Envoy?", "Use Envoy for something else"):
            self.assertFalse(followup_command(question), question)

    def test_existing_typed_envoy_offer_is_repeated_not_executed(self):
        self.app.kg_en.set_attribute("gyroscope", "definition", "Existing local record.")
        query=self.ask("What is a gyroscope used for?", "en")
        self.assertEqual("ENVOY_PROPOSAL", query["status"], query)
        again=self.ask("Then use Envoy","en")
        self.assertEqual("TARGETED_ENVOY_PROPOSAL", again["inspektor"]["intent"], again)
        self.assertIn("gyroscope",again["message"])
        self.assertIn("YES/NO",again["message"])
        self.assertEqual("ENVOY_CANCELLED",self.ask("NO","en")["inspektor"]["intent"])
        self.http.assert_not_called()
