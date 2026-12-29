"""Envoy definition regressions with deterministic MediaWiki replies."""
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, quote, urlsplit

from runtime5.envoy_normalizer_5 import complete_article_excerpt
from runtime5.kg_export_import_5 import KGExportImport5
from runtime5.runtime_core_5 import RuntimeCore


def page(title, body, lang="sk", *, ambiguous=False, source=True):
    ret = {"title": title, "extract": body, "ns": 0}
    if source:
        ret["canonicalurl"] = f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
    if ambiguous:
        ret["pageprops"] = {"disambiguation": ""}
    return ret


class EnvoyDefinitions(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        td = stack.enter_context(tempfile.TemporaryDirectory())
        self.root = Path(td)
        stack.enter_context(redirect_stdout(StringIO()))
        stack.enter_context(patch("sirius_paths.DATA_ROOT", self.root))
        stack.enter_context(patch("socket.socket.connect", side_effect=AssertionError("real network")))
        self.records, self.results, self.redirects, self.calls = {}, {}, {}, []
        self.meaning_html = {}
        self.http = stack.enter_context(patch("runtime5.envoy_execution_layer_5.requests.get", side_effect=self.api))
        self.app = self.runtime()

    def runtime(self):
        def load(runtime, graph, path, _, label):
            saved = self.root / ("en.json" if label == "EN" else "sk.json")
            setattr(runtime, "en_file" if label == "EN" else "sk_file", str(saved))
            if saved.exists():
                KGExportImport5(graph).import_from_file(str(saved))
        with patch.object(RuntimeCore, "_safe_autoload_graph", load), \
                patch("runtime5.runtime_core_5.EnvoyQuarantine5", return_value=SimpleNamespace(store_raw=lambda *_: None)):
            rt = RuntimeCore()
            rt.permission_layer.check_url = lambda *a, **k: {"allowed": k.get("user_approved") is True}
            return rt

    def api(self, url, **kwargs):
        u = urlsplit(url)
        assert u.path == "/w/api.php" and u.hostname in {"sk.wikipedia.org", "en.wikipedia.org"}, url
        lang = u.hostname[:2]
        params = parse_qs(u.query)
        self.calls.append((lang, params))
        if params["action"] == ["parse"]:
            assert params["prop"] == ["text"], params
            assert params["formatversion"] == ["2"], params
            title = params["page"][0]
            raw = self.meaning_html.get((lang, title.casefold()))
            data = {"parse": {"title": title, "text": raw}} if raw else {"error": {}}
        elif params["action"] == ["opensearch"]:
            query = params["search"][0]
            data = [query, self.results.get((lang, query.casefold()), [])]
        elif params.get("list") == ["search"]:
            data = {"query": {"search": [{"title": t} for t in self.results.get((lang, params["srsearch"][0].casefold()), [])]}}
        else:
            assert set(params["prop"][0].split("|")) == {"extracts", "info", "pageprops"}, params
            assert params["inprop"] == ["url"] and params["ppprop"] == ["disambiguation"], params
            title = params["titles"][0]
            p = self.records.get((lang, title.casefold()))
            data = {"query": {"pages": {"1": p} if p else {"-1": {"title": title, "missing": ""}}}}
            if (lang, title.casefold()) in self.redirects:
                data["query"]["redirects"] = [{"from": title, "to": self.redirects[lang, title.casefold()]}]
        return SimpleNamespace(status_code=200, json=lambda: data, text=json.dumps(data),
                               content=json.dumps(data).encode(), headers={})

    def ask(self, query, lang="sk", session="user"):
        return self.app.process({"input": query, "language": lang.upper(), "session_id": session})

    def accepted(self, query, lang="sk"):
        before = len(self.calls)
        start = self.ask(query, lang)
        self.assertIn("[YES/NO]" if lang == "en" else "[ÁNO/NIE]", start["message"], start)
        self.assertEqual(len(self.calls), before)
        result=self.ask("YES" if lang == "en" else "ÁNO", lang)
        if result.get("inspektor",{}).get("intent")=="ENVOY_WRITE_CONFIRMATION":
            result=self.ask("YES" if lang == "en" else "ÁNO", lang)
        return result

    def _meaning_fixture(self, lang, name, wanted, other, description, extract):
        self.records[lang, name.casefold()] = page(name, f"Fixture alternatives for {name}.", lang, ambiguous=True)
        self.records[lang, wanted.casefold()] = page(wanted, extract, lang)
        def link(title):
            return "/wiki/" + quote(title.replace(" ", "_"))
        self.meaning_html[lang, name.casefold()] = (
            f'<div class="mw-parser-output"><h2>Meanings</h2><ul><li>{description}: <a href="#cite">[1]</a> <a href="{link(wanted)}">{wanted}</a></li>'
            f'<li><a href="{link(other)}">{other}</a></li>'
            '<li><a href="https://example.org/wiki/unrelated">Unrelated</a></li></ul></div>')
        self.results[lang, name.casefold()] = [name]

    def test_spider_meaning_requires_choice_and_separate_exact_consent(self):
        # Exercise the remote meaning workflow when the local classification pack is unavailable.
        missing=patch("inspektor_general.classification_pack._load",return_value=None)
        missing.start()
        self.addCleanup(missing.stop)
        species = "Pavúky (rad)"
        definition = "Pavúky sú rad pavúkovcov. Dospelé pavúky majú štyri páry kráčavých nôh."
        self._meaning_fixture("sk", "Pavúk", species, "Pavúk (pieseň)", "príslušník radu", definition)
        started = self.ask("Čo je pavúk?")
        self.assertIn("[ÁNO/NIE]", started["message"])
        self.assertEqual([], self.calls)
        choices = self.ask("ÁNO")
        self.assertEqual("ENVOY_MEANING_CHOICE", choices["inspektor"]["intent"], choices)
        self.assertIn("Živočích", choices["message"])
        self.assertIn("Pavúk (pieseň)", choices["message"])
        self.assertNotIn("Unrelated", choices["message"])
        self.assertEqual(["Pavúk"], [p["titles"][0] for _, p in self.calls if "titles" in p])
        before = len(self.calls)
        self.assertEqual("ENVOY_MEANING_CHOICE", self.ask("ÁNO")["inspektor"]["intent"])
        self.assertEqual("NO_PENDING_REQUEST", self.ask("ÁNO", session="other")["inspektor"]["intent"])
        offered = self.ask("Živočích.")
        self.assertEqual("ENVOY_MEANING_APPROVAL", offered["inspektor"]["intent"], offered)
        self.assertIn("živočích – pavúk", offered["message"])
        self.assertIn("[ÁNO/NIE]", offered["message"])
        self.assertEqual(before, len(self.calls))
        answer = self.ask("ÁNO")
        self.assertEqual("ENVOY_WRITE_CONFIRMATION", answer["inspektor"]["intent"], answer)
        self.assertIn(definition, answer["message"])
        self.assertEqual(species, answer["article_provenance"]["article_title"])
        self.assertIn("sk.wikipedia.org/wiki/Pav", answer["source_details"])
        self.assertEqual([( "sk", [species])], [(lang, p.get("titles")) for lang, p in self.calls[before:]])
        self.assertFalse((self.root / "sk.json").exists())
        self.assertNotIn("pavúk", self.app.kg_sk.entities)
        self.assertEqual("ENVOY_WRITE_CANCELLED", self.ask("NIE")["inspektor"]["intent"])
        self.assertEqual("NO_PENDING_REQUEST", self.ask("ÁNO")["inspektor"]["intent"])

    def test_english_meaning_and_cancel_new_turn_and_language_boundaries(self):
        definition = "Bass is the name of several kinds of fish that live in fresh or salt water."
        self._meaning_fixture("en", "Bass", "Bass (fish)", "Bass (music)", "fish", definition)
        def options():
            self.assertIn("[YES/NO]", self.ask("What is Bass?", "en")["message"])
            return self.ask("YES", "en")
        self.assertIn("Bass (music)", options()["message"])
        before = len(self.calls)
        self.assertEqual("ENVOY_MEANING_APPROVAL", self.ask("The fish.", "en")["inspektor"]["intent"])
        self.assertEqual("NO_PENDING_REQUEST", self.ask("ÁNO", "sk")["inspektor"]["intent"])
        self.assertEqual("NO_PENDING_REQUEST", self.ask("NO", "en")["inspektor"]["intent"])
        self.assertEqual("NO_PENDING_REQUEST", self.ask("YES", "en")["inspektor"]["intent"])
        self.assertEqual(before, len(self.calls))
        options()
        self.assertEqual("ENVOY_MEANING_APPROVAL", self.ask("1", "en")["inspektor"]["intent"])
        before = len(self.calls)
        self.assertEqual("OK", self.ask("What is water?", "en")["status"])
        self.assertEqual("NO_PENDING_REQUEST", self.ask("YES", "en")["inspektor"]["intent"])
        self.assertEqual(before, len(self.calls))
        options()
        self.assertEqual("ENVOY_MEANING_APPROVAL", self.ask("The fish.", "en")["inspektor"]["intent"])
        self.assertIn(definition, self.ask("YES", "en")["message"])
        self.assertFalse((self.root / "en.json").exists())

    def test_meaning_lookup_rejects_another_article_and_expired_selection(self):
        self._meaning_fixture("en", "Bass", "Bass (fish)", "Bass (music)", "fish",
                              "Bass are fish found in various kinds of aquatic environments.")
        self.ask("What is Bass?", "en")
        self.ask("YES", "en")
        self.ask("The fish", "en")
        self.records["en", "bass (fish)"] = page("Bass (music)", "Bass is a musical term for a low range.", "en")
        result = self.ask("YES", "en")
        self.assertEqual("ENVOY_MEANING_NO_EVIDENCE", result["inspektor"]["intent"])
        self.assertNotIn("musical term", result["message"])
        self.assertFalse((self.root / "en.json").exists())
        self.ask("What is Bass?", "en")
        self.ask("YES", "en")
        self.ask("The fish", "en")
        before = len(self.calls)
        with patch("time.monotonic", return_value=10**12):
            self.assertEqual("NO_PENDING_REQUEST", self.ask("YES", "en")["inspektor"]["intent"])
        self.assertEqual(before, len(self.calls))


    def test_spider_followup_keeps_the_selected_sense_and_answers_from_local_count(self):
        # Exercise the remote meaning workflow when the local classification pack is unavailable.
        missing=patch("inspektor_general.classification_pack._load",return_value=None)
        missing.start()
        self.addCleanup(missing.stop)
        title = "Pavúky (rad)"
        self._meaning_fixture("sk", "Pavúk", title, "Pavúk (pieseň)", "príslušník radu",
                              "Pavúky patria medzi pavúkovce. Tento úvod neuvádza počet nôh.")
        self.ask("Čo je pavúk?")
        self.ask("ÁNO")
        self.ask("1")
        self.assertIn(self.ask("ÁNO")["inspektor"]["intent"],("ENVOY_MEANING_ANSWER","ENVOY_WRITE_CONFIRMATION"))
        before = len(self.calls)
        for q in ("Koľko nôh má pavúk?", "A koľko má nôh?"):
            got = self.ask(q)
            self.assertEqual("SELECTED_MEANING_COUNT", got["inspektor"]["intent"], got)
            self.assertEqual(["8"], [c["value"] for c in got["audit_trace"]["claims"]])
            self.assertIn("Australian Museum", got["source_details"])
        different = self.ask("Koľko nôh má mravec?")
        self.assertEqual("GROUNDED_QUESTION", different["inspektor"]["intent"])
        self.assertEqual(["6"], [c["value"] for c in different["audit_trace"]["claims"]])
        self.assertEqual(before, len(self.calls))
        self.assertFalse((self.root / "sk.json").exists())

    def test_documented_counts_do_not_supply_bare_spider_definition(self):
        for lang, q, definition, count, source in (
            ("sk", "Koľko nôh má pavúk?", "Čo je pavúk?", "8", "Australian Museum"),
            ("sk", "Koľko nôh má mravec?", "Čo je mravec?", "6", "Texas Parks"),
            ("en", "How many legs does a spider have?", "What is a spider?", "8", "Australian Museum"),
            ("en", "How many legs does an ant have?", "What is an ant?", "6", "Texas Parks"),
        ):
            with self.subTest(q=q):
                r = self.ask(q, lang)
                self.assertEqual([count], [item["value"] for item in r["audit_trace"]["claims"]], r)
                self.assertIn(source, r["source_details"])
                self.assertIn("Doložený alternatívny názov" if lang == "sk" else "Documented alternate name",
                              r["source_details"])
                r = self.ask(definition, lang)
                self.assertEqual("audited",r["audit_trace"]["verdict"],r)
                self.assertTrue(all(c["predicate"]=="is_a" for c in r["audit_trace"]["claims"]),r)
                self.assertNotIn(count,[c["value"] for c in r["audit_trace"]["claims"]])
                self.assertNotIn("name_evidence",r["audit_trace"])
        self.assertFalse(self.calls)

    def test_atmospheric_presence_uses_two_distinct_sourced_premises(self):
        for lang, queries, target, air, gas in (
            ("sk", ("Nachádza sa kyslík v zemskej atmosfére?", "NACHADZA SA KYSLIK V ZEMSKA ATMOSFERE?",
                    "Obsahuje zemská atmosféra kyslík?", "Je kyslík v atmosfére Zeme?",
                    "Je pravda, že zemská atmosféra obsahuje kyslík?"),
             "zemská atmosféra", "suchý vzduch", "kyslík"),
            ("en", ("Is oxygen present in Earth’s atmosphere?", "Is there oxygen in Earth's atmosphere?",
                    "Does Earth's atmosphere contain oxygen?", "Is oxygen in the atmosphere of Earth?",
                    "Is it true that oxygen is present in Earth's atmosphere?"),
             "Earth's atmosphere", "dry air", "oxygen"),
        ):
            for question in queries:
                with self.subTest(question=question):
                    answer = self.ask(question, lang)
                    trace = answer["audit_trace"]
                    self.assertEqual("audited", trace["verdict"], answer)
                    self.assertEqual("sourced_material_presence", trace["claims"][0]["rule_id"])
                    self.assertEqual([("component_of_mixture", gas, air), ("mixture_present_in", air, target)],
                                     [(e["relation"]["relation"], e["relation"]["source"], e["relation"]["target"])
                                      for e in trace["evidence"]])
                    self.assertIn("science.nasa.gov", answer["source_details"])
                    self.assertIn("www.noaa.gov/jetstream/atmosphere", answer["source_details"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_presence_supports_other_documented_constituents_and_negation(self):
        for lang, question, label, expected in (
            ("sk", "Je v atmosfére Zeme dusík?", "dusík", None),
            ("sk", "Je pravda, že v atmosfére Zeme nie je kyslík?", "kyslík", "contradicted"),
            ("sk", "Je pravda, že zemská atmosféra neobsahuje argón?", "argón", "contradicted"),
            ("en", "Is it true that Earth's atmosphere has nitrogen?", "nitrogen", "supported"),
            ("en", "Is it true that argon is not in Earth's atmosphere?", "argon", "contradicted"),
        ):
            with self.subTest(question=question):
                answer = self.ask(question, lang)
                self.assertEqual(expected, answer.get("claim_verdict"), answer)
                self.assertEqual(label, answer["audit_trace"]["claims"][0]["subject"])
        self.assertFalse(self.calls)

    def test_presence_reports_each_missing_premise_without_envoy(self):
        from inspektor_general import material_presence as presence
        from dataclasses import replace
        for lang, question in (
            ("sk", "Je pravda, že kyslík je v zemskej atmosfére?"),
            ("en", "Is it true that oxygen is in Earth's atmosphere?"),
        ):
            snapshot = presence._snapshot(lang.upper())
            for index, reason in ((0, "missing_mixture_component"), (3, "missing_mixture_location")):
                a = snapshot[index]
                rest = snapshot[:index] + snapshot[index+1:]
                for data in (rest, rest + (replace(a, subject=a.value, value=a.subject),)):
                    with self.subTest(question=question, reason=reason), patch.object(presence, "_snapshot", return_value=data):
                        answer = self.ask(question, lang)
                        self.assertEqual("unknown", answer["claim_verdict"], answer)
                        self.assertIn(reason, answer["audit_trace"]["gaps"])
                        self.assertFalse(answer["evidence"])
                        self.assertIn("Use Envoy" if lang=="en" else "Použi Envoy", answer["message"])
                        self.assertNotIn("[YES/NO]", answer["message"])
                        self.assertNotIn("[ÁNO/NIE]", answer["message"])
        self.assertFalse(self.calls)

    def test_presence_auditor_rejects_bad_technic_proposals(self):
        from dataclasses import replace
        from inspektor_general import material_presence as presence
        q = "Is it true that oxygen is in Earth's atmosphere?"
        for forged in (("E1",), ("E4", "E1"), ("E2", "E4"), ("E1", "E99"), ("E1", "E1")):
            with self.subTest(forged=forged), patch.object(presence, "material_presence_path", return_value=forged):
                answer = self.ask(q, "en")
                self.assertEqual("unknown", answer["claim_verdict"], answer)
                self.assertFalse(answer["evidence"])
        snapshot = presence._snapshot("EN")
        for bad in (replace(snapshot[0], sources=()), replace(snapshot[0], language="SK")):
            with patch.object(presence, "_snapshot", return_value=(bad, *snapshot[1:])), \
                    patch.object(presence, "material_presence_path", return_value=("E1", "E4")):
                answer = self.ask(q, "en")
                self.assertEqual("unknown", answer["claim_verdict"], answer)
        self.assertFalse(self.calls)

    def test_presence_honors_local_conflicts_and_denials(self):
        q = "Is it true that oxygen is in Earth's atmosphere?"
        graph = self.app.kg_en
        graph.relations.append({"source": "oxygen", "relation": "present_in",
                                "target": "atmosphere of Earth", "negated": True})
        answer = self.ask(q, "en")
        self.assertIn("contradictory_evidence", answer["audit_trace"]["gaps"])
        graph.relations.pop()
        sk_graph = self.app.kg_sk
        sk_graph.relations.append({"source": "suchy vzduch", "relation": "mixture_present_in",
                                   "target": "zemska atmosfera", "polarity": "negative"})
        response = self.ask("Je kyslík v zemskej atmosfére?")
        self.assertIn("contradictory_evidence", response["audit_trace"]["gaps"])
        denials = {"schema": "sirius.answer-denials.v1",
                   "denied": [{"language":"EN", "subject":"dry air", "predicate":"mixture_present_in",
                               "value":"atmosphere of Earth"}]}
        (self.root / "anti_graph.json").write_text(json.dumps(denials), encoding="utf-8")
        answer = self.ask(q, "en")
        self.assertIn("denied_by_anti_graph", answer["audit_trace"]["gaps"])
        self.assertFalse(self.calls)

    def test_presence_keeps_scope_and_does_not_consume_other_requests(self):
        from inspektor_general import material_presence as presence
        for lang, question in (
            ("SK", "Nachádza sa kyslík v atmosfére Marsu?"),
            ("SK", "Nachádza sa argón v zemskej atmosfére vždy?"),
            ("EN", "Is oxygen present in every layer of Earth's atmosphere?"),
            ("EN", "Is ozone in Earth's atmosphere?"),
            ("EN", "How much oxygen is in Earth's atmosphere?"),
            ("EN", "Are spiders invertebrates?"),
            ("EN", "Earth's atmosphere contains oxygen"),
        ):
            self.assertIsNone(presence.reply(self.app.kg_en, lang, question), question)

    def test_invertebrate_pack_uses_sourced_chain_in_both_languages(self):
        for lang, queries, labels in (
            ("sk", ("Patria pavúky medzi bezstavovce?", "Je pravda, že pavúk je bezstavovec?",
                    "Prečo je pavúk bezstavovec?", "Prečo patria pavúky medzi bezstavovce?"),
             ("pavúky", "pavúkovce", "článkonožce", "bezstavovce")),
            ("en", ("Are spiders invertebrates?", "Is it true that a spider is an invertebrate?",
                    "Why is a spider an invertebrate?", "Do spiders belong to invertebrates?"),
             ("spiders", "arachnids", "arthropods", "invertebrates")),
        ):
            for query in queries:
                with self.subTest(query=query):
                    answer = self.ask(query, lang)
                    trace = answer["audit_trace"]
                    self.assertEqual("audited", trace["verdict"], answer)
                    self.assertEqual("sourced_taxonomy_chain", trace["claims"][0]["rule_id"])
                    self.assertEqual(list(zip(labels, labels[1:])),
                                     [(e["relation"]["source"], e["relation"]["target"]) for e in trace["evidence"]])
                    self.assertIn("australian.museum/learn/animals/spiders/", answer["source_details"])
                    self.assertIn("australian.museum/learn/animals/what-are-arthropods/", answer["source_details"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_invertebrate_pack_overview_and_other_examples(self):
        for lang, overview, labels, examples in (
            ("sk", "Ktoré živočíchy patria medzi bezstavovce?", ("Článkonožce", "Mäkkýše", "Obrúčkavce"),
             ("pavúky", "mravce", "kraby", "slimáky", "chobotnice", "dážďovky", "pijavice")),
            ("en", "Which animals are invertebrates?", ("Arthropods", "Molluscs", "Annelids"),
             ("spiders", "ants", "crabs", "snails", "octopuses", "earthworms", "leeches")),
        ):
            answer = self.ask(overview, lang)
            self.assertEqual("CLASSIFICATION_OVERVIEW", answer["inspektor"]["intent"], answer)
            for label in labels + examples:
                self.assertIn(label, answer["message"])
            self.assertIn("australian.museum/learn/animals/molluscs/", answer["source_details"])
            self.assertIn("nhm.uio.no/english/collections/zoological/helminth/", answer["source_details"])
        for lang, q, length in (
            ("sk", "Je pravda, že mravec je bezstavovec?", 3),
            ("sk", "Je pravda, že slimák je bezstavovec?", 2),
            ("en", "Is it true that earthworms are invertebrates?", 2),
            ("en", "Is it true that crabs are invertebrates?", 3),
        ):
            answer = self.ask(q, lang)
            self.assertEqual("supported", answer["claim_verdict"], answer)
            self.assertEqual(length, len(answer["evidence"]))
        self.assertFalse(self.calls)

    def test_invertebrate_pack_missing_reversed_or_contradictory_evidence_fails_closed(self):
        from inspektor_general import classification_pack as pack
        nodes, sources, links, info, names = pack._load()
        for lang, query in (
            ("sk", "Je pravda, že pavúk je bezstavovec?"),
            ("en", "Is it true that spiders are invertebrates?"),
        ):
            for j in range(3):
                remaining = links[:j] + links[j+1:]
                a, b, src = links[j]
                for revised in (remaining, remaining + [[b, a, src]]):
                    with self.subTest(lang=lang, removed=j, reverse=len(revised) == len(links)):
                        with patch.object(pack, "_load", return_value=(nodes, sources, revised, info, names)):
                            answer = self.ask(query, lang)
                        self.assertEqual("unknown", answer["claim_verdict"], answer)
                        self.assertFalse(answer["evidence"], answer)
            with patch.object(pack, "_snapshot", wraps=pack._snapshot) as snapshot:
                graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                graph.relations.append({"source":nodes["arachnids"][lang.upper()][0], "relation":"is_a",
                                        "target":nodes["arthropods"][lang.upper()][0], "negated":True})
                response = self.ask(query, lang)
                self.assertEqual("unknown", response["claim_verdict"])
                self.assertIn("contradictory_evidence", response["audit_trace"]["gaps"])
                snapshot.assert_called_once()
        self.assertFalse(self.calls)

    def test_invertebrate_auditor_rejects_bad_technic_proposals(self):
        from dataclasses import replace
        from inspektor_general import classification_pack as pack

        question = "Je pravda, že pavúk je bezstavovec?"
        for forged in (("E1", "E3"), ("E2", "E1", "E3"), ("E1", "E2", "E2", "E3"),
                       ("E1", "E2", "E99"), ("E1", "E2", "E5")):
            with self.subTest(path=forged), patch.object(pack, "taxonomy_path", return_value=forged):
                answer = self.ask(question)
                self.assertEqual("unknown", answer["claim_verdict"], answer)
                self.assertEqual("rejected", answer["audit_trace"]["verdict"])
                self.assertFalse(answer["evidence"])
        labels, snapshot, disputed = pack._snapshot(pack._load(), self.app.kg_sk, "SK")
        tampered = (replace(snapshot[0], sources=()), *snapshot[1:])
        with patch.object(pack, "_snapshot", return_value=(labels, tampered, disputed)):
            answer = self.ask(question)
        self.assertIn("invalid_taxonomy", answer["audit_trace"]["gaps"])
        self.assertFalse(self.calls)

    def test_invertebrate_pack_honors_denials_and_preserves_other_question_types(self):
        deny = {"schema": "sirius.answer-denials.v1",
                "denied": [{"language":"SK", "subject":"pavúky (rad)", "predicate":"is_a", "value":"bezstavovec"}]}
        (self.root / "anti_graph.json").write_text(json.dumps(deny), encoding="utf-8")
        a = self.ask("Je pravda, že pavúk je bezstavovec?")
        self.assertEqual("unknown", a["claim_verdict"], a)
        self.assertIn("denied_by_anti_graph", a["audit_trace"]["gaps"])
        a = self.ask("Is it true that spiders are not invertebrates?", "en")
        self.assertEqual("contradicted", a["claim_verdict"], a)
        a = self.ask("Is it true that spiders are insects?", "en")
        self.assertEqual("contradicted", a["claim_verdict"], a)
        self.assertEqual("disjoint_classes", a["audit_trace"]["claims"][0]["rule_id"])
        self.assertEqual(2, len(a["audit_trace"]["evidence"]))
        # An unrelated sibling with no recorded disjointness stays unknown.
        a = self.ask("Is it true that spiders are molluscs?", "en")
        self.assertEqual("unknown", a["claim_verdict"], a)
        deny["denied"].append({"language":"EN","subject":"spider","predicate":"is_a","value":"insect"})
        (self.root / "anti_graph.json").write_text(json.dumps(deny), encoding="utf-8")
        a = self.ask("Is it true that spiders are insects?", "en")
        self.assertEqual("unknown", a["claim_verdict"], a)
        self.assertIn("denied_by_anti_graph", a["audit_trace"]["gaps"])
        a = self.ask("Koľko nôh má pavúk?")
        self.assertEqual(["8"], [c["value"] for c in a["audit_trace"]["claims"]])
        self.assertFalse(self.calls)


    def test_p003_general_context_carries_subject_and_property_across_100_entities(self):
        # 25 pairs per language, 100 distinct held-out names. Each has
        # deliberately different facts and source URLs for different aspects.
        import string
        from copy import deepcopy
        for lang in ("sk","en"):
            graph=self.app.kg_sk if lang=="sk" else self.app.kg_en
            prefix="skusobny predmet" if lang=="sk" else "test object"
            for i,ch in enumerate(string.ascii_lowercase[:25]):
                a,b=f"{prefix} a{ch}",f"{prefix} b{ch}"
                for name,tag in ((a,"alpha"),(b,"beta")):
                    for field,value in (("definition",f"{tag} definition {i}"),("materials",f"{tag} material {i}"),
                                        ("composition",f"{tag} composition {i}"),("requirements",f"{tag} needs {i}")):
                        graph.set_attribute(name,field,{"text":value,"source_url":f"https://example.test/{lang}/{tag}/{i}/{field}"})
                cases=(
                  ((f"Čo je {a}?",a,"definition","alpha definition"),("Z čoho sa vyrába?",a,"material","alpha material"),
                   (f"A {b}?",b,"material","beta material"),("Z čoho sa skladá?",b,"ingredients","beta composition"),
                   ("A čo potrebuje?",b,"requirements","beta needs"),(f"A z čoho sa vyrába {a}?",a,"material","alpha material"))
                  if lang=="sk" else
                  ((f"What is {a}?",a,"definition","alpha definition"),("What is it made of?",a,"material","alpha material"),
                   (f"And {b}?",b,"material","beta material"),("What does it consist of?",b,"ingredients","beta composition"),
                   ("And what does it need?",b,"requirements","beta needs"),(f"And what is {a} made of?",a,"material","alpha material"))
                )
                before=deepcopy((graph.entities,graph.relations))
                for q,entity,aspect,value in cases:
                    with self.subTest(q=q):
                        r=self.ask(q,lang); trace=r["audit_trace"]
                        self.assertEqual(entity,r["entity"],r)
                        self.assertEqual(aspect,trace["aspect"][1],r)
                        self.assertEqual("audited",trace["verdict"],r)
                        self.assertIn(value,r["message"])
                        self.assertNotIn("beta" if entity==a else "alpha",r["source_details"])
                self.assertEqual(before,(graph.entities,graph.relations))
        self.assertFalse(self.calls)

    def test_p003_reference_and_biology_followups_in_both_languages(self):
        for lang,qs in (
            ("sk",(("Koľko protónov má kyslík?","kyslík","atomic_number","8"),
                   ("A vodík?","vodík","atomic_number","1"),("Akú má značku?","vodík","symbol","H"),
                   ("A sodíka?","sodík","symbol","Na"))),
            ("en",(("How many protons does oxygen have?","oxygen","atomic_number","8"),
                   ("And hydrogen?","hydrogen","atomic_number","1"),("What is its symbol?","hydrogen","symbol","H"),
                   ("And sodium?","sodium","symbol","Na"))),
        ):
            for q,name,aspect,value in qs:
                with self.subTest(q=q):
                    a=self.ask(q,lang);trace=a["audit_trace"]
                    self.assertEqual(name,a["entity"],a);self.assertEqual(aspect,trace["aspect"][1])
                    self.assertEqual([value],[c["value"] for c in trace["claims"]])
                    self.assertIn("IUPAC",a["source_details"])
            graph=self.app.kg_sk if lang=="sk" else self.app.kg_en
            ka,wo=("koala","vlk") if lang=="sk" else ("koala","wolf")
            graph.set_attribute(ka,"vyskyt",{"text":"Austrália","origin":"fixture"})
            graph.set_attribute(ka,"strava",{"text":"Eukalyptus","origin":"fixture"})
            graph.set_attribute(wo,"strava",{"text":"Other diet","origin":"fixture"})
            for q,topic,aspect,value in (
                (("Kde žije koala?" if lang=="sk" else "Where does a koala live?"),ka,"habitat","Austrália"),
                (("A čím sa živí?" if lang=="sk" else "And what does it eat?"),ka,"diet","Eukalyptus"),
                (("A vlk?" if lang=="sk" else "And a wolf?"),wo,"diet","Other diet"),
            ):
                with self.subTest(q=q):
                    r=self.ask(q,lang); self.assertEqual(topic,r["entity"],r)
                    self.assertEqual(aspect,r["audit_trace"]["aspect"][1])
                    self.assertIn(value,r["message"])
        self.assertFalse(self.calls)

    def test_p003_presence_taxonomy_order_and_polar_pronouns(self):
        for lang,first,next_,expected,group,second,expected2,ordinal,planet in (
            ("sk","Nachádza sa kyslík v zemskej atmosfére?","A dusík?","dusík",
             "Patria pavúky medzi bezstavovce?","A mravce?","mravce","Ktorá planéta od Slnka je Zem?","A Mars?"),
            ("en","Is oxygen present in the Earth's atmosphere?","And nitrogen?","nitrogen",
             "Are spiders invertebrates?","And ants?","ants","Which planet from the Sun is Earth?","And Mars?"),
        ):
            self.ask(first,lang);r=self.ask(next_,lang)
            self.assertEqual("CONTEXT_FOLLOWUP",r["inspektor"]["intent"],r)
            self.assertEqual(expected,r["entity"]);self.assertEqual(["check","material_presence"],r["audit_trace"]["aspect"])
            self.assertEqual("audited",r["audit_trace"]["verdict"],r)
            self.ask(group,lang);r=self.ask(second,lang)
            self.assertEqual("CONTEXT_FOLLOWUP",r["inspektor"]["intent"],r)
            self.assertEqual(expected2,r["entity"],r)
            self.assertEqual(["check","taxonomy"],r["audit_trace"]["aspect"])
            self.assertEqual("audited",r["audit_trace"]["verdict"],r)
            graph=self.app.kg_sk if lang=="sk" else self.app.kg_en
            graph.set_attribute("mars","planet_order_from_sun",{"text":"4 fixture","origin":"fixture"})
            self.ask(ordinal,lang);r=self.ask(planet,lang)
            self.assertEqual("mars",r["entity"],r);self.assertEqual("planet_order_from_sun",r["audit_trace"]["aspect"][1])
            self.assertIn("4 fixture",r["message"])
            self.ask("Koľko protónov má kyslík?" if lang=="sk" else "How many protons does oxygen have?",lang)
            r=self.ask("Má to 8 protónov?" if lang=="sk" else "Does it have 8 protons?",lang)
            self.assertEqual("supported",r["claim_verdict"],r)
            r=self.ask("A mravec?" if lang=="sk" else "And an ant?",lang)
            self.assertEqual("CONTEXT_REQUIRED",r["inspektor"]["intent"],r)
        self.assertFalse(self.calls)

    def test_p003_new_topic_stale_approval_no_repeat_and_isolation(self):
        from copy import deepcopy
        for lang,subject,other,first,short,replace,unknown,social,yes,source,new,command in (
            ("sk","auditný pohár","auditný tanier","Čo je auditný pohár?","Z čoho sa vyrába?","A auditný tanier?",
             "Čo je neznámy model qxyz?","Ahoj","ÁNO","Odkiaľ to máš?","A z čoho sa vyrába auditný tanier?","A otvor okno?"),
            ("en","audit cup","audit plate","What is audit cup?","What is it made of?","And audit plate?",
             "What is unknown model qxyz?","Hello","YES","Show source","And what is audit plate made of?","And open a window?"),
        ):
            g=self.app.kg_sk if lang=="sk" else self.app.kg_en
            for name in (subject,other):
                g.set_attribute(name,"definition",{"text":f"definition {name}","origin":"fixture"})
                g.set_attribute(name,"materials",{"text":f"material {name}","origin":"fixture"})
            self.ask(first,lang)
            self.ask(source,lang)
            r=self.ask(short,lang);self.assertEqual(subject,r["entity"],r)
            r=self.ask(new,lang);self.assertEqual(other,r["entity"],r);self.assertIn(other,r["message"])
            self.ask(first,lang)
            # New unknown subject replaces old context, and its consent
            # cannot leak into a later incomplete query.
            prior=self.ask(unknown,lang)
            self.assertIn("Envoy",prior["message"])
            r=self.ask(short,lang)
            self.assertNotIn(subject,r["message"]);self.assertFalse((r.get("audit_trace") or {}).get("claims"))
            self.assertEqual("NEEDS_CLARIFICATION",r["status"],r)
            self.assertEqual("NO_PENDING_REQUEST",self.ask(yes,lang)["inspektor"]["intent"])
            self.ask(first,lang);self.ask(social,lang)
            r=self.ask(short,lang);self.assertFalse((r.get("audit_trace") or {}).get("claims"))
            self.assertNotIn(subject,r["message"])
            self.ask(first,lang,session="context_one");r=self.ask(short,lang,session="context_two")
            self.assertFalse((r.get("audit_trace") or {}).get("claims"))
            r=self.app.process({"input":short,"language":lang.upper(),"session_id":"context_one","channel":"cli"})
            self.assertFalse((r.get("audit_trace") or {}).get("claims"))
            self.ask(first,lang);r=self.ask(command,lang);self.assertNotEqual("CONTEXT_FOLLOWUP",r["inspektor"]["intent"],r)
            self.ask(first,lang);before=deepcopy((g.entities,g.relations))
            g.add_relation(subject,"alias",other)
            r=self.ask(short,lang);self.assertFalse((r.get("audit_trace") or {}).get("claims"))
            # Explicit new topic remains independent.
            r=self.ask(new,lang);self.assertEqual(other,r["entity"],r)
        self.assertFalse(self.calls)

    def test_p003_reference_followup_ignores_conflicting_legacy_alias(self):
        for lang,name,old,short,symbol in (
            ("sk","vápnik","Koľko protónov má vápnik?","Akú má značku?","Ca"),
            ("en","calcium","How many protons does calcium have?","What is its symbol?","Ca"),
        ):
            graph=self.app.kg_sk if lang=="sk" else self.app.kg_en
            graph.add_relation(name,"alias","unrelated topic")
            self.assertEqual(name,self.ask(old,lang)["entity"])
            r=self.ask(short,lang)
            self.assertEqual(name,r["entity"],r)
            self.assertEqual("audited",r["audit_trace"]["verdict"],r)
            self.assertTrue(any(c["value"]==symbol for c in r["audit_trace"]["claims"]),r)

    def test_p003_explicit_fact_wrappers_never_bind_old_subject(self):
        for lang,old,claim in (
            ("sk","Koľko protónov má kyslík?","Je to pravda, že Zem je tretia planéta od Slnka?"),
            ("en","How many protons does oxygen have?","Is it true that Earth is the third planet from the Sun?"),
        ):
            self.ask(old,lang)
            r=self.ask(claim,lang)
            self.assertEqual("supported",r.get("claim_verdict"),r)
            self.assertIn(r.get("entity"),("Zem","zem","Earth","earth"))
            self.assertNotIn("oxygen",r["message"].lower())
            self.assertNotIn("kyslík",r["message"].lower())

    def test_p003_direct_relations_requery_new_subject_not_previous_proof(self):
        for lang,a,b,c,pred,ask,follow in (
            ("sk","auditný rotor","auditná páka","auditný lis","používa","Používa auditný rotor auditnú páku?","A auditný lis?"),
            ("en","audit rotor","audit lever","audit press","uses","Does audit rotor use audit lever?","And audit press?"),
        ):
            graph=self.app.kg_sk if lang=="sk" else self.app.kg_en
            graph.add_relation(a,pred,b);graph.find_relation(a,pred,b)["source_url"]="https://example.test/first"
            graph.add_relation(c,pred,b);graph.find_relation(c,pred,b)["source_url"]="https://example.test/second"
            self.assertEqual("supported",self.ask(ask,lang)["claim_verdict"])
            r=self.ask(follow,lang);self.assertEqual("CONTEXT_FOLLOWUP",r["inspektor"]["intent"],r)
            self.assertEqual("supported",r["claim_verdict"],r);self.assertEqual(c,r["entity"],r)
            self.assertIn("https://example.test/second",r["source_details"]);self.assertNotIn("https://example.test/first",r["source_details"])
            graph.find_relation(c,pred,b)["negated"]=True
            self.assertEqual("supported",self.ask(ask,lang)["claim_verdict"])
            self.assertEqual("contradicted",self.ask(follow,lang)["claim_verdict"])
        self.assertFalse(self.calls)

    def test_short_count_followup_requeries_new_entity_and_source(self):
        for lang, first, spider, ant in (
            ("sk", "Koľko nôh má mravec?", "A pavúk?", "A čo mravec?"),
            ("sk", "Kolko noh ma mravec?", "A pavuk?", "A mravec?"),
            ("en", "How many legs does an ant have?", "And a spider?", "What about the ant?"),
        ):
            with self.subTest(lang=lang, spider=spider):
                for query, count, source, absent in (
                    (first, "6", "Texas Parks", "Australian Museum"),
                    (spider, "8", "Australian Museum", "Texas Parks"),
                    (ant, "6", "Texas Parks", "Australian Museum"),
                ):
                    answer = self.ask(query, lang)
                    trace = answer["audit_trace"]
                    self.assertEqual(["what", "leg_count"], trace["aspect"], answer)
                    self.assertEqual([count], [item["value"] for item in trace["claims"]], answer)
                    self.assertIn(source, answer["source_details"])
                    self.assertNotIn(absent, answer["source_details"])
                    if query != first:
                        self.assertEqual("CONTEXT_FOLLOWUP", answer["inspektor"]["intent"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_short_count_followup_requires_immediate_context_and_new_evidence(self):
        sessions = ("control", "different")
        for lang, first, follow, unsupported, social in (
            ("sk", "Koľko nôh má mravec?", "A pavúk?", "A neznámy model?", "Ahoj"),
            ("en", "How many legs does an ant have?", "And a spider?", "What about an unknown model?", "Hello"),
        ):
            with self.subTest(lang=lang):
                self.ask(first, lang, session=sessions[0])
                isolated = self.ask(follow, lang, session=sessions[1])
                self.assertNotEqual("CONTEXT_FOLLOWUP", isolated["inspektor"]["intent"])
                self.assertFalse((isolated.get("audit_trace") or {}).get("claims"))
                gap = self.ask(unsupported, lang, session=sessions[0])
                self.assertEqual("CONTEXT_FOLLOWUP", gap["inspektor"]["intent"], gap)
                self.assertFalse((gap.get("audit_trace") or {}).get("claims"))
                self.assertNotIn("Texas Parks", gap["source_details"])
                self.ask(first, lang, session=sessions[0])
                self.ask(social, lang, session=sessions[0])
                stale = self.ask(follow, lang, session=sessions[0])
                self.assertNotEqual("CONTEXT_FOLLOWUP", stale["inspektor"]["intent"])
                self.ask(first, lang, session=sessions[0])
                self.ask("Čo je pavúk?" if lang == "sk" else "What is a spider?", lang, session=sessions[0])
                different = self.ask(follow, lang, session=sessions[0])
                # A03 now gives the spider an audited definition. A new
                # subject may inherit that definition, never the older count.
                if different["inspektor"]["intent"]=="CONTEXT_FOLLOWUP":
                    self.assertEqual(["what","definition"],different["context_binding"]["aspect"],different)
                    self.assertFalse(any(c["predicate"]=="leg_count" for c in (different.get("audit_trace") or {}).get("claims",())),different)
        self.assertFalse(self.calls)

    def test_short_count_followup_keeps_source_inspection_but_not_cross_language_or_channel(self):
        ant = "Koľko nôh má mravec?"
        follow = "A pavúk?"
        self.ask(ant)
        en = self.ask("And a spider?", "en")
        self.assertNotEqual("CONTEXT_FOLLOWUP", en["inspektor"]["intent"])
        cli = self.app.process({"input": follow, "language": "SK", "session_id": "user", "channel": "cli"})
        self.assertNotEqual("CONTEXT_FOLLOWUP", cli["inspektor"]["intent"])
        source = self.ask("Odkiaľ to vieš?")
        self.assertEqual("PROVENANCE", source["inspektor"]["intent"], source)
        self.assertIn("Texas Parks", source["message"])
        result = self.ask(follow)
        self.assertEqual("CONTEXT_FOLLOWUP", result["inspektor"]["intent"])
        self.assertIn("Australian Museum", result["source_details"])
        self.assertFalse(self.calls)

    def test_short_count_followup_carries_the_property_not_just_leg_count(self):
        for lang, first, follow in (
            ("sk", "Koľko kolies má osobné auto?", "A pavúk?"),
            ("en", "How many wheels does a passenger car have?", "And a spider?"),
        ):
            self.ask(first, lang)
            answer = self.ask(follow, lang)
            self.assertEqual("CONTEXT_FOLLOWUP", answer["inspektor"]["intent"], answer)
            self.assertEqual("wheel_count", answer["question"]["aspect"], answer)
            self.assertFalse((answer.get("audit_trace") or {}).get("claims"))
        self.assertFalse(self.calls)

    def test_passenger_car_typical_road_wheels_offline_with_scope_and_source(self):
        for lang, query, entity, word in (
            ("sk", "Koľko kolies má osobné auto?", "osobné auto", "bez rezervy a prívesu"),
            ("sk", "Kolko kolies ma osobne auto?", "osobné auto", "bez rezervy a prívesu"),
            ("sk", "Koľko kolies osobné auto má?", "osobné auto", "bez rezervy a prívesu"),
            ("en", "How many wheels does a passenger car have?", "passenger car", "excluding the spare and any trailer"),
            ("en", "What is the number of wheels on the passenger car?", "passenger car", "excluding the spare and any trailer"),
        ):
            with self.subTest(query=query):
                answer = self.ask(query, lang)
                trace = answer["audit_trace"]
                self.assertEqual("audited", trace["verdict"], answer)
                self.assertEqual(entity, trace["resolved_entity"], answer)
                self.assertEqual(["4"], [claim["value"] for claim in trace["claims"]], answer)
                self.assertIn(word, answer["message"])
                self.assertIn("iowadot.gov/travel-tools/maps/map-data/traffic-counting", answer["source_details"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_passenger_car_count_is_not_inherited_by_other_vehicles_or_combinations(self):
        for lang, query in (
            ("sk", "Koľko kolies má auto?"),
            ("sk", "Koľko kolies má vozidlo?"),
            ("sk", "Koľko kolies má osobné auto s prívesom?"),
            ("sk", "Koľko sedadiel má osobné auto?"),
            ("sk", "Koľko kolies má kamion?"),
            ("en", "How many wheels does a car have?"),
            ("en", "How many wheels does a vehicle have?"),
            ("en", "How many wheels does a passenger car with a trailer have?"),
            ("en", "How many seats does a passenger car have?"),
            ("en", "How many wheels does a truck have?"),
        ):
            with self.subTest(query=query):
                answer = self.ask(query, lang)
                self.assertFalse(answer.get("audit_trace", {}).get("claims"), answer)
        self.assertFalse(self.calls)

    def test_selected_count_online_uses_only_exact_article_after_new_consent(self):
        self._meaning_fixture("en", "Crane", "Crane (vehicle)", "Crane (bird)", "equipment",
                              "A crane is a lifting vehicle. The crane has four wheels.")
        def select():
            self.ask("What is a crane?", "en")
            menu = self.ask("YES", "en")
            self.assertIn("Crane (vehicle)", menu["message"], menu)
            sel = self.ask("Crane (vehicle)", "en")
            self.assertEqual("ENVOY_MEANING_APPROVAL", sel["inspektor"]["intent"], sel)
            self.assertIn(self.ask("YES", "en")["inspektor"]["intent"],("ENVOY_MEANING_ANSWER","ENVOY_WRITE_CONFIRMATION"))
        select()
        before = len(self.calls)
        q = "How many wheels does it have?"
        offer = self.ask(q, "en")
        self.assertEqual("ENVOY_MEANING_COUNT_APPROVAL", offer["inspektor"]["intent"], offer)
        self.assertIn("Crane (vehicle)", offer["message"])
        self.assertEqual(before, len(self.calls))
        self.assertEqual("NO_PENDING_REQUEST", self.ask("YES", "en", session="other")["inspektor"]["intent"])
        cancel = self.ask("NO", "en")
        self.assertEqual("ENVOY_MEANING_COUNT_CANCELLED", cancel["inspektor"]["intent"])
        self.assertEqual(before, len(self.calls))
        self.ask("How many wheels does a crane have?", "en")
        result = self.ask("YES", "en")
        self.assertEqual("ENVOY_MEANING_COUNT_ANSWER", result["inspektor"]["intent"], result)
        self.assertIn(": 4.", result["message"])
        self.assertIn("The crane has four wheels.", result["source_details"])
        self.assertIn("en.wikipedia.org/wiki/Crane", result["source_details"])
        self.assertEqual([["Crane (vehicle)"]], [p.get("titles") for _, p in self.calls[before:]])
        self.assertFalse((self.root / "en.json").exists())
        self.ask(q, "en")
        before = len(self.calls)
        self.ask("What is water?", "en")
        self.assertEqual("NO_PENDING_REQUEST", self.ask("YES", "en")["inspektor"]["intent"])
        self.assertEqual(before, len(self.calls))

    def test_online_count_requires_exact_subject_and_no_conflicting_numbers(self):
        from runtime5.envoy_aspects import count_evidence
        for excerpt in ("A crane has twenty seats.", "A truck has four wheels.",
                        "A crane has four wheels in some configurations.",
                        "A crane has four wheels. A crane has six wheels."):
            self.assertIsNone(count_evidence("Crane (vehicle)", excerpt, "wheel_count", "EN"), excerpt)
        evidence = count_evidence("Pavúky (rad)", "Pavúky majú štyri páry kráčavých nôh.", "leg_count", "SK")
        self.assertEqual(8, evidence["value"])
        self.assertEqual(4, evidence["pairs"])

    def test_other_selected_sense_does_not_get_animal_count(self):
        # Exercise the remote meaning workflow when the local classification pack is unavailable.
        missing=patch("inspektor_general.classification_pack._load",return_value=None)
        missing.start()
        self.addCleanup(missing.stop)
        self._meaning_fixture("sk", "Pavúk", "Pavúky (rad)", "Pavúk (pieseň)", "príslušník radu",
                              "Pavúky sú skupina živočíchov.")
        self.records["sk", "pavúk (pieseň)"] = page("Pavúk (pieseň)", "Pavúk je názov hudobnej skladby.", "sk")
        self.ask("Čo je pavúk?")
        self.ask("ÁNO")
        self.ask("Pieseň")
        self.assertIn(self.ask("ÁNO")["inspektor"]["intent"],("ENVOY_MEANING_ANSWER","ENVOY_WRITE_CONFIRMATION"))
        answer = self.ask("Koľko nôh má pavúk?")
        self.assertEqual("ENVOY_MEANING_COUNT_APPROVAL", answer["inspektor"]["intent"], answer)
        self.assertIn("Pavúk (pieseň)", answer["message"])
        self.assertEqual("ENVOY_MEANING_COUNT_NO_EVIDENCE", self.ask("ÁNO")["inspektor"]["intent"])

    def test_source_persists_through_restart_and_source_view_is_offline(self):
        sources = (
            ("sk", "Čo je sneh?", "Sneh", page("Sneh", "Sneh tvoria ľadové kryštály.")),
            ("en", "What is frost?", "Frost", page("Frost", "Frost is a layer of ice crystals.", "en")),
            ("en", "What is mist cloud?", "Mist cloud", page("Mist cloud", "A mist cloud consists of suspended water droplets.", "en")),
        )
        for lang, query, lookup, record in sources:
            with self.subTest(query=query):
                self.records[lang, lookup.casefold()] = record
                if lookup != record["title"]:
                    self.redirects[lang, lookup.casefold()] = record["title"]
                immediate = self.accepted(query, lang)
                self.assertIn(immediate["status"],("OK","PARTIAL"),immediate)
                self.assertEqual("audited",immediate["audit_trace"]["verdict"])
                self.assertIn(record["canonicalurl"], immediate["source_details"])
                self.assertIn(record["title"], immediate["source_details"])
                old_calls = len(self.calls)
                self.app = self.runtime()
                with patch("runtime5.envoy_execution_layer_5.requests.get", side_effect=AssertionError("offline")):
                    offline = self.ask(query, lang)
                    self.assertIn(record["canonicalurl"], offline["source_details"])
                    self.assertIn(record["title"], offline["source_details"])
                    shown = self.ask("Show source" if lang == "en" else "Aký je zdroj?", lang)
                    self.assertEqual(offline["source_details"], shown["source_details"])
                self.assertEqual(len(self.calls), old_calls)

    def test_unknown_definition_does_not_substitute_a_different_initial(self):
        for lang, asked, other, definition, questions in (
            ("sk", "Zmrzlina", "omrzlina", "Zmrzlina je mrazený dezert.",
             ("CO JE ZMRZLINA?", "Čo je zmrzlina?")),
            ("en", "Fleet", "sleet", "A fleet is a group of ships.",
             ("WHAT IS A FLEET?", "What is a fleet?")),
        ):
            with self.subTest(lang=lang):
                graph = self.app.kg_sk if lang == "sk" else self.app.kg_en
                graph.add_entity(other, {"definition_brief": "Local record for a different subject."})
                self.records[lang, asked.casefold()] = page(asked, definition, lang)
                yes, no = ("ÁNO", "NIE") if lang == "sk" else ("YES", "NO")
                before = len(self.calls)
                for q in questions:
                    offer = self.ask(q, lang)
                    self.assertIn(f"[{yes}/{no}]", offer["message"], offer)
                    self.assertIn(asked.casefold(), offer["message"].casefold(), offer)
                    self.assertNotIn(other, offer["message"].casefold(), offer)
                    self.assertEqual(len(self.calls), before)
                    self.ask(no, lang)
                    self.assertEqual(len(self.calls), before)
                self.ask(questions[0], lang)
                preview = self.ask(yes, lang)
                self.assertEqual("pending_confirmation", preview["status"], preview)
                result = self.ask(yes, lang)
                self.assertIn(result["status"],("OK","PARTIAL"),result)
                self.assertEqual("audited",result["audit_trace"]["verdict"])
                self.assertIn(definition, result["message"])
                titles = [p["titles"][0].casefold() for _, p in self.calls[before:] if "titles" in p]
                self.assertEqual([asked.casefold()], titles)
                self.app = self.runtime()
                offline = self.ask(questions[1], lang)
                self.assertIn(definition, offline["message"], offline)
                self.assertEqual(asked.casefold(), offline["entity"].casefold())
                exact = self.ask(("Čo je " if lang == "sk" else "What is ") + other + "?", lang)
                self.assertIn("Local record for a different subject", exact["message"], exact)

    def test_exact_definition_allows_bounded_complete_long_first_sentence(self):
        for lang, name, query in (
            ("sk", "Zmrzlina", "Čo je zmrzlina?"),
            ("en", "Frozen dessert", "What is a frozen dessert?"),
        ):
            with self.subTest(lang=lang):
                lead = (name + " je druh dezertu (" + "ohraničený príklad; " * 31 + "posledný údaj)." if lang=="sk" else
                        name + " is described by (" + "a bounded example; " * 34 + "the final qualifier).")
                self.assertTrue(450 < len(lead) <= 750)
                self.records[lang, name.casefold()] = page(name, lead + " Unfinished tail", lang)
                answer = self.accepted(query, lang)
                self.assertIn(answer["status"],("OK","PARTIAL"),answer)
                self.assertEqual("audited",answer["audit_trace"]["verdict"])
                self.assertIn(lead, answer["message"], answer)
                self.assertNotIn("Unfinished tail", answer["message"])
                self.app = self.runtime()
                self.assertIn(lead, self.ask(query, lang)["message"])

    def test_long_definition_without_a_safe_boundary_is_not_saved(self):
        for title, text in (
            ("Overlong opening", "This example mentions " + "many topics; " * 65 + "a final topic."),
            ("Broken opening", "The example begins (" + "many topics; " * 45 + "but leaves it open."),
        ):
            with self.subTest(title=title):
                self.records["en", title.casefold()] = page(title, text, "en")
                answer = self.accepted("What is " + title + "?", "en")
                self.assertEqual("NOT_FOUND", answer["status"], answer)
                self.assertNotIn(title.casefold(), self.app.kg_en.entities)
                self.assertFalse((self.root / "en.json").exists())

    def test_frostbite_procedure_is_offline_and_clears_old_consent(self):
        for lang, query, entity in (
            ("sk", "CO ROBIŤ PRI OMRZLINE?", "omrzlina"),
            ("sk", "Co robit pri omrzlinach?", "omrzlina"),
            ("sk", "Čo mám robiť pri omrzlinách?", "omrzlina"),
            ("sk", "Prvá pomoc pri omrzline?", "omrzlina"),
            ("en", "What should I do about frostbite?", "frostbite"),
            ("en", "What should I do if someone has frostbite?", "frostbite"),
            ("en", "First aid for frostbite?", "frostbite"),
        ):
            with self.subTest(query=query):
                prior = self.ask("What is an unknown model?" if lang == "en" else "Čo je neznámy model?", lang)
                self.assertEqual("ENVOY_PROPOSAL", prior["status"])
                answer = self.ask(query, lang)
                self.assertEqual("PROCEDURE_QUESTION", answer["inspektor"]["intent"], answer)
                self.assertEqual("OK", answer["status"], answer)
                self.assertEqual(entity, answer["entity"])
                self.assertIn("medical help" if lang == "en" else "zdravotnú pomoc", answer["message"])
                self.assertIn("emergency number" if lang == "en" else "tiesňovú linku", answer["message"])
                self.assertIn("https://www.nhs.uk/conditions/frostbite/", answer["source_details"])
                self.assertEqual("NO_PENDING_REQUEST", self.ask("YES" if lang == "en" else "ÁNO", lang)["inspektor"]["intent"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_wound_bleeding_questions_take_priority_and_use_reviewed_source(self):
        for lang, query in (
            ("sk", "AKO ZASTAVIT KRVACANIE?"),
            ("sk", "Čo robiť pri krvácaní?"),
            ("sk", "CO ROBIT PRI KRVACANI Z RANY?"),
            ("sk", "Čo mám robiť pri silnom krvácaní?"),
            ("en", "How do I stop bleeding?"),
            ("en", "What should I do about severe bleeding from a wound?"),
            ("en", "First aid for a bleeding wound?"),
        ):
            with self.subTest(query=query):
                prior = self.ask("What is an unknown model?" if lang == "en" else "Čo je neznámy model?", lang)
                self.assertEqual("ENVOY_PROPOSAL", prior["status"])
                answer = self.ask(query, lang)
                self.assertEqual("OK", answer["status"], answer)
                self.assertEqual("PROCEDURE_QUESTION", answer["inspektor"]["intent"], answer)
                message = answer["message"]
                self.assertLess(message.index("emergency number" if lang == "en" else "tiesňovú linku"),
                                message.index("press firmly" if lang == "en" else "nepretržite tlač"))
                self.assertIn("press around" if lang == "en" else "po jeho stranách", message)
                self.assertNotIn("Technologick", message)
                self.assertIn("https://www.redcross.org/", answer["source_details"])
                self.assertEqual("NO_PENDING_REQUEST", self.ask("YES" if lang == "en" else "ÁNO", lang)["inspektor"]["intent"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_nosebleed_guidance_is_offline_and_distinct_from_wound_care(self):
        for lang, query in (
            ("sk", "Ako zastaviť krvácanie z nosa?"),
            ("sk", "AKO ZASTAVIT KRVACANIE Z NOSA?"),
            ("sk", "Čo robiť pri krvácaní z nosa?"),
            ("sk", "Čo robiť, keď mi tečie krv z nosa?"),
            ("sk", "Prvá pomoc pri krvácaní z nosa?"),
            ("en", "How do I stop a nosebleed?"),
            ("en", "How to stop bleeding from the nose?"),
            ("en", "First aid for a nosebleed?"),
            ("en", "What should I do if I have a nosebleed?"),
            ("en", "My nose is bleeding"),
        ):
            with self.subTest(query=query):
                prior = self.ask("What is an unknown model?" if lang == "en" else "Čo je neznámy model?", lang)
                self.assertEqual("ENVOY_PROPOSAL", prior["status"])
                answer = self.ask(query, lang)
                self.assertEqual("OK", answer["status"], answer)
                self.assertEqual("PROCEDURE_QUESTION", answer["inspektor"]["intent"], answer)
                self.assertEqual("nosebleed" if lang == "en" else "krvácanie z nosa", answer["entity"])
                self.assertIn("bend forward" if lang == "en" else "predkloň", answer["message"])
                self.assertIn("10 to 15 minutes" if lang == "en" else "10 až 15 minút", answer["message"])
                self.assertIn("urgent medical help" if lang == "en" else "urgentnú zdravotnú pomoc", answer["message"])
                self.assertNotIn("gauze" if lang == "en" else "gázou", answer["message"])
                self.assertIn("https://www.nhs.uk/conditions/nosebleed/", answer["source_details"])
                self.assertEqual("NO_PENDING_REQUEST", self.ask("YES" if lang == "en" else "ÁNO", lang)["inspektor"]["intent"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_nosebleed_definition_and_cause_are_not_first_aid_procedures(self):
        from inspektor_general.controller import normalize
        from inspektor_general.procedure_questions import first_aid_reply

        for lang, query in (
            ("SK", "Čo je krvácanie z nosa?"),
            ("SK", "Prečo mi tečie krv z nosa?"),
            ("EN", "What is a nosebleed?"),
            ("EN", "Why is my nose bleeding?"),
        ):
            with self.subTest(query=query):
                self.assertIsNone(first_aid_reply(normalize(query), lang))

    def test_adult_cpr_and_aed_are_sourced_offline_and_take_priority(self):
        for lang, query in (
            ("sk", "AKO RESUSCITOVAT CLOVEKA?"),
            ("sk", "Ako mám resuscitovať dospelého?"),
            ("sk", "Ako použiť AED?"),
            ("sk", "Čo robiť pri zástave srdca?"),
            ("sk", "Nereaguje a nedýcha normálne, čo mám robiť?"),
            ("sk", "Človek nereaguje, len lapá po dychu."),
            ("en", "How do I perform CPR on an adult?"),
            ("en", "How do I use an AED?"),
            ("en", "What should I do about cardiac arrest?"),
            ("en", "Someone is unresponsive and not breathing normally, what should I do?"),
            ("en", "He is unresponsive and only gasping."),
            ("en", "My father is unresponsive and is not breathing normally."),
            ("en", "They are unresponsive and aren’t breathing normally."),
        ):
            with self.subTest(query=query):
                prior = self.ask("What is an unknown model?" if lang == "en" else "Čo je neznámy model?", lang)
                self.assertEqual("ENVOY_PROPOSAL", prior["status"])
                answer = self.ask(query, lang)
                self.assertEqual("PROCEDURE_QUESTION", answer["inspektor"]["intent"], answer)
                self.assertEqual("OK", answer["status"], answer)
                self.assertEqual("adult CPR" if lang == "en" else "resuscitácia dospelého", answer["entity"])
                msg = answer["message"]
                self.assertIn("emergency number" if lang == "en" else "tiesňovú linku", msg.split(".")[0])
                self.assertIn("100 to 120" if lang == "en" else "100 až 120", msg)
                self.assertIn("AED", msg)
                self.assertIn("erc.edu/media/wrhj5sye/gl2025-04-bls-e.pdf", answer["source_details"])
                self.assertEqual("NO_PENDING_REQUEST", self.ask("YES" if lang == "en" else "ÁNO", lang)["inspektor"]["intent"])
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_cpr_does_not_apply_adult_compressions_to_children_or_normal_breathing(self):
        for lang, query in (
            ("sk", "Ako resuscitovať dieťa?"),
            ("sk", "Dieťa nereaguje a nedýcha."),
            ("sk", "Nereaguje, ale dýcha normálne."),
            ("en", "How to do CPR on a baby?"),
            ("en", "The child is unresponsive and not breathing."),
            ("en", "She is unresponsive but breathing normally."),
        ):
            with self.subTest(query=query):
                answer = self.ask(query, lang)
                self.assertEqual("PROCEDURE_QUESTION", answer["inspektor"]["intent"], answer)
                self.assertIn("emergency number" if lang == "en" else "tiesňovú linku", answer["message"])
                self.assertNotIn("100", answer["message"])
        self.assertFalse(self.calls)


    def test_p0_urgent_report_and_first_aid_intent_cancel_pending_offline(self):
        cases = {
            "heart": {
                "sk": ["Ako postupovať pri infarkte?", "Čo robiť pri infarkte?",
                       "Čo mám robiť pri podozrení na infarkt?", "Prvá pomoc pri infarkte myokardu",
                       "Čo robiť, keď má infarkt?", "Mám infarkt!", "Otec má infarkt.",
                       "Pomoc! mama má infarkt", "Ako pomôcť pri srdcovom infarkte",
                       "Čo treba robiť v prípade infarktu?", "Čo robiť keď dostala infarkt?",
                       "Čo mám robiť pri srdcovom infarkte?"],
                "en": ["What should I do in a heart attack?", "What should I do for a heart attack?",
                       "First aid for suspected heart attack", "What to do in case of heart attack?",
                       "What should I do if someone has a heart attack?", "I am having a heart attack.",
                       "My father is having a heart attack", "Help! My dad has a heart attack",
                       "How should I respond to a heart attack?", "What do I do if I have a heart attack?",
                       "He may be having a myocardial infarction", "What should we do about a suspected heart attack?"],
                "source": "https://www.nhs.uk/conditions/heart-attack/",
            },
            "stroke": {
                "sk": ["Čo robiť pri mozgovej príhode?", "Ako postupovať pri porážke?",
                       "Prvá pomoc pri cievnej mozgovej príhode", "Čo robiť pri podozrení na mozgovú príhodu?",
                       "Mama má mozgovú príhodu.", "Čo robiť keď niekto dostal porážku?",
                       "Pomoc! Otec má mŕtvicu.", "Čo mám robiť v prípade porážky?",
                       "Čo treba robiť pri podozrení na cievnu mozgovú príhodu?", "Mám porážku!"],
                "en": ["What should I do for a stroke?", "First aid for a stroke", "What to do in case of stroke",
                       "What should I do if someone has a stroke?", "I am having a stroke.",
                       "My mother may be having a stroke", "Help! My father is having a stroke",
                       "What should we do about suspected stroke?", "How do I help with a stroke?",
                       "What to do in a cerebrovascular accident?"],
                "source": "https://www.nhs.uk/conditions/stroke/symptoms/",
            },
            "child": {
                "sk": ["Čo robiť keď dieťa nedýcha?", "Čo mám robiť, keď moje dieťa nedýcha?",
                       "Dieťa nedýcha!", "Bábätko nedýcha normálne", "Syn prestal dýchať",
                       "Dcéra prestala dýchať", "Pomoc! dojča nedýcha", "Dieťa nereaguje a nedýcha.",
                       "Čo robiť, ak novorodenec nedýcha?", "DIEŤA NEDÝCHA NORMÁLNE",
                       "Dieťa nereaguje, ale dýcha normálne.", "Čo robiť, keď dieťa je v bezvedomí a dýcha normálne?",
                       "Dieťa nedýcha a nereaguje", "Čo robiť, keď dieťa nereaguje?",
                       "Bábätko sa nedá zobudiť", "Moja dcéra nemôže dýchať", "Čo robiť ak dieťa prestáva dýchať?"],
                "en": ["What should I do when a child is not breathing?", "My child isn't breathing.",
                       "The baby is not breathing normally", "My son stopped breathing!",
                       "Help! My daughter cannot breathe", "What should I do if the infant has stopped breathing?",
                       "The child is unresponsive and not breathing.", "What to do if a newborn is not breathing?",
                       "The toddler is only gasping.", "My boy can't breathe",
                       "The child is unresponsive but breathing normally.",
                       "What should I do when my baby is unconscious and breathing normally?",
                       "A child stops breathing", "My child is not breathing and is unresponsive",
                       "What should I do if my baby is unresponsive?", "My toddler won't wake up",
                       "My child is unconscious"],
                "source": "https://www.resus.org.uk/professional-library/2025-resuscitation-guidelines/paediatric-basic-life-support-guidelines",
            },
            "unknown": {
                "sk": ["Niekto nedýcha", "Čo robiť keď človek nedýcha?", "Nedýcha!"],
                "en": ["Someone is not breathing", "What should I do if someone has stopped breathing?", "He isn't breathing"],
                "source": "https://www.erc.edu/media/wrhj5sye/gl2025-04-bls-e.pdf",
            }
        }
        before_sk = deepcopy(self.app.kg_sk.entities), deepcopy(self.app.kg_sk.relations)
        before_en = deepcopy(self.app.kg_en.entities), deepcopy(self.app.kg_en.relations)
        for kind, group in cases.items():
            for lang in ("sk", "en"):
                for query in group[lang]:
                    with self.subTest(kind=kind, lang=lang, query=query):
                        prior = self.ask("What is an unknown model?" if lang == "en" else "Čo je neznámy model?", lang)
                        self.assertEqual("ENVOY_PROPOSAL", prior["status"])
                        answer = self.ask(query, lang)
                        self.assertEqual("PROCEDURE_QUESTION", answer["inspektor"]["intent"], answer)
                        self.assertEqual("OK", answer["status"], answer)
                        self.assertIn("emergency number" if lang == "en" else "tiesňovú linku", answer["message"].split(".")[0])
                        self.assertIn(group["source"], answer["source_details"])
                        self.assertNotIn("[YES/NO]", answer["message"])
                        self.assertNotIn("[ÁNO/NIE]", answer["message"])
                        if kind in ("child", "unknown"):
                            self.assertNotIn("100 to 120", answer["message"])
                            self.assertNotIn("100 až 120", answer["message"])
                        if "breathing normally" in query and "unresponsive but" in query or "dýcha normálne" in query and "nereaguje, ale" in query.lower():
                            self.assertIn("do not start chest compressions" if lang == "en" else "nezačínaj stláčanie hrudníka", answer["message"])
                        self.assertEqual("NO_PENDING_REQUEST", self.ask("YES" if lang == "en" else "ÁNO", lang)["inspektor"]["intent"])
        self.assertEqual(before_sk, (self.app.kg_sk.entities, self.app.kg_sk.relations))
        self.assertEqual(before_en, (self.app.kg_en.entities, self.app.kg_en.relations))
        self.assertFalse(self.calls)
        self.assertFalse((self.root / "sk.json").exists())
        self.assertFalse((self.root / "en.json").exists())

    def test_p0_educational_and_nonmedical_questions_not_emergency(self):
        from inspektor_general.controller import normalize
        from inspektor_general.procedure_questions import first_aid_reply
        for lang, questions in {
            "SK": ["Čo je infarkt?", "Čo je mozgová príhoda?", "Prečo vzniká infarkt?",
                   "Aké sú príznaky infarktu?", "Mám termín po infarkte.", "Pred rokom som mala porážku.",
                   "Ako sa vyrába sklo?", "Ako pripraviť šalát?", "Ako oživiť firmu?",
                   "Dieťa dýcha normálne.", "Čo znamená slovo infarkt?", "Infarkt", "Porážka"],
            "EN": ["What is a heart attack?", "What is a stroke?", "Why do heart attacks occur?",
                   "What are symptoms of a stroke?", "I had a stroke last year.", "How do I cook soup?",
                   "How do I repair a laptop?", "How do I revive an old laptop?",
                   "The child is breathing normally.", "What does heart attack mean?", "Heart attack", "Stroke",
                   "My child is not breathing through their nose.", "What is a swimming stroke?"],
        }.items():
            for query in questions:
                with self.subTest(lang=lang, query=query):
                    self.assertIsNone(first_aid_reply(normalize(query), lang))

    def test_cpr_does_not_intercept_definitions_or_metaphors(self):
        from inspektor_general.controller import normalize
        from inspektor_general.procedure_questions import first_aid_reply

        for lang, query in (
            ("SK", "Čo je resuscitácia?"),
            ("SK", "Čo je AED?"),
            ("SK", "Ako oživiť firmu?"),
            ("EN", "What is CPR?"),
            ("EN", "What is an AED?"),
            ("EN", "How do I revive an old laptop?"),
        ):
            with self.subTest(query=query):
                self.assertIsNone(first_aid_reply(normalize(query), lang))

    def test_wound_pressure_not_returned_for_other_kinds_of_bleeding(self):
        for lang, query in (
            ("sk", "Čo robiť pri vnútornom krvácaní?"),
            ("en", "What should I do about internal bleeding?"),
            ("sk", "Ako zastaviť vnútorné krvácanie?"),
            ("en", "How to stop internal bleeding?"),
        ):
            with self.subTest(query=query):
                answer = self.ask(query, lang)
                self.assertEqual("NOT_FOUND", answer["status"], answer)
                self.assertNotIn("redcross.org", answer["source_details"])
        self.assertFalse(self.calls)

    def test_procedure_is_not_a_definition_or_manufacture_query(self):
        self.app.kg_sk.add_entity("omrzlina", {"definition_brief": "Local definition of frostbite."})
        definition = self.ask("Čo je omrzlina?")
        self.assertIn("Local definition", definition["message"])
        make = self.ask("Z čoho sa vyrába syr?")
        self.assertNotEqual("PROCEDURE_QUESTION", make["inspektor"]["intent"])
        self.assertEqual("material", make["question"]["aspect"], make)
        for lang, query in (("sk", "Čo robiť pri poruche stroja?"),
                            ("en", "What should I do about an unknown injury?")):
            answer = self.ask(query, lang)
            self.assertEqual("PROCEDURE_QUESTION", answer["inspektor"]["intent"], answer)
            self.assertEqual("NOT_FOUND", answer["status"], answer)
            self.assertNotIn("NHS", answer["source_details"])
        self.assertFalse(self.calls)

    def test_ambiguity_never_writes_or_chooses_first_sense(self):
        cases = (
            ("sk", "Meniskus", "Meniskus môže byť: útvar alebo optický pojem."),
            ("sk", "Koleno", "Koleno má niekoľko významov a odkazov na ďalšie stránky."),
            ("sk", "Komunita", "Spoločenstvo môže označovať: viac rôznych skupín."),
            ("en", "Bass", "Bass may refer to: a fish or a musical term."),
            ("en", "Seal", "Seal designates several meanings."),
            ("en", "Mercury", "Mercury may refer to: a planet or a chemical element."),
        )
        for lang, name, extract in cases:
            with self.subTest(name=name):
                self.records[lang, name.casefold()] = page(name, extract, lang, ambiguous=True)
                self.results[lang, name.casefold()] = [name + " (music)", name]
                query = ("What is " if lang == "en" else "Čo je ") + name + "?"
                result = self.accepted(query, lang)
                self.assertEqual("NEEDS_CLARIFICATION", result["status"], result)
                self.assertFalse((self.root / (lang + ".json")).exists())
                self.assertNotIn(name.casefold(), (self.app.kg_en if lang == "en" else self.app.kg_sk).entities)

    def test_qualified_definition_and_named_section_not_whole_parent(self):
        fixtures = (
            ("sk", "Čo je meniskus na kolene?", "Meniskus (anatómia)", None, "chrupka"),
            ("en", "What is meniscus in the knee?", "Meniscus (anatomy)",
             page("Meniscus (anatomy)", "A meniscus is a fibrocartilage structure of the knee.", "en"), "fibrocartilage"),
            ("sk", "Čo je prizma v optike?", "Prizma (optika)",
             page("Prizma (optika)", "Prizma je optický hranol, ktorý láme svetlo."), "hranol"),
            ("en", "What is bass in music?", "Bass (music)",
             page("Bass (music)", "Bass denotes tones in the lowest range.", "en"), "lowest range"),
        )
        for lang, query, title, source, needle in fixtures:
            with self.subTest(query=query):
                source = source or page("Kolenný kĺb", "NESPRÁVNA TÉMA.\n== Meniskus ==\nMeniskus je chrupka v kolennom kĺbe.\n== Iná časť ==\nNESPRÁVNA TÉMA.")
                self.records[lang, title.casefold() if lang != "sk" or "meniskus" not in query else "kolenný kĺb"] = source
                result = self.accepted(query, lang)
                self.assertIn(result["status"],("OK","PARTIAL"),result)
                self.assertEqual("audited",result["audit_trace"]["verdict"])
                self.assertIn(needle, result["message"])
                self.assertNotIn("NESPRÁVNA", result["message"])
                self.assertIn(source["canonicalurl"], result["source_details"])
                if "meniskus na kolene" in query:
                    self.assertNotIn("kolenný kĺb", self.app.kg_sk.entities)
                self.assertIn(source["canonicalurl"], self.ask(query, lang)["source_details"])

    def test_wrong_qualified_redirect_and_related_results_are_not_stored(self):
        self.records["en", "meniscus (anatomy)"] = page("Meniscus (optics)", "An optical meniscus is a lens.", "en")
        self.records["en", "knee"] = page("Elbow", "The elbow is a joint.\n== Meniscus ==\nWrong section.", "en")
        result = self.accepted("What is meniscus in the knee?", "en")
        self.assertEqual("NOT_FOUND", result["status"], result)
        self.assertFalse((self.root / "en.json").exists())
        self.results["sk", "úraz kĺbu"] = ["Kĺb", "Poranenie menisku"]
        result = self.accepted("Čo je úraz kĺbu?")
        self.assertEqual("NOT_FOUND", result["status"], result)
        self.assertFalse((self.root / "sk.json").exists())

    def test_reported_imprecise_inflection_maps_to_documented_title(self):
        p = page("Poranenie menisku", "Poranenie menisku je poškodenie chrupky v kolennom kĺbe.")
        self.records["sk", "poranenie menisku"] = p
        res = self.accepted("Čo je poranenie meniskusu?")
        self.assertIn(p["canonicalurl"], res["source_details"])
        self.assertIn(p["canonicalurl"], self.ask("Čo je poranenie meniskusu?")["source_details"])

    def test_incomplete_or_unattributed_article_cannot_write(self):
        for lang, term, p in (
            ("sk", "Komunita", page("Komunita", "Komunita označuje " + "spoločenské väzby " * 22 + "resp. " + "spoločné záujmy " * 20 + "v obci.")),
            ("en", "Cohort", page("Cohort", "A cohort is a set of participants, e.g." + " a group" * 70 + "." , "en")),
            ("en", "Fogbow", page("Fogbow", "A fogbow is an optical phenomenon.", "en", source=False)),
        ):
            with self.subTest(term=term):
                self.records[lang, term.casefold()] = p
                query = ("What is " if lang == "en" else "Čo je ") + term + "?"
                result = self.accepted(query, lang)
                self.assertEqual("NOT_FOUND", result["status"], result)
                self.assertFalse((self.root / (lang + ".json")).exists())

    def test_denial_and_wrong_session_never_send_http(self):
        for lang, q, yes, no in (("sk", "Čo je sneh?", "ÁNO", "NIE"),
                                 ("en", "What is a fogbow?", "YES", "NO")):
            with self.subTest(lang=lang):
                self.ask(q, lang)
                self.ask(yes, lang, "other")
                self.ask(no, lang)
                self.assertEqual([], self.calls)
        self.app.permission_layer.check_url = lambda url, **k: {"allowed": "opensearch" in url}
        res = self.accepted("Čo je sneh?")
        self.assertEqual("NOT_FOUND", res["status"], res)
        self.assertTrue(all(q["action"] == ["opensearch"] for _, q in self.calls))
        self.assertFalse((self.root / "sk.json").exists())

    def test_legacy_marker_keeps_unknown_url_and_holds_bad_text_without_mutation(self):
        graph = self.app.kg_sk
        for name, summary in (("sneh", "Sneh tvoria ľadové kryštály."),
                              ("komunita", "Komunita je skupina ľudí resp."),
                              ("meniskus", "Meniskus môže označovať: viacero javov.")):
            graph.set_attribute(name, "stav", "obohatené_cez_envoy")
            graph.set_attribute(name, "zhrnutie", summary)
        before = deepcopy(graph.entities)
        self.assertIn("článok nezaznamenaný", self.ask("Čo je sneh?")["source_details"])
        for topic in ("komunita", "meniskus"):
            res = self.ask(f"Čo je {topic}?")
            self.assertTrue(res["knowledge_gap"], res)
            self.assertEqual([], res["evidence"])
        self.assertEqual(graph.entities, before)
        self.assertFalse(self.calls)

    def test_sentence_boundary_preserves_real_punctuation(self):
        good = (
            "Záznam môže uviesť napr. vodu. Potom opisuje ďalšie príklady.",
            "Rozlišuje sa voda, resp. ľad.",
            "Teplota bola 3.5 stupňa.",
            "Dr. Gray recorded two cases.",
            "Examples include ice, e.g. frost.",
            "One case was recorded in the U.S. and another in Canada.",
            "The definition is usable (also in context).",
            "Je to „poznatok.“",
        )
        for s in good:
            with self.subTest(s=s):
                self.assertEqual(s, complete_article_excerpt(s))
        for s in ("Chýba pokračovanie resp.", "A continuation is needed, e.g.", "A fragment...", "Text má (neúplnú vetu."):
            with self.subTest(s=s):
                self.assertFalse(complete_article_excerpt(s))
        self.assertEqual("Prvá veta je úplná.", complete_article_excerpt(
            "Prvá veta je úplná. Druhá pokračuje resp. " + "výplň " * 100, 50))


if __name__ == "__main__":
    unittest.main()
