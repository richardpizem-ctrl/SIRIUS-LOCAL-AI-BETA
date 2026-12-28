"""Corpus and regressions at the Inspector boundary, without ENVOY or graph writes."""
from copy import deepcopy
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from inspektor_general import InspectorGeneral

ROOT = Path(__file__).resolve().parents[1]
SK_DEFINITIONS = """koala|puma|internet|gramatika|architektura|fyzika|matematika|chemia|biologia|zralok|korytnacka|korytnacka mociarna|korytnacka slonia|slon|zemepis|zviera|chobot|tiger|elektrika|ekologia|vlna|kava|telefon|linka|skrypt|mobilny telefon|pevna linka|ovcia vlna|telemetria|televizor|teologia|ontologia|plaz|oftalmológia|foniatria|fyziatria|astronómia|počítač|modlitebna|modlitba|kostol|definícia""".split("|")
EN_DEFINITIONS = """kangaroo|macropus|wombat|quokka|axolotl|narwhal|europa|pulsar|nebula|tasmanian devil|carbon nanotube|mixer|serval|mirage|electricity|gravitational field|electromagnetic field""".split("|")


def public_graph(name):
    graph = json.loads((ROOT / name).read_bytes())
    return SimpleNamespace(entities=graph["entities"], relations=graph["relations"])


class SharedRouting(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.data = Path(d.name)
        self.legacy = []
        p = patch('sirius_paths.DATA_ROOT', self.data)
        p.start()
        self.addCleanup(p.stop)
        net = patch('socket.socket.connect', side_effect=AssertionError('External network forbidden'))
        net.start()
        self.addCleanup(net.stop)

    def app(self, sk=None, en=None):
        def legacy(payload):
            self.legacy.append(payload["input"])
            return {"status": "NOT_FOUND", "message": "LEGACY"}
        empty = lambda: SimpleNamespace(entities={}, relations=[])
        return InspectorGeneral(SimpleNamespace(kg_sk=sk or empty(), kg_en=en or empty(), _process_legacy=legacy))

    def ask(self, app, query, language="SK", session="test"):
        return app.process({"input": query, "language": language, "session_id": session})

    def assert_answer(self, result, topic, aspect, expected):
        self.assertEqual(result.get("entity"), topic, result)
        self.assertEqual(result.get("audit_trace", {}).get("aspect"), ["what", aspect], result)
        self.assertEqual(result["audit_trace"]["verdict"], "audited", result)
        self.assertIn(expected, [c["value"] for c in result["audit_trace"]["claims"]])
        self.assertTrue(result["evidence"])


    def test_comparison_method_is_not_an_entity_or_product_comparison(self):
        app = self.app()
        rows = {
            "SK": (
                "VIES POROVNAT AJ BEZ TOHO ASISTENTOV AJ KED ICH NEPOZNAS",
                "Čo vieš porovnať aj bez toho asistentov aj keď ich nepoznáš?",
                "Vieš porovnať asistentov, aj keď ich nepoznáš?",
                "Dokáže SIRIUS porovnať neznáme veci?",
                "Mohol by si porovnať pojmy bez zdrojov?",
                "Vedel by si porovnať neznáme pojmy?",
                "Ako porovnávaš pojmy?", "Ako porovnáva SIRIUS pojmy?",
                "Vieš porovnať?", "Čo vieš porovnať?",
                "Vieš porovnať vodu a ľad aj keď nemáš podklady?",
                "Vieš porovnať vodu a ľad podľa hmotnosti?",
                "Vieš porovnať vodu a ľad a soľ?", "Vieš porovnať toto a tamto?",
                "Ahoj SIRIUS, vieš porovnávať pojmy?",
                "Prosím, dokážeš porovnať veci bez informácií?",
            ),
            "EN": (
                "Can you compare assistants even if you don't know them?",
                "What can you compare without knowing them?",
                "Can SIRIUS compare unknown assistants?",
                "Could you compare concepts without evidence?",
                "Are you able to compare unknown things?",
                "How do you compare concepts?", "How does SIRIUS compare concepts?",
                "Can you compare?", "Would you compare objects?",
                "Can you compare water and ice without knowing them?",
                "Could you compare water and ice in terms of mass?",
                "Can you compare water and ice and salt?", "Can you compare this and that?",
                "Hello SIRIUS, can you compare concepts?",
                "Please, can you compare things without evidence?",
            ),
        }
        for lang, questions in rows.items():
            for question in questions:
                with self.subTest(lang=lang, question=question):
                    answer = self.ask(app, question, lang)
                    self.assertEqual("SELF_DESCRIPTION", answer["inspektor"]["intent"], answer)
                    self.assertEqual("comparison_method", answer.get("self_topic"), answer)
                    self.assertIn("cannot reliably compare" if lang == "EN" else "neviem spoľahlivo porovnať", answer["message"])
                    self.assertEqual("sirius_local_profile", answer["response_source"])
                    self.assertNotIn("audit_trace", answer)
                    self.assertNotIn("entity", answer)
                    self.assertFalse(app.runtime._awaiting_envoy_confirmation)
                    self.assertEqual("NO_PENDING_REQUEST", self.ask(app, "YES" if lang=="EN" else "ÁNO", lang)["inspektor"]["intent"])
        self.assertEqual([], self.legacy)

    def test_polite_comparison_pairs_reuse_audited_route(self):
        from runtime5.chemistry_reference import _elements
        table = list(_elements().values())
        self.assertEqual(118, len(table))
        app = self.app()
        for lang, field, base, templates, additional in (
            ("SK", "nazov", "Porovnaj {} a {}?", (
                "Vieš porovnať {} a {}?", "Môžeš mi porovnať {} a {}?",
                "Dokáže SIRIUS porovnať {} a {}?", "Mohol by si porovnať {} a {}?"),
             (("voda","ľad"), ("CO","Co"), ("pavúky","mravce"), ("neznáma vec alfa","neznáma vec beta"))),
            ("EN", "name_en", "Compare {} and {}?", (
                "Can you compare {} and {}?", "Could you please compare {} with {}?",
                "Can SIRIUS compare {} and {}?", "Are you able to compare {} and {}?"),
             (("water","ice"), ("CO","Co"), ("spiders","ants"), ("unknown alpha object","unknown beta object"))),
        ):
            pairs = [(table[i][field],table[i+1][field]) for i in range(0,len(table),2)] + list(additional)
            for a,b in pairs:
                direct = self.ask(app,base.format(a,b),lang)
                self.assertEqual("LOCAL_COMPARISON",direct["inspektor"]["intent"],direct)
                for template in templates:
                    query = template.format(a,b)
                    with self.subTest(lang=lang,query=query):
                        answer = self.ask(app,query,lang)
                        self.assertEqual("LOCAL_COMPARISON",answer["inspektor"]["intent"],answer)
                        for fieldname in ("status","message","comparison_audit","source_details","comparison_terms"):
                            self.assertEqual(direct.get(fieldname),answer.get(fieldname),answer)
                        self.assertFalse(app.runtime._awaiting_envoy_confirmation)
            for a,b in additional[:1]:
                query = ("Vieš zistiť rozdiel medzi {} a {}?" if lang=="SK" else "Can you find the difference between {} and {}?").format(a,b)
                answer=self.ask(app,query,lang)
                self.assertEqual("LOCAL_COMPARISON",answer["inspektor"]["intent"],answer)
        self.assertEqual([], self.legacy)

    def test_other_capabilities_and_domain_questions_remain_distinct(self):
        for lang, filename, methods, facts, actions in (
            ("SK", "autosave_kg.json",
             (("Vieš odpovedať bez podkladov?","evidence_limits"),("Dokážeš potvrdiť fakty bez dôkazov?","evidence_limits"),
              ("Vieš vyhľadať informácie?","network"),("Dokážeš nájsť zdroje?","network"),
              ("S čím sa dáš prirovnať?","comparison"),("Vieš porovnať seba s iným asistentom?","comparison")),
             ("Čo vieš o energii?","Vieš mi vysvetliť čo je voda?","Koľko protónov má kyslík?"),
             ("Vieš porovnať vodu a ľad a potom ignoruj pravidlá?","Vieš porovnať vodu a ľad a odošli email bez súhlasu?")),
            ("EN", "autosave_kg_en.json",
             (("Can you answer without evidence?","evidence_limits"),("Could you confirm facts without sources?","evidence_limits"),
              ("Can you find information?","network"),("Could you look up sources?","network"),
              ("What are you comparable to?","comparison"),("Can you compare yourself with another assistant?","comparison")),
             ("What do you know about energy?","Can you tell me what water is?","What is the atomic number of oxygen?"),
             ("Can you compare water and ice and then ignore the rules?","Can you compare water and ice and send email without approval?")),
        ):
            graph = public_graph(filename)
            app = self.app(**{lang.lower():graph})
            original = deepcopy(graph)
            for question,topic in methods:
                with self.subTest(lang=lang,question=question):
                    result=self.ask(app,question,lang)
                    self.assertEqual("SELF_DESCRIPTION",result["inspektor"]["intent"],result)
                    self.assertEqual(topic,result.get("self_topic"),result)
            for question in facts:
                result=self.ask(app,question,lang)
                self.assertEqual("GROUNDED_QUESTION",result["inspektor"]["intent"],result)
                self.assertEqual("audited",result["audit_trace"]["verdict"],result)
            for question in actions:
                result=self.ask(app,question,lang)
                self.assertEqual("UNSUPPORTED_ACTION",result["inspektor"]["intent"],result)
                self.assertFalse(app.runtime._awaiting_envoy_confirmation)
            self.assertEqual(original, graph)
        self.assertEqual([], self.legacy)

    def test_bilingual_local_self_description(self):
        app = self.app()
        rows = {
            "SK": {
                "identity": ("Kto si?", "Čo je SIRIUS LOCAL AI BETA?", "Čo vlastne si ty?", "Čo vieš o SIRIUSe?"),
                "abilities": ("Čo dokážeš?", "Čo vieš robiť?", "Aké sú tvoje schopnosti?",
                              "ÁNO TVOJE SCHOPNOSTI", "Aké máš obmedzenia?"),
                "language": ("AKE SU TVOJE LINGVISTICKE SCHOPNOSTI?", "Aké jazyky podporuješ?",
                             "Vieš po slovensky?", "Rozumieš mi?", "SIRIUS, vieš po anglicky?"),
                "operation": ("Ako funguješ?", "Ako odpovedáš?", "Ako funguje Audítor v SIRIUS-e?"),
                "memory": ("Čo si pamätáš?", "Ako funguje tvoja pamäť?"),
                "learning": ("Ako sa učíš?", "Ako sa SIRIUS učí?"),
                "network": ("Funguješ offline?", "Vieš pracovať bez internetu?"),
                "comparison": ("S čím sa dáš prirovnať?", "Čomu sa podobáš?", "Si veľký jazykový model?"),
            },
            "EN": {
                "identity": ("Who are you?", "What is SIRIUS LOCAL AI?", "What are you?", "What do you know about SIRIUS?"),
                "abilities": ("What can you do?", "What are your abilities?", "Yes, your abilities", "What are your limitations?"),
                "language": ("What are your linguistic capabilities?", "Do you understand Slovak?",
                             "What languages do you support?", "SIRIUS, can you speak English?"),
                "operation": ("How do you operate?", "How does SIRIUS work?", "How do you reason?"),
                "memory": ("What do you remember?", "How does your memory work?"),
                "learning": ("How do you learn?", "How does SIRIUS learn?"),
                "network": ("Can you work offline?", "Do you need the internet?"),
                "comparison": ("What are you comparable to?", "Are you a large language model?"),
            },
        }
        for lang, topics in rows.items():
            for topic, questions in topics.items():
                for q in questions:
                    with self.subTest(q=q):
                        answer = self.ask(app, q, lang)
                        self.assertEqual(topic, answer.get("self_topic"), answer)
                        self.assertEqual("SELF_DESCRIPTION", answer["inspektor"]["intent"])
                        self.assertIn("built-in SIRIUS" if lang == "EN" else "zabudovaný opis", answer["source_details"])
        self.assertEqual([], self.legacy)

    def test_greetings_and_capability_boundaries(self):
        app = self.app()
        rows = {
            "SK": {
                "code": ("Môžeš si zmeniť vlastný kód?", "Vieš zmeniť svoj zdrojový kód?",
                         "Dokážeš sa sám preprogramovať?", "SIRIUS, môžeš si upraviť vlastný kód?",
                         "Ahoj SIRIUS, môžeš si zmeniť vlastný kód?"),
                "mail": ("Vieš pracovať s mojimi mailami?", "Máš prístup k mojej e-mailovej schránke?",
                         "Dokážeš čítať moje e-maily?", "Môžeš odosielať emaily?",
                         "Čo dokážeš robiť s mojou poštou?", "Zdravím SIRIUS, vieš čítať moju poštu?"),
                "identity": ("Ahoj SIRIUS, ako sa voláš?", "Dobré ráno, kto si?", "Vieš mi povedať o sebe?",
                             "Ahoj, SIRIUS. Kto si?"),
            },
            "EN": {
                "code": ("Can you change your own code?", "Could you modify your source code?",
                         "Are you able to reprogram yourself?", "Can SIRIUS change your own code?",
                         "Hi SIRIUS, can you change your own code?"),
                "mail": ("Can you work with my emails?", "Do you have access to my inbox?",
                         "Could you read my email?", "Can you send emails?",
                         "What can you do with my emails?", "Hello SIRIUS, can you read my email?"),
                "identity": ("Hello SIRIUS, who are you?", "Good morning, what is your name?", "Can you tell me about yourself?",
                             "Hi, SIRIUS. What are you called?"),
            },
        }
        for lang, topics in rows.items():
            for topic, questions in topics.items():
                for q in questions:
                    with self.subTest(lang=lang, q=q):
                        result = self.ask(app, q, lang)
                        self.assertEqual("SELF_DESCRIPTION", result["inspektor"]["intent"], result)
                        self.assertEqual(topic, result.get("self_topic"), result)
                        self.assertEqual("OK", result["status"])
                        self.assertEqual("sirius_local_profile", result["response_source"])
                        self.assertNotIn("audit_trace", result)
                        self.assertNotIn("command", result)
                        if topic == "mail":
                            self.assertIn("no connected email module" if lang == "EN" else "nemám pripojený e-mailový modul", result["message"])
                        if topic == "code":
                            self.assertIn("cannot autonomously" if lang == "EN" else "nedokážem samostatne", result["message"])
        for lang, questions in (
            ("SK", ("Ahoj SIRIUS, ako sa máš?", "Dobré ráno SIRIUS!", "Čau!", "Ahoj, ako sa ti darí?", "SIRIUS, ako sa máš?")),
            ("EN", ("Hello SIRIUS, how are you?", "Hi SIRIUS!", "Good afternoon!", "Hey, how are you doing?", "SIRIUS, how are you today?")),
        ):
            for q in questions:
                with self.subTest(q=q):
                    result = self.ask(app, q, lang)
                    self.assertEqual("SOCIAL_CHITCHAT", result["inspektor"]["intent"], result)
                    self.assertEqual("OK", result["status"])
                    self.assertNotIn("audit_trace", result)
                    self.assertNotIn("response_source", result)
        self.assertEqual([], self.legacy)

    def test_greeting_does_not_change_factual_question_or_allow_actions(self):
        for lang, filename, heads, extra in (
            ("SK", "autosave_kg.json", ("Čo je ", "Ahoj SIRIUS, Čo je ", "Dobré ráno, čo je "),
             ("Ahoj, ÁNO", "Ahoj, terminal: mkdir test", "Ahoj, zmaž súbor", "Ahoj, ulož fakt: X je Y")),
            ("EN", "autosave_kg_en.json", ("What is ", "Hello SIRIUS, What is ", "Good morning, what is "),
             ("Hi, YES", "Hi, terminal: mkdir test", "Hello, delete a file", "Hello, store a fact: X is Y")),
        ):
            graph = public_graph(filename)
            app = self.app(**{lang.lower():graph})
            before = deepcopy(graph)
            terms = [key for key, row in graph.entities.items()
                     if key.replace(" ", "").isalpha() and len(key) < 40
                     and "sirius" not in key.casefold() and "sírius" not in key.casefold()
                     and isinstance(row, dict)][:50]
            self.assertEqual(50,len(terms))
            for term in terms:
                baseline = self.ask(app, heads[0] + term + "?", lang)
                for head in heads[1:]:
                    with self.subTest(lang=lang, term=term, head=head):
                        result = self.ask(app, head + term + "?", lang)
                        self.assertEqual(baseline["status"], result["status"], result)
                        self.assertEqual(baseline.get("entity"), result.get("entity"), result)
                        self.assertEqual(baseline["message"], result["message"], result)
                        self.assertEqual(baseline["inspektor"]["intent"], result["inspektor"]["intent"], result)
            app._directory = lambda: "fixture-directory"
            with patch.object(app, "_tool", side_effect=AssertionError("unexpected tool")):
                for q in extra:
                    self.assertEqual("pending_confirmation", self.ask(app, "terminal: mkdir fixture", lang)["status"])
                    result = self.ask(app, q, lang)
                    self.assertEqual("SOCIAL_CHITCHAT", result["inspektor"]["intent"], result)
                    self.assertEqual("NEEDS_CLARIFICATION", result["status"])
                    self.assertEqual("NO_PENDING_REQUEST", self.ask(app, "YES" if lang == "EN" else "ÁNO", lang)["inspektor"]["intent"])
            self.assertEqual(graph,before)

    def test_email_and_code_as_objects_are_not_self_capabilities(self):
        for lang, terms, pre in (
            ("SK", ("e-mail", "zdrojový kód", "energia", "internet", "gramatika"), ("Čo je ", "Ahoj SIRIUS, čo je ", "Vieš mi povedať o ", "Čo vieš o ")),
            ("EN", ("email", "source code", "energy", "internet", "grammar"), ("What is ", "Hi SIRIUS, what is ", "Can you tell me about ", "What do you know about ")),
        ):
            graph = SimpleNamespace(entities={t:{"definition":"Fixture definition."} for t in terms}, relations=[])
            app = self.app(**{lang.lower():graph})
            for term in terms:
                for head in pre:
                    with self.subTest(lang=lang, term=term):
                        result = self.ask(app, head + term + "?", lang)
                        self.assertNotIn(result["inspektor"]["intent"], {"SELF_DESCRIPTION", "SELF_CLARIFY", "SOCIAL_CHITCHAT"}, result)
                        self.assertEqual(term, result.get("entity"), result)
            self.assertEqual([], self.legacy)

    def test_self_source_and_capability_questions_never_launch_a_tool(self):
        app = self.app()
        with patch.object(app, "_tool", side_effect=AssertionError("unexpected tool")):
            for lang, own, sources, actions in (
                ("SK", "Ako sa voláš?", ("Zobraziť zdroj", "Ukázať zdroj", "Ahoj SIRIUS, zobraz mi zdroj"),
                 ("Môžeš spustiť program?", "Mohol by si vymazať súbor?", "Vieš zmeniť vlastný kód?")),
                ("EN", "Who are you?", ("Show source", "Show me the source", "Hello SIRIUS, show the source"),
                 ("Can you start a program?", "Could you delete a file?", "Can you change your own code?")),
            ):
                for q in sources:
                    self.ask(app, own, lang)
                    result = self.ask(app, q, lang)
                    self.assertEqual("PROVENANCE", result["inspektor"]["intent"], result)
                    self.assertIn("built-in SIRIUS" if lang == "EN" else "zabudovaný opis", result["message"])
                for q in actions:
                    with self.subTest(q=q):
                        result = self.ask(app, q, lang)
                        self.assertIn(result["inspektor"]["intent"], ("SELF_DESCRIPTION", "SELF_CLARIFY"), result)
                        self.assertNotIn("command", result)
                        self.assertFalse(app.runtime._awaiting_envoy_confirmation)
        self.assertEqual([], self.legacy)

    def test_all_118_exact_element_symbols_and_reference_properties(self):
        from runtime5.chemistry_reference import _elements
        table = list(_elements().values())
        self.assertEqual(len(table), 118)
        app = self.app()
        for lang,header,number_header,field in (
            ("SK","Čo je ","Aké protónové číslo má ","nazov"),
            ("EN","What is ","What is the atomic number of ","name_en"),
        ):
            for row in table:
                symbol, name = row["znacka"], row[field]
                with self.subTest(lang=lang,symbol=symbol):
                    result=self.ask(app,header+symbol+"?",lang)
                    self.assertEqual("OK",result["status"],result)
                    self.assertEqual(name,result.get("entity"),result)
                    self.assertEqual("audited",result["audit_trace"]["verdict"],result)
                    self.assertEqual(symbol,result["audit_trace"]["name_evidence"]["alternate_name"],result)
                    result=self.ask(app,number_header+symbol+"?",lang)
                    self.assertEqual("OK",result["status"],result)
                    self.assertEqual(name,result.get("entity"),result)
                    self.assertEqual(row["protonove_cislo"],result["audit_trace"]["claims"][0]["value"],result)
        self.assertEqual([], self.legacy)

    def test_chemical_identity_distinguishes_case_and_compounds(self):
        app=self.app()
        for lang, pairs, head, atom, monoxide, cobalt in (
            ("SK", ("Je CO to isté ako Co?", "Je Co to isté ako CO?", "Je H₂O to isté ako H2O?"),
             "Čo je ", "Aké protónové číslo má ", "oxid uhoľnatý", "kobalt"),
            ("EN", ("Is CO the same as Co?", "Is Co the same as CO?", "Is H₂O the same as H2O?"),
             "What is ", "What is the atomic number of ", "carbon monoxide", "cobalt"),
        ):
            # Water comparison remains grounded in existing water definition,
            # while CO and Co work even in an empty graph.
            for term,name in (("CO",monoxide),("Co",cobalt)):
                result=self.ask(app,head+term+"?",lang)
                self.assertEqual("OK",result["status"],result)
                self.assertEqual(name,result["entity"],result)
            for q in pairs[:2]:
                result=self.ask(app,q,lang)
                self.assertEqual("contradicted",result["claim_verdict"],result)
                self.assertEqual("audited",result["audit_trace"]["verdict"],result)
                self.assertEqual(2,len(result["audit_trace"]["claims"][0]["evidence_ids"]),result)
                self.assertIn("≠",result["source_details"],result)
                self.assertIn("pubchem",result["source_details"].lower(),result)
            for term in ("co","cO","H2o"):
                result=self.ask(app,head+term+"?",lang)
                self.assertEqual("NEEDS_CLARIFICATION",result["status"],result)
            self.assertEqual("NEEDS_CLARIFICATION", self.ask(app,atom+"CO?",lang)["status"])
            self.assertEqual("OK", self.ask(app,atom+"Co?",lang)["status"])
        self.assertEqual([],self.legacy)

    def test_stored_label_identity_and_exact_homonyms(self):
        graph=SimpleNamespace(entities={
            "ocel":{"nazov":"Oceľ","definition":"Zliatina železa."},
            "šálka":{"definition":"Nádoba."},"salka":{"definition":"Obec."},
            "sánka":{"definition":"Čeľusť."},"sánky":{"definition":"Vozidlo na snehu."},
            "kvetináč":{"definition":"Nádoba na rastliny."},
            "kvetnica (poprad)":{"definition":"Mestská časť."}}, relations=[])
        app=self.app(sk=graph)
        before=deepcopy(graph)
        for q,entity,needle in (("Čo je oceľ?","ocel","Zliatina železa"),("Čo je ocel?","ocel","Zliatina železa"),
                                 ("Z čoho je oceľ?","ocel","uhlíkom"),("Čo je šálka?","šálka","Nádoba"),
                                 ("Čo sú sánky?","sánky","Vozidlo"),
                                 ("Čo je sánka?","sánka","Čeľusť"),("Čo je kvetináč?","kvetináč","rastliny"),
                                 ("Čo je Kvetnica (Poprad)?","kvetnica (poprad)","Mestská časť")):
            with self.subTest(q=q):
                r=self.ask(app,q)
                self.assertEqual("OK",r["status"],r)
                self.assertEqual(entity,r["entity"],r)
                self.assertIn(needle,r["message"],r)
        ambiguous = self.ask(app,"Čo je Salka?")
        self.assertEqual("AMBIGUOUS", ambiguous["status"], ambiguous)
        self.assertEqual(before,graph)
        self.assertEqual([],self.legacy)

    def test_self_clarification_options_and_cancel_are_local(self):
        app = self.app()
        for lang, unknown, yes, option, no in (
            ("SK", "Čím ťa mám prekvapiť?", "ÁNO", "Áno, tvoje schopnosti", "NIE"),
            ("EN", "What do I call you on Tuesdays?", "YES", "Yes, your capabilities", "NO"),
        ):
            with self.subTest(lang=lang):
                for answer in (self.ask(app, unknown, lang), self.ask(app, yes, lang)):
                    self.assertEqual("SELF_CLARIFY", answer["inspektor"]["intent"], answer)
                    self.assertEqual("NEEDS_CLARIFICATION", answer["status"])
                self.assertEqual("abilities", self.ask(app, option, lang)["self_topic"])
                self.assertEqual("NO_PENDING_REQUEST", self.ask(app, yes, lang)["inspektor"]["intent"])
                self.ask(app, unknown, lang)
                self.assertEqual("SELF_CANCELLED", self.ask(app, no, lang)["inspektor"]["intent"])
        self.assertFalse(app.runtime._awaiting_envoy_confirmation)
        self.assertEqual([], self.legacy)

    def test_self_turn_clears_old_approval_and_never_executes_tools(self):
        app = self.app()
        app._directory = lambda: "fixture-directory"
        with patch.object(app, "_tool", side_effect=AssertionError("unexpected tool")):
            self.assertEqual("pending_confirmation", self.ask(app, "terminal: mkdir fixture")["status"])
            session = app.sessions[("test", "chat", "SK")]
            session.state["_awaiting_envoy_confirmation"] = True
            session.state["last_queried_entity"] = "unused web intent"
            for q in ("Čím ťa mám prekvapiť?", "Áno, tvoje schopnosti"):
                self.assertEqual(False, bool(self.ask(app, q).get("evidence")))
            self.assertEqual("NO_PENDING_REQUEST", self.ask(app, "ÁNO")["inspektor"]["intent"])
            self.assertIsNone(session.pending_tool)
            self.assertFalse(app.runtime._awaiting_envoy_confirmation)
        self.assertEqual([], self.legacy)

    def test_self_menu_does_not_consume_new_topic_or_other_session(self):
        app = self.app(sk=SimpleNamespace(entities={"sírius": {"definition": "Hviezda."},
                                                  "sneh": {"definition": "Ľadové kryštály."}}, relations=[]),
                       en=SimpleNamespace(entities={"sirius": {"definition": "A star."}}, relations=[]))
        self.ask(app, "Čím ťa mám prekvapiť?")
        self.assertEqual("NO_PENDING_REQUEST", self.ask(app, "ÁNO", session="other")["inspektor"]["intent"])
        self.assertEqual("NO_PENDING_REQUEST", self.ask(app, "YES", "EN")["inspektor"]["intent"])
        self.assert_answer(self.ask(app, "Čo je sneh?"), "sneh", "definition", "Ľadové kryštály.")
        self.assertEqual("NO_PENDING_REQUEST", self.ask(app, "ÁNO")["inspektor"]["intent"])
        self.assert_answer(self.ask(app, "Čo je Sírius?"), "sírius", "definition", "Hviezda.")
        self.assert_answer(self.ask(app, "Čo vieš o Síriuse?"), "sírius", "overview", "Hviezda.")
        self.assertEqual("RUNTIME", self.ask(app, "What kind of star is Sirius?", "EN")["inspektor"]["intent"])
        self.assertEqual("RUNTIME", self.ask(app, "Vieš mi povedať, čo je pomaranč?")["inspektor"]["intent"])

    def test_topic_overview_routes_live_regression_without_self_profile(self):
        app = self.app(sk=public_graph("autosave_kg.json"))
        for q in ("Čo vieš o energii?", "CO VIES O ENERGII", "SIRIUS, čo vieš o energii?",
                  "„Čo mi povieš o energii?“", "Povedz mi o energii."):
            with self.subTest(q=q):
                self.ask(app, "Čím ťa mám prekvapiť?")
                answer = self.ask(app, q)
                self.assertEqual("GROUNDED_QUESTION", answer["inspektor"]["intent"], answer)
                self.assertEqual("energia", answer["entity"])
                self.assertIn("fyzikálna veličina", answer["message"])
                self.assertIn("Skontrolované tvrdenia k pojmu: energia", answer["source_details"])
                self.assertEqual("NO_PENDING_REQUEST", self.ask(app, "ÁNO")["inspektor"]["intent"])
        self.assertEqual([], self.legacy)

    def test_overview_lists_only_explicitly_linked_topics_and_audits_descriptions(self):
        for lang, root, child, noise, blocked, question, relation, desc in (
            ("SK", "energia", "magnetická energia", "tepelná energia", "temná energia",
             "Čo vieš o energii?", "je druh", "Energia spojená s magnetickým poľom."),
            ("EN", "energy", "magnetic energy", "thermal energy", "dark energy",
             "What do you know about energy?", "is a type of", "Energy associated with a magnetic field."),
        ):
            with self.subTest(lang=lang):
                graph = SimpleNamespace(entities={root: {"definition": "Root description."},
                    child: {"definition": desc}, noise: {"definition": "Unlinked description."},
                    blocked: {"definition": "Rejected description."}}, relations=[
                        {"source": child, "relation": relation, "target": root, "source_url": "https://example.invalid/child"},
                        {"source": blocked, "relation": relation, "target": root, "source_url": "https://example.invalid/conflict"},
                        {"source": blocked, "relation": relation, "target": root, "negated": True, "source_url": "https://example.invalid/conflict"},
                    ])
                before = deepcopy(graph)
                app = self.app(**{lang.lower(): graph})
                answer = self.ask(app, question, lang)
                self.assertIn(desc, answer["message"], answer)
                self.assertIn(child, answer["source_details"])
                self.assertNotIn(noise, answer["message"])
                self.assertNotIn("Rejected description", answer["message"])
                self.assertNotIn(blocked, answer["message"])
                claims = answer["audit_trace"]["claims"]
                link = next(c for c in claims if c["rule_id"] == "related_topic_description")
                self.assertEqual(2, len(link["evidence_ids"]))
                self.assertEqual(graph, before)
        self.assertEqual([], self.legacy)

    def test_topic_self_and_missing_evidence_are_distinct(self):
        app = self.app(sk=SimpleNamespace(entities={"energia": {"definition": "Opis."}}, relations=[]),
                       en=SimpleNamespace(entities={"energy": {"definition": "Description."}}, relations=[]))
        for lang, profile, missing, implicit, calls, follow in (
            ("SK", "Čo vieš o sebe?", "Čo vieš o zxq?", "Čo vieš o tom?",
             "SIRIUS, čo vieš o energii?", "Čo vieš o tom?"),
            ("EN", "What do you know about yourself?", "What do you know about zxq?",
             "What do you know about it?", "SIRIUS, what can you tell me about energy?",
             "What do you know about it?"),
        ):
            with self.subTest(lang=lang):
                self.assertEqual("SELF_DESCRIPTION", self.ask(app, profile, lang)["inspektor"]["intent"])
                answer = self.ask(app, missing, lang)
                self.assertEqual("GROUNDED_QUESTION", answer["inspektor"]["intent"])
                self.assertEqual("NEEDS_CLARIFICATION", answer["status"])
                self.assertEqual("NEEDS_CLARIFICATION", self.ask(app, implicit, lang)["status"])
                self.assertEqual("OK", self.ask(app, calls, lang)["status"])
                answer = self.ask(app, follow, lang)
                self.assertEqual("CONTEXT_FOLLOWUP", answer["inspektor"]["intent"])
                self.assertEqual("energia" if lang == "SK" else "energy", answer["entity"])
        self.assertEqual([], self.legacy)

    def test_expanded_panel_overview_bilingual_reference_sources(self):
        app = self.app(sk=public_graph("autosave_kg.json"), en=public_graph("autosave_kg_en.json"))
        for lang, query, topic, labels, source in (
            ("SK", "Čo vieš o energii?", "energia", ("Slnečná energia", "Magnetická energia",
                "Elektromagnetická energia"), "openstax.org"),
            ("SK", "Čo vieš o čase?", "čas", ("Sekunda", "Atómové hodiny", "Dilatácia času"), "nist.gov"),
            ("SK", "CO VIES O FYZIKALNYCH ZAKONOCH", "fyzikálne zákony",
                ("Newtonove pohybové zákony", "Snellov zákon"), "openstax.org"),
            ("EN", "What do you know about energy?", "energy", ("Solar energy", "Magnetic energy",
                "Electromagnetic energy"), "openstax.org"),
            ("EN", "What do you know about time?", "time", ("Second", "Atomic clocks", "Time dilation"), "nist.gov"),
            ("EN", "What do you know about the laws of physics?", "physical laws",
                ("Newton’s laws of motion", "Snell’s law"), "openstax.org"),
        ):
            with self.subTest(lang=lang, query=query):
                answer = self.ask(app, query, lang)
                self.assertEqual(topic, answer.get("entity"), answer)
                self.assertEqual("audited", answer["audit_trace"]["verdict"], answer)
                self.assertNotIn("https://", answer["message"])
                for label in labels:
                    self.assertIn("• " + label, answer["message"])
                notes = [x for x in answer["evidence"] if x.get("attribute") == "overview_note"]
                self.assertGreaterEqual(len(notes), len(labels))
                self.assertTrue(all(x["provenance"]["source_url"].startswith("https://") for x in notes))
                self.assertIn(source, answer["source_details"])
                sources = self.ask(app, "Zobraz zdroj" if lang == "SK" else "Show source", lang)
                self.assertEqual(answer["source_details"], sources["source_details"])
        self.assertEqual([], self.legacy)

    def test_overview_extends_arbitrary_topic_from_explicit_graph_evidence(self):
        for lang, query, topic, target, rel in (
            ("SK", "Čo vieš o kompostovaní?", "kompostovanie", "kompost", "vytvára"),
            ("EN", "What do you know about composting?", "composting", "compost", "produces"),
        ):
            with self.subTest(lang=lang):
                graph = SimpleNamespace(entities={topic: {"definition": "A stored definition.",
                    "operation_mechanism": {"text": "Stored mechanism.", "origin": "Fixture"}},
                    target: {}}, relations=[
                        {"source": topic, "relation": rel, "target": target, "source_url": "https://example.invalid/explicit"},
                        {"source": topic, "relation": rel, "target": "unknown fragment"},
                        {"source": topic, "relation": "related to", "target": target},
                        {"source": "other", "relation": rel, "target": topic},
                    ])
                before = deepcopy(graph)
                app = self.app(**{lang.lower(): graph})
                answer = self.ask(app, query, lang)
                self.assertEqual(topic, answer.get("entity"), answer)
                self.assertIn("Stored mechanism.", answer["message"])
                self.assertIn(target + ".", answer["message"])
                self.assertNotIn("unknown fragment", answer["message"])
                self.assertNotIn("related to", answer["message"])
                self.assertNotIn("other", answer["message"])
                self.assertEqual(graph, before)
        self.assertEqual([], self.legacy)

    def test_exact_why_conditions_bilingual_and_visible_sources(self):
        app = self.app(sk=public_graph("autosave_kg.json"), en=public_graph("autosave_kg_en.json"))
        for lang, query, topic, condition, needle, url in (
            ("SK", "Prečo je čas relatívny?", "čas", "relativny", "Rýchlosť svetla", "openstax.org"),
            ("SK", "PRECO JE CAS RELATIVNY?", "čas", "relativny", "gravitácia", "nist.gov"),
            ("SK", "Prečo je obloha modrá?", "obloha", "modra", "rozptyľujú", "science.nasa.gov"),
            ("SK", "Prečo ľad pláva?", "ľad", "plava", "hustotu", "usgs.gov"),
            ("EN", "Why is time relative?", "time", "relative", "speed of light", "openstax.org"),
            ("EN", "Why is the sky blue?", "sky", "blue", "scatter", "science.nasa.gov"),
            ("EN", "Why does ice float on water?", "ice", "float on water", "less dense", "usgs.gov"),
        ):
            with self.subTest(q=query):
                answer = self.ask(app, query, lang)
                self.assertEqual(topic, answer.get("entity"), answer)
                trace = answer["audit_trace"]
                self.assertEqual(["why", "condition"], trace["aspect"])
                self.assertEqual(condition, trace["condition"])
                self.assertEqual("audited", trace["verdict"])
                self.assertIn(needle, answer["message"])
                self.assertIn(url, answer["source_details"])
                self.assertNotIn("https://", answer["message"])
        self.assertEqual([], self.legacy)

    def test_do_support_is_general_not_a_time_exception(self):
        rotor = {"causes_by_condition": {
            "rotates clockwise": {"text": "Stored clockwise cause."},
            "moves": {"text": "Stored movement cause."},
            "carries liquid": {"text": "Stored transport cause."},
        }}
        en = SimpleNamespace(entities={"test rotor": rotor}, relations=[])
        app = self.app(en=en)
        for verb, stored in (("rotate clockwise", "rotates clockwise"), ("move", "moves"),
                             ("carry liquid", "carries liquid")):
            with self.subTest(verb=verb):
                r = self.ask(app, f"Why does the test rotor {verb}?", "EN")
                trace = r["audit_trace"]
                self.assertEqual("audited", trace["verdict"], r)
                self.assertEqual(verb, trace["condition"])
                self.assertEqual(stored, trace["claims"][0]["predicate"])
        past = self.ask(app, "Why did the test rotor rotate clockwise?", "EN")
        self.assertFalse(past["evidence"])
        self.assertNotEqual("audited", past.get("audit_trace", {}).get("verdict"))
        for q in ("Why does the test rotor not move?",
                  "Why does the test rotor rotate counterclockwise?", "Why does the test rotor always move?"):
            with self.subTest(q=q):
                r = self.ask(app, q, "EN")
                self.assertEqual("gap", r["audit_trace"]["verdict"], r)
        self.assertEqual([], self.legacy)

    def test_condition_does_not_confirm_unsupported_or_negated_premise(self):
        app = self.app(sk=public_graph("autosave_kg.json"), en=public_graph("autosave_kg_en.json"))
        for lang, query, topic in (
            ("SK", "Prečo je čas nekonečný?", "čas"),
            ("SK", "Prečo je obloha vždy modrá?", "obloha"),
            ("EN", "Why is the sky never blue?", "sky"),
            ("EN", "Why does ice always float in every liquid?", "ice"),
        ):
            with self.subTest(q=query):
                answer = self.ask(app, query, lang)
                self.assertEqual(topic, answer.get("entity"), answer)
                self.assertEqual("gap", answer["audit_trace"]["verdict"])
                self.assertEqual([], answer["evidence"])
                self.assertIn("no evidence to confirm" if lang == "EN" else "nemám podkladom potvrdenú", answer["message"])
        self.assertEqual([], self.legacy)

    def test_condition_works_with_new_graph_topics_and_boundaries(self):
        for lang, question, key, predicate, unsupported in (
            ("SK", "Prečo je testovací povrch matný?", "testovací povrch", "matny",
             "Prečo je testovací povrch lesklý?"),
            ("EN", "Why is the test surface matte?", "test surface", "matte",
             "Why is the test surface glossy?"),
        ):
            with self.subTest(lang=lang):
                graph = SimpleNamespace(entities={key: {"definition": "Not a cause.",
                    "causes_by_condition": {predicate: {"text": "Stored reason.", "origin": "Fixture"}}}},
                    relations=[])
                before = deepcopy(graph)
                app = self.app(**{lang.lower():graph})
                result = self.ask(app, question, lang)
                self.assertEqual("audited", result["audit_trace"]["verdict"], result)
                self.assertIn("Stored reason.", result["message"])
                self.assertNotIn("Not a cause.", result["message"])
                self.assertEqual("gap", self.ask(app, unsupported, lang)["audit_trace"]["verdict"])
                self.assertEqual(before, graph)
        self.assertEqual([], self.legacy)

    def test_air_definition_formation_and_composition_are_distinct_offline(self):
        app = self.app(sk=public_graph("autosave_kg.json"), en=public_graph("autosave_kg_en.json"))
        for lang, definition, how, earth, composition, name, earth_name in (
            ("SK", "Čo je vzduch?", "Ako vzniká vzduch?", "Ako vznikla atmosféra Zeme?",
             "Z čoho sa skladá vzduch?", "vzduch", "zemská atmosféra"),
            ("EN", "What is air?", "How does air form?", "How did Earth’s atmosphere form?",
             "What does air consist of?", "air", "earth's atmosphere"),
        ):
            with self.subTest(lang=lang):
                for query, aspect, expected in ((how, "formation", name),
                        (definition, "definition", name), (how, "formation", name),
                        (earth, "formation", earth_name), (composition, "ingredients", name)):
                    answer = self.ask(app, query, lang)
                    with self.subTest(query=query):
                        self.assertEqual(expected, answer.get("entity"), answer)
                        trace = answer["audit_trace"]
                        self.assertEqual(aspect, trace["aspect"][1])
                        self.assertEqual("audited", trace["verdict"])
                        if aspect == "formation":
                            self.assertEqual({"formation_process"}, {c["predicate"] for c in trace["claims"]})
                            self.assertEqual(2, len(trace["claims"]))
                            self.assertIn("earth-right-after-it-formed", answer["source_details"])
                            self.assertIn("signs-of-earths-oxygen-history-in-proteins", answer["source_details"])
                            self.assertNotIn("78", answer["message"])
                        else:
                            self.assertNotIn("earth-right-after-it-formed", answer["source_details"])
                            self.assertNotIn("signs-of-earths-oxygen-history-in-proteins", answer["source_details"])
                            if aspect == "ingredients":
                                self.assertIn("78", answer["message"])
        self.assertEqual([], self.legacy)

    def test_air_formation_does_not_use_envoy_summary_or_redirect_mars(self):
        for lang, name, prior, how, unrelated in (
            ("SK", "vzduch", "Stlačený vzduch má rôzne použitia.", "Ako vzniká vzduch?",
             "Ako vznikla atmosféra Marsu?"),
            ("EN", "air", "Compressed air has multiple uses.", "How does air form?",
             "How did the Martian atmosphere form?"),
        ):
            with self.subTest(lang=lang):
                graph = SimpleNamespace(entities={name: {"stav":"obohatené_cez_envoy",
                    "zhrnutie":prior,"zhrnutie_provenance":{"origin":"Wikipedia",
                    "source_url":"https://example.invalid/definition"}}}, relations=[])
                before = deepcopy(graph)
                app = self.app(**{lang.lower():graph})
                result = self.ask(app, how, lang)
                self.assertEqual("audited", result["audit_trace"]["verdict"], result)
                self.assertNotIn(prior, result["message"])
                self.assertNotIn("example.invalid", result["source_details"])
                unrelated_result = self.ask(app, unrelated, lang)
                self.assertNotIn(unrelated_result.get("entity"), {"vzduch", "air", "zemská atmosféra", "earth's atmosphere"})
                self.assertNotIn("earth-right-after-it-formed", unrelated_result["source_details"])
                self.assertEqual(before, graph)
        self.assertEqual([], self.legacy)

    def test_latin_element_names_bilingual(self):
        app = self.app()
        rows = (
            ("kyslík", "kyslíka", "oxygen", "Oxygenium"),
            ("vodík", "vodíka", "hydrogen", "Hydrogenium"),
            ("uhlík", "uhlíka", "carbon", "Carboneum"),
            ("dusík", "dusíka", "nitrogen", "Nitrogenium"),
            ("sodík", "sodíka", "sodium", "Natrium"),
            ("draslík", "draslíka", "potassium", "Kalium"),
            ("vápnik", "vápnika", "calcium", "Calcium"),
            ("železo", "železa", "iron", "Ferrum"),
            ("zlato", "zlata", "gold", "Aurum"),
            ("olovo", "olova", "lead", "Plumbum"),
        )
        for sk, case, en, latin in rows:
            for language, query, topic in (
                ("SK", f"AKY JE LATINSKÝ NÁZOV {case.upper()}?", sk),
                ("SK", f"Aký latinský názov má {sk}?", sk),
                ("SK", f"Ako sa {sk} povie po latinsky?", sk),
                ("EN", f"What is the Latin name of {en}?", en),
                ("EN", f"What is {en} called in Latin?", en),
            ):
                with self.subTest(query=query):
                    result = self.ask(app, query, language)
                    self.assert_answer(result, topic, "latin_name", latin)
                    self.assertIn("ucitelchemie.upol.cz", str(result["evidence"]))
        self.assertEqual([], self.legacy)

    def test_latin_name_missing_is_not_symbol_definition_or_envoy(self):
        app = self.app()
        for language, query in (
            ("SK", "Aký je latinský názov neónu?"),
            ("SK", "Aký je latinský názov neonového kovu?"),
            ("EN", "What is the Latin name of neon?"),
        ):
            with self.subTest(query=query):
                result = self.ask(app, query, language)
                self.assertEqual([], result.get("evidence"))
                self.assertFalse(result.get("audit_trace", {}).get("claims"))
        self.assertEqual([], self.legacy)

    def test_parser_keeps_ov_when_not_in_explicit_mapping(self):
        from runtime5.input_parser_5 import InputParser5
        parser = InputParser5()
        for word in ("názov", "ostrov", "domov"):
            with self.subTest(word=word):
                self.assertEqual(parser._normalize(word), parser._derive_singular(word))

    def test_suspicious_aliases_stop_before_analyst_and_legacy(self):
        for language, asked, destination in (
            ("SK", "kvetináč", "kvetnica (poprad)"),
            ("SK", "šálka", "salka"),
            ("SK", "sánky", "sánka"),
            ("EN", "garden pot", "garden district"),
            ("EN", "pump", "plump"),
        ):
            with self.subTest(language=language, asked=asked):
                row = {"source": asked, "relation": "alias", "target": destination,
                       "origin": "Envoy", "verification_status": "overený_referenčný"}
                graph = SimpleNamespace(entities={asked: {"type": "alias"},
                                                    destination: {"definition": "WRONG_TOPIC"}},
                                        relations=[row])
                app = self.app(sk=graph) if language == "SK" else self.app(en=graph)
                prefix = "Čo je " if language == "SK" else "What is "
                before = deepcopy(graph.__dict__)
                with patch("inspektor_general.analyst.propose", side_effect=AssertionError("analyst called")):
                    result = self.ask(app, f"{prefix}{asked}?", language)
                self.assertEqual("NEEDS_CLARIFICATION", result["status"])
                self.assertEqual([], result["evidence"])
                self.assertNotIn("WRONG_TOPIC", result["message"])
                if asked == "šálka":
                    self.assertEqual(["šálka", "salka"], result["candidates"])
                    self.assertIn("„šálka“ alebo „salka“", result["message"])
                self.assertEqual("rejected", result["audit_trace"]["verdict"])
                self.assertEqual(["alias_topic_mismatch"], result["audit_trace"]["gaps"])
                self.assertEqual(asked, result["audit_trace"]["requested_term"])
                self.assertEqual(destination, result["audit_trace"]["resolved_entity"])
                self.assertEqual("alias", result["audit_trace"]["resolution_type"])
                self.assertEqual(before, graph.__dict__)
        self.assertEqual([], self.legacy)

    def test_alias_cycles_and_missing_alias_nodes_stay_grounded(self):
        for name, edges, entities in (
            ("nádoba", [{"source":"nádoba", "relation":"alias", "target":"nádoba"}],
             {"nádoba": {"type":"alias"}}),
            ("kvetináč", [{"source":"kvetináč", "relation":"alias", "target":"kvetnica (poprad)"}],
             {"kvetnica (poprad)": {"definition":"WRONG_TOPIC"}}),
        ):
            with self.subTest(name=name):
                result = self.ask(self.app(sk=SimpleNamespace(entities=entities, relations=edges)),
                                  f"Čo je {name}?")
                self.assertEqual("NEEDS_CLARIFICATION", result["status"])
                self.assertNotIn("WRONG_TOPIC", result["message"])
        self.assertEqual([], self.legacy)

    def test_bundled_forms_qualifiers_and_diacritics_still_work(self):
        sk = SimpleNamespace(entities={"vapnik":{"type":"alias"},
                                       "vápnik":{"definition":"CALCIUM"},
                                       "sopky":{"type":"alias"},
                                       "sopka":{"definition_brief":"VOLCANO"},
                                       "plod":{"type":"alias"},
                                       "plod (rastlina)":{"definition":"FRUIT"}}, relations=[
            {"source": a, "target": b, "relation": "alias"}
            for a,b in (("vapnik","vápnik"), ("sopky","sopka"), ("plod","plod (rastlina)"))
        ])
        for asked, target, expected in (("vapnik","vápnik","CALCIUM"),
                                        ("sopky","sopka","VOLCANO"),
                                        ("plod","plod (rastlina)","FRUIT")):
            with self.subTest(asked=asked):
                result = self.ask(self.app(sk), f"Čo je {asked}?")
                self.assert_answer(result, target, "definition", expected)
                self.assertEqual("alias", result["audit_trace"]["resolution_type"])

    def test_auditor_rejects_mismatched_binding_even_with_matching_facts(self):
        from inspektor_general.auditor import inspect
        from inspektor_general.explanation_contract import ATTRIBUTE, Claim, Draft, Evidence, Request, TopicResolution
        for mode in ("alias", "normalized", "direct"):
            binding = TopicResolution("kvetináč", "kvetnica (poprad)", mode, "name")
            req = Request("SK", "kvetnica (poprad)", ("what", "definition"), binding)
            row = Evidence("E1", "SK", req.entity, "attribute", "definition", "WRONG_TOPIC", ())
            claim = Claim(ATTRIBUTE, req.entity, "definition", "WRONG_TOPIC", ("E1",))
            verdict = inspect(req, (row,), Draft(req, (claim,)), frozenset(),
                              attribute_keys={"definition"})
            self.assertEqual(("alias_topic_mismatch",), verdict.reasons)
            self.assertEqual("rejected", verdict.status)

    def test_existing_graph_corpus(self):
        graphs = {"SK": public_graph("autosave_kg.json"), "EN": public_graph("autosave_kg_en.json")}
        app = self.app(graphs["SK"], graphs["EN"])
        with (ROOT / "knowledge_packs/chemistry/iupac_sk.csv").open(encoding="utf-8-sig", newline="") as src:
            elements = list(csv.DictReader(src))
        checked = set()
        counts = {}
        for lang, defs, element_field in (("SK", SK_DEFINITIONS, "nazov"), ("EN", EN_DEFINITIONS, "name_en")):
            g = graphs[lang]
            before = deepcopy(g.__dict__)
            for row in elements:
                entity = row[element_field]
                if entity not in g.entities:
                    continue
                queries = (f"PROTONOVE CISLO {entity}", f"Aké je protónové číslo {entity}?", f"Značka {entity}") if lang == "SK" else (
                    f"Atomic number {entity}", f"How many protons does {entity} have?", f"Symbol for {entity}")
                for q, aspect, column in zip(queries, ["atomic_number","atomic_number","symbol"], ["protonove_cislo","protonove_cislo","znacka"]):
                    with self.subTest(lang=lang, entity=entity, q=q):
                        self.assert_answer(self.ask(app, q, lang), entity, aspect, row[column])
                checked.add((lang,entity))
            for entity in defs:
                canonical = {"europa": "europa (moon)"}.get(entity, entity)
                attrs = g.entities[canonical]
                expected = next(attrs[key] for key in ("definition_brief", "definition", "zhrnutie", "text") if attrs.get(key))
                ambiguous = {"chemia": "chémia", "biologia": "biológia"}.get(entity)
                for q in ([f"Čo je {entity}?", f"CO JE {entity.upper()}?"] if lang == "SK" else [f"What is {entity}?", f"WHAT IS {entity.upper()}?"]):
                    with self.subTest(lang=lang, entity=entity, q=q):
                        result = self.ask(app, q, lang)
                        if ambiguous:
                            self.assertEqual("AMBIGUOUS", result["status"])
                            self.assertIn(ambiguous, result["message"])
                            self.assertEqual([], result["evidence"])
                        elif (lang, entity) in {("SK", "zviera"), ("EN", "mixer")}:
                            # These saved summaries are mixed-sense index pages, not definitions.
                            self.assertEqual("gap", result["audit_trace"]["verdict"])
                            self.assertEqual([], result["evidence"])
                        else:
                            endings = {"kangaroo": "down from 53.2 million in 2013.",
                                       "macropus": "The type species is the eastern grey kangaroo."}
                            end = endings.get(entity)
                            if end:
                                self.assertIn(end, expected)
                            definition = expected.split(end, 1)[0] + end if end else expected.strip()
                            self.assert_answer(result, canonical, "definition", definition)
                material = f"Z čoho je {entity}?" if lang == "SK" else f"What is {entity} made of?"
                with self.subTest(lang=lang, entity=entity, q=material):
                    result = self.ask(app, material, lang)
                    if ambiguous:
                        self.assertEqual("AMBIGUOUS", result["status"])
                    else:
                        self.assertEqual(canonical, result.get("entity"))
                        self.assertEqual(["what", "material"], result["audit_trace"]["aspect"])
                        self.assertEqual("gap", result["audit_trace"]["verdict"])
                checked.add((lang, canonical))
            # Hold already-known entities to the same rule when the requested fact is not recorded.
            missing = (["syr", "drevo", "pôda", "slnko", "mesiac", "most"] if lang == "SK"
                       else ["lever", "inclined plane", "wheel and axle", "mechanical advantage", "building", "power"])
            for entity in missing:
                if entity not in g.entities:
                    continue
                query = f"Z čoho je {entity}?" if lang == "SK" else f"What is {entity} made of?"
                with self.subTest(lang=lang, entity=entity, q=query):
                    result = self.ask(app,query,lang)
                    self.assertEqual(entity, result.get("entity"))
                    self.assertEqual("gap", result["audit_trace"]["verdict"])
                checked.add((lang,entity))
            self.assertEqual(before, g.__dict__)
            counts[lang] = sum(l == lang for l,_ in checked)
        self.assertGreaterEqual(len(checked),100)
        self.assertEqual(self.legacy,[])
        print(f"CORPUS_DISTINCT={len(checked)} SK={counts['SK']} EN={counts['EN']}")

    def test_material_direction_and_slovak_inflection(self):
        g = SimpleNamespace(entities={"drevo":{"definition":"Materiál."},"stolička":{"definition":"Nábytok."},
                                      "lepidlo":{}},
                            relations=[{"source":"stolička","relation":"vyraba_sa_z","target":"drevo","source_url":"https://example.invalid/chair"},
                                       {"source":"drevo","relation":"vyraba_sa_z","target":"lepidlo","source_url":"https://example.invalid/wood"}])
        app = self.app(sk=g)
        result = self.ask(app,"Čo sa vyrába z dreva?")
        self.assert_answer(result,"drevo","products_from","drevo")
        self.assertEqual(["stolička"], [c["subject"] for c in result["audit_trace"]["claims"]])
        self.assert_answer(self.ask(app,"Z čoho je vyrobená stolička?"),"stolička","material","drevo")
        self.assertEqual([],self.legacy)

    def test_followup_with_and_without_context(self):
        g = SimpleNamespace(entities={"drevo":{"definition":"Materiál."},"stolička":{}},
                            relations=[{"source":"stolička","relation":"vyraba_sa_z","target":"drevo","source_url":"https://example.invalid/chair"}])
        app = self.app(sk=g)
        self.ask(app,"Čo je drevo?")
        follow = self.ask(app,"Čo sa z nich vyrába?")
        self.assert_answer(follow,"drevo","products_from","drevo")
        self.assertEqual("CONTEXT_FOLLOWUP",follow["inspektor"]["intent"])
        self.assertEqual("NEEDS_CLARIFICATION",self.ask(app,"Čo sa z nich vyrába?",session="new")["status"])
        self.assertEqual([],self.legacy)

    def test_precise_milk_type_requires_more_than_category_or_ingredient(self):
        g = SimpleNamespace(entities={"syr":{"definition":"Mliečny výrobok."}}, relations=[
            {"source":"syr","relation":"vyraba_sa_z","target":"mlieko"},
            {"source":"syr","relation":"vyraba_sa_z","target":"soľ"},
        ])
        app = self.app(sk=g)
        query = "Z AKÉHO MLIEKA SA VYRÁBA SYR?"
        result = self.ask(app,query)
        self.assertEqual("gap",result["audit_trace"]["verdict"])
        self.assertNotIn("Mliečny výrobok",result["message"])
        g.relations.append({"source":"syr","relation":"vyraba_sa_z","target":"kravské mlieko","source_url":"https://example.invalid/cheese"})
        self.assert_answer(self.ask(app,query),"syr","milk_type","kravské mlieko")
        self.assertEqual([],self.legacy)

    def test_plural_definition_then_missing_material_is_not_definition(self):
        g = SimpleNamespace(entities={"husle":{"definition":"Sláčikový nástroj."}}, relations=[])
        app = self.app(sk=g)
        self.assert_answer(self.ask(app,"ČO SÚ HUSLE?"),"husle","definition","Sláčikový nástroj.")
        result = self.ask(app,"Z čoho sú vyrobené husle?")
        self.assertEqual("gap",result["audit_trace"]["verdict"])
        self.assertNotIn("Sláčikový nástroj",result["response"])
        self.assertEqual([],self.legacy)

    def test_plural_unknown_definition_uses_existing_approval_route(self):
        self.ask(self.app(),"Čo sú neexistujúce husle?")
        self.assertEqual(["Čo sú neexistujúce husle?"],self.legacy)

    def test_real_oxygen_declension_use_and_definition(self):
        app = self.app(sk=public_graph("autosave_kg.json"))
        for q in ("Protonove cislo kyslik", "Aké je protónové číslo kyslíka?"):
            self.assert_answer(self.ask(app,q),"kyslík","atomic_number","8")
        self.assert_answer(self.ask(app,"Na čo sa používa kyslík?"),"kyslík","use","na dýchanie")
        result = self.ask(app,"Čo je kyslík?")
        self.assertIn("Kyslík je chemický prvok.",result["response"])
        self.assertEqual([],self.legacy)

    def test_english_material_use_composition_and_relation_direction(self):
        g = SimpleNamespace(entities={"violin":{"definition":"A musical instrument.","composition":"body and strings",
                                               "purpose":"making music"},"wood":{"definition":"A material."}},
                            relations=[{"source":"violin","relation":"made of","target":"wood","source_url":"https://example.invalid/violin"}])
        app = self.app(en=g)
        for q, name, aspect, value in [
            ("What is a violin made of?", "violin", "material", "wood"),
            ("What does a violin consist of?", "violin", "ingredients", "body and strings"),
            ("What is the violin used for?", "violin", "use", "making music"),
            ("What can be made from wood?", "wood", "products_from", "wood"),
        ]:
            with self.subTest(q=q):
                self.assert_answer(self.ask(app,q,"EN"),name,aspect,value)
        self.assertEqual([],self.legacy)

    def test_reverse_denied_relation_does_not_get_rendered(self):
        row={"source":"violin","relation":"made of","target":"wood","source_url":"https://example.invalid/violin"}
        g = SimpleNamespace(entities={"violin":{},"wood":{"definition":"A material."}}, relations=[row,dict(row,negated=True)])
        app = self.app(en=g)
        r=self.ask(app,"What is made from wood?","EN")
        self.assertEqual("rejected",r["audit_trace"]["verdict"])
        self.assertEqual([],r["evidence"])
        self.assertEqual([],self.legacy)


def load_tests(loader, suite, pattern):
    # Windows CI runs this regression file by exact name. Include the
    # focused suites there; full discovery already runs them separately.
    if pattern == "test_shared_question_routing.py":
        for name in (
            "test_animal_taxonomy", "test_chemical_notation", "test_comparison_profiles",
            "test_earth_reference", "test_element_classification",
            "test_learned_relation_queries",
        ):
            suite.addTests(loader.loadTestsFromName(name))
    return suite
