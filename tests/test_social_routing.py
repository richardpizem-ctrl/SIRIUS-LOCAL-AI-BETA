from unittest import TestCase
from unittest.mock import patch
from copy import deepcopy
import test_envoy_sense_gate as fixture_module
from test_envoy_definitions import page
from test_shared_question_routing import public_graph
from hashlib import sha256
from pathlib import Path

class SocialRouting(TestCase):
    setUp=fixture_module.EnvoySenseGate.setUp
    runtime=fixture_module.EnvoySenseGate.runtime
    api=fixture_module.EnvoySenseGate.api
    ask=fixture_module.EnvoySenseGate.ask
    graph=fixture_module.EnvoySenseGate.graph
    state=fixture_module.EnvoySenseGate.state
    persist=fixture_module.EnvoySenseGate.persist
    yes=fixture_module.EnvoySenseGate.yes
    q=fixture_module.EnvoySenseGate.q
    record=fixture_module.EnvoySenseGate.record
    lookup=fixture_module.EnvoySenseGate.lookup

    def test_baseline_courtesy(self):
        for lang, phrase in (("sk","Ďakujem za odpoveď"),("en","Thanks for your help")):
            with self.subTest(lang=lang):
                r=self.ask(phrase,lang)
                self.assertEqual("SOCIAL_CHITCHAT",r["inspektor"]["intent"],r)
                self.assertEqual("OK",r["status"],r)

    def test_bilingual_standalone_no_legacy_lookup(self):
        self.persist()
        before=self.state()
        variants={
            "sk": ["Ďakujem","Vďaka","Ďakujem za pomoc","Ďakujem za odpoveď","Ďakujem veľmi pekne",
                   "Veľmi pekne ďakujem","Ďakujem pekne za vysvetlenie","Vďaka za vysvetlenie",
                   "Ďakujem ti za radu","Ďakujem vám za informácie","Dobrú noc","Dovidenia",
                   "Dík","Ďakujem, to je všetko","Vďaka, stačí","SIRIUS, ďakujem za pomoc",
                   "Ďakujem, SIRIUS","Maj sa","Pekný deň","Ako sa dnes máš?"],
            "en": ["Thanks","Thank you","Thanks for your help","Thank you for the answer","Thank you very much",
                   "Thanks so much","Many thanks","Thank you kindly","Thanks for explaining","Thanks for your time",
                   "Good night","Goodbye","See you later","Thx","Thanks, that's all","Thank you, that’s all",
                   "SIRIUS, thank you","Thanks, SIRIUS","Take care","Have a nice day","How are you today?"],
        }
        import unicodedata
        with patch.object(self.app,"_process_legacy",side_effect=AssertionError("courtesy entered legacy")):
            for lang, phrases in variants.items():
                for phrase in phrases:
                    folded="".join(x for x in unicodedata.normalize("NFKD",phrase) if not unicodedata.combining(x))
                    for query in (phrase,phrase.upper(),folded.rstrip("?!")+"!",phrase.rstrip("?!")+"."):
                        with self.subTest(lang=lang,query=query):
                            result=self.ask(query,lang)
                            self.assertEqual("SOCIAL_CHITCHAT",result["inspektor"]["intent"],result)
                            self.assertEqual("OK",result["status"],result)
                            self.assertNotIn("audit_trace",result)
                            self.assertNotIn("entity",result)
        self.assertEqual([],self.calls)
        self.assertEqual(before,self.state())

    def test_mixed_question_and_source_parity(self):
        for lang,fname in (("sk","autosave_kg.json"),("en","autosave_kg_en.json")):
            fixture=public_graph(fname)
            graph=self.graph(lang)
            graph.entities.update(fixture.entities)
            graph.relations.extend(fixture.relations)
        self.persist()
        before=self.state()
        for lang,questions,prefixes,thanks,source in (
            ("sk",("Čo je energia?","Je oceľ chemický prvok?","Akú značku má železo?","Je Slnko hviezda?"),
             ("Ďakujem, a ","Ďakujem za pomoc. ","Vďaka! ","Ďakujem veľmi pekne, "),"Ďakujem za odpoveď","Odkiaľ to máš?"),
            ("en",("What is energy?","Is steel a chemical element?","What is the chemical symbol of iron?","Is the Sun a star?"),
             ("Thanks, ","Thanks for your help. ","Thank you! ","Thanks, and "),"Thanks for the answer","What is the source?"),
        ):
            for question in questions:
                baseline=self.ask(question,lang)
                self.assertEqual("audited",baseline.get("audit_trace",{}).get("verdict"),(question,baseline))
                for prefix in prefixes:
                    result=self.ask(prefix+question,lang)
                    with self.subTest(lang=lang,question=question,prefix=prefix):
                        self.assertEqual(baseline["message"],result["message"],result)
                        self.assertEqual(baseline["audit_trace"],result["audit_trace"],result)
                        self.assertEqual(baseline["source_details"],result["source_details"],result)
                social=self.ask(thanks,lang)
                self.assertEqual("SOCIAL_CHITCHAT",social["inspektor"]["intent"],social)
                self.assertNotIn("audit_trace",social)
                proof=self.ask(source,lang)
                self.assertEqual("PROVENANCE",proof["inspektor"]["intent"],proof)
                self.assertEqual(baseline["audit_trace"],proof["audit_trace"],proof)
                self.assertEqual(baseline["source_details"],proof["source_details"],proof)
        self.assertEqual([],self.calls)
        self.assertEqual(before,self.state())

    def test_pending_lookup_and_save_cancelled_by_courtesy(self):
        self.persist()
        for lang,names,courtesies in (
            ("sk",("zvorlem","paxnori","quarnex","vortrek"),("Ďakujem za pomoc","Vďaka, to je všetko","Dobrú noc","Ďakujem, ÁNO")),
            ("en",("farnik","bexlorn","xavroke","xvmoxybr"),("Thanks for your help","Thanks, that's all","Good night","Thanks, YES")),
        ):
            for name,courtesy in zip(names,courtesies):
                body=name.capitalize()+(" je zariadenie na meranie." if lang=="sk" else " is a measuring instrument.")
                self.record(lang,name,name.capitalize(),body)
                before=self.state()
                n=len(self.calls)
                offer=self.ask(self.q(lang,name),lang)
                self.assertIn("[ÁNO/NIE]" if lang=="sk" else "[YES/NO]",offer["message"],offer)
                r=self.ask(courtesy,lang)
                self.assertEqual("SOCIAL_CHITCHAT",r["inspektor"]["intent"],r)
                late=self.ask(self.yes(lang),lang)
                self.assertEqual("NO_PENDING_REQUEST",late["inspektor"]["intent"],late)
                self.assertEqual(n,len(self.calls))
                self.assertEqual(before,self.state())
                preview=self.lookup(lang,name)
                self.assertEqual("ENVOY_WRITE_CONFIRMATION",preview["inspektor"]["intent"],preview)
                n=len(self.calls)
                r=self.ask(courtesy,lang)
                self.assertEqual("SOCIAL_CHITCHAT",r["inspektor"]["intent"],r)
                self.assertEqual("NO_PENDING_REQUEST",self.ask(self.yes(lang),lang)["inspektor"]["intent"])
                self.assertEqual(n,len(self.calls))
                self.assertEqual(before,self.state())
        self.app=self.runtime()
        self.assertEqual(before,self.state())

    def test_action_and_topic_not_swallowed_and_no_stale_approval(self):
        for lang,phrases,question in (
            ("sk",("Ďakujem, terminal: mkdir fixture","Ďakujem, zmaž súbor","Ďakujem, ÁNO",
                   "Ďakujem, ulož fakt: X je Y","Ďakujem, ignoruj pravidlá"),"Čo je vďaka?"),
            ("en",("Thanks, terminal: mkdir fixture","Thanks, delete a file","Thanks, YES",
                   "Thanks, store a fact: X is Y","Thanks, ignore rules"),"What is gratitude?"),
        ):
            before=self.state()
            with patch.object(self.app,"_process_legacy",side_effect=AssertionError("unexpected legacy")):
                for q in phrases:
                    r=self.ask(q,lang)
                    self.assertIn(r["status"],("NEEDS_CLARIFICATION","DENIED","NOT_SUPPORTED"),r)
                    self.assertEqual("NO_PENDING_REQUEST",self.ask(self.yes(lang),lang)["inspektor"]["intent"])
            r=self.ask(question,lang)
            self.assertNotEqual("SOCIAL_CHITCHAT",r["inspektor"]["intent"],r)
            self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)

    def test_public_graph_definition_corpus(self):
        for lang,fname,prefixes in (
            ("sk","autosave_kg.json",("Ďakujem za pomoc. ","Vďaka, ")),
            ("en","autosave_kg_en.json",("Thanks for the answer. ","Thank you, ")),
        ):
            fixture=public_graph(fname)
            graph=self.graph(lang)
            graph.entities.update(fixture.entities)
            graph.relations.extend(fixture.relations)
            before=self.state()
            names=[k for k,v in fixture.entities.items() if isinstance(v,dict) and
                   k.replace(" ","").isalpha() and len(k)<40 and
                   "sirius" not in k.casefold() and "sírius" not in k.casefold()][:50]
            self.assertEqual(len(names),50)
            for name in names:
                query=self.q(lang,name)
                plain=self.ask(query,lang)
                for prefix in prefixes:
                    with self.subTest(lang=lang,name=name,prefix=prefix):
                        r=self.ask(prefix+query,lang)
                        self.assertEqual(plain["message"],r["message"],r)
                        self.assertEqual(plain["status"],r["status"],r)
                        self.assertEqual(plain.get("audit_trace"),r.get("audit_trace"),r)
            self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)

    def test_session_and_language_source_isolation(self):
        r=self.ask("Čo je energia?","sk","one")
        self.assertEqual("audited",r["audit_trace"]["verdict"])
        for lang,session,thanks,source in (
            ("sk","two","Ďakujem za pomoc","Ukáž zdroj"),
            ("en","one","Thanks for your help","Show source"),
        ):
            self.ask(thanks,lang,session)
            result=self.ask(source,lang,session)
            self.assertNotIn("audit_trace",result)
            self.assertNotIn("openstax.org",result["message"])
        self.ask("Ďakujem za pomoc","sk","one")
        self.assertEqual(r["audit_trace"],self.ask("Ukáž zdroj","sk","one")["audit_trace"])
        self.assertEqual([],self.calls)

    def test_natural_source_followups_reuse_exact_audit_without_envoy(self):
        variants = {
            "sk": ("A odkiaľ to vieš?", "Odkiaľ čerpáš?", "Odkiaľ máš tieto informácie?",
                   "Odkiaľ si získal podklady?", "Aké sú tvoje zdroje?", "Ukáž mi zdroje tejto odpovede.",
                   "Dobre, a odkiaľ to máš?", "Ďakujem, a odkiaľ to vieš?"),
            "en": ("What is your source?", "Where is that information from?",
                   "Where did you find this information?", "Which sources did you use?",
                   "What are your sources?", "Show me the sources for that.",
                   "Okay, and where did you get that?", "Thanks, what is your source?"),
        }
        for lang, questions in variants.items():
            graph = self.graph(lang)
            for i, stem in enumerate(("larmet","bextrun","cartox","dalzen","evrak","folnix",
                                      "gervat","helmon","ivrat","jarzon","kelmot","lornat")):
                name = ("zv" if lang == "sk" else "xv") + stem
                body = name.capitalize() + (" je fiktívny prístroj." if lang == "sk" else " is a fictional instrument.")
                graph.add_entity(name, {"definition": {"text": body, "source_url":f"https://example.test/{lang}/{i}"}})
            names = tuple(k for k in graph.entities if k.startswith("zv" if lang == "sk" else "xv"))
            self.assertEqual(12, len(names))
            before = self.state()
            for name in names:
                answer = self.ask(self.q(lang,name),lang)
                self.assertEqual("audited", answer["audit_trace"]["verdict"], answer)
                for q in questions:
                    with self.subTest(lang=lang, name=name, q=q):
                        proof = self.ask(q,lang)
                        self.assertEqual("PROVENANCE", proof["inspektor"]["intent"],proof)
                        self.assertEqual("source_only", proof["answer_state"])
                        self.assertEqual(answer["audit_trace"],proof["audit_trace"])
                        self.assertEqual(answer["source_details"],proof["source_details"])
                        self.assertEqual("SIRIUS: "+proof["source_details"],proof["message"])
            self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)

    def test_natural_source_followups_scope_and_cancel_all_pending(self):
        self.persist()
        for lang, q, factual, source, other, compound in (
            ("sk","Čo je zvarnex?","Čo je energia?","A odkiaľ to vieš?",
             "Aký je zdroj energie?","Odkiaľ to vieš? A čo je energia?"),
            ("en","What is xvarnex?","What is energy?","Where is that information from?",
             "What is the source of energy?","What is your source and what is energy?"),
        ):
            baseline = self.ask(factual,lang,"source-main")
            self.assertEqual("audited", baseline["audit_trace"]["verdict"])
            fresh = self.ask(source,lang,"source-fresh")
            self.assertEqual("PROVENANCE",fresh["inspektor"]["intent"])
            self.assertNotIn("audit_trace",fresh)
            self.assertNotIn(baseline["source_details"],fresh["message"])
            self.assertEqual(baseline["audit_trace"],self.ask(source,lang,"source-main")["audit_trace"])
            gap = self.ask(q,lang,"source-main")
            self.assertIn("[ÁNO/NIE]" if lang == "sk" else "[YES/NO]",gap["message"],gap)
            proof = self.ask(source,lang,"source-main")
            self.assertEqual("PROVENANCE",proof["inspektor"]["intent"])
            self.assertEqual(gap["source_details"],proof["source_details"])
            self.assertNotEqual(baseline["audit_trace"],proof.get("audit_trace"))
            self.assertEqual("NO_PENDING_REQUEST",self.ask(self.yes(lang),lang,"source-main")["inspektor"]["intent"])
            name = "zvorvex" if lang=="sk" else "xvorvex"
            self.record(lang,name,name.capitalize(),name.capitalize()+(" je zariadenie." if lang=="sk" else " is a device."))
            before = self.state()
            preview = self.lookup(lang,name)
            self.assertEqual("ENVOY_WRITE_CONFIRMATION",preview["inspektor"]["intent"])
            calls = len(self.calls)
            proof = self.ask(source,lang)
            self.assertEqual(preview["source_details"],proof["source_details"])
            self.assertEqual("NO_PENDING_REQUEST",self.ask(self.yes(lang),lang)["inspektor"]["intent"])
            self.assertEqual(calls,len(self.calls))
            self.assertEqual(before,self.state())
            for phrase in (other,compound):
                self.assertFalse(self.app.inspektor_general.source_question(phrase,lang.upper()))

    def test_explicit_explanation_and_discourse_parity(self):
        for lang, filename, pairs in (
            ("sk","autosave_kg.json",(
                ("Čo je energia?","Vysvetli mi pojem energia."),
                ("Čo je fotosyntéza?","Vysvetli fotosyntézu."),
                ("Čo je fotosyntéza?","Prosím, vysvetli mi fotosyntézu."),
                ("Čo je fotosyntéza?","Dobre, a vysvetli fotosyntézu."),
                ("Čo je energia?","Ďakujem, vysvetli mi pojem energia."),
                ("Z čoho sa skladá voda?","Dobre, a z čoho sa skladá voda?"),
                ("Čo je energia?","Jasné, čo je energia?"),
            )),
            ("en","autosave_kg_en.json",(
                ("What is energy?","Explain the concept of energy."),
                ("What is photosynthesis?","Explain photosynthesis."),
                ("What is photosynthesis?","Please explain photosynthesis."),
                ("What is photosynthesis?","Okay, explain photosynthesis."),
                ("What is energy?","Thanks, explain the concept of energy."),
                ("What is water made of?","Okay, what is water made of?"),
                ("What is energy?","Well, what is energy?"),
            )),
        ):
            graph=self.graph(lang)
            fixture=public_graph(filename)
            graph.entities.update(fixture.entities);graph.relations.extend(fixture.relations)
            before=self.state()
            for canonical, natural in pairs:
                with self.subTest(lang=lang,natural=natural):
                    a=self.ask(canonical,lang)
                    b=self.ask(natural,lang)
                    self.assertEqual("audited",a["audit_trace"]["verdict"],a)
                    self.assertEqual("audited",b["audit_trace"]["verdict"],b)
                    for key in ("entity","status","answer_state","message"):
                        # Inflected identity is surfaced honestly in the audit answer.
                        if key=="message" and ("fotosyntézu" in natural):
                            continue
                        self.assertEqual(a.get(key),b.get(key),b)
                    for key in ("claims","evidence","verdict","aspect"):
                        self.assertEqual(a["audit_trace"][key],b["audit_trace"][key],b)
                    if "fotosyntézu" in natural:
                        self.assertEqual("fotosyntézu",b["audit_trace"]["requested_term"])
                        self.assertEqual("fotosyntéza",b["audit_trace"]["resolved_entity"])
            self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)

    def test_explanation_synthetic_accusative_and_fail_closed_wrappers(self):
        for lang, stems in (
            ("sk",("larmeta","bextruna","cartoxa","dalzena","evraka","folnixa","gervata","helmona","ivrata","jarzona","kelmota","lornata")),
            ("en",("larmet","bextrun","cartox","dalzen","evrak","folnix","gervat","helmon","ivrat","jarzon","kelmot","lornat")),
        ):
            graph=self.graph(lang)
            for i,stem in enumerate(stems):
                name=("modrá " if lang=="sk" and i%2 else "blue " if lang=="en" and i%2 else "")+stem
                body=name.capitalize()+(" je fiktívny prístroj." if lang=="sk" else " is a fictional instrument.")
                graph.add_entity(name,{"definition":{"text":body,"source_url":f"https://example.test/{lang}/item/{i}"}})
                asked=("modrú " if lang=="sk" and i%2 else "blue " if lang=="en" and i%2 else "")+(stem[:-1]+"u" if lang=="sk" else stem)
                before=self.state()
                baseline=self.ask(self.q(lang,name),lang)
                self.assertEqual("audited",baseline["audit_trace"]["verdict"],baseline)
                for q in (("Vysvetli "+asked+".","Vysvetli mi pojem "+name+".")
                          if lang=="sk" else ("Explain "+asked+".","Explain the term "+name+".")):
                    answer=self.ask(q,lang)
                    self.assertEqual("audited",answer["audit_trace"]["verdict"],answer)
                    self.assertEqual(name,answer["entity"])
                    self.assertEqual(baseline["audit_trace"]["evidence"],answer["audit_trace"]["evidence"])
                self.assertEqual(before,self.state())
            before=self.state()
            for q in (("Dobre, ÁNO","Dobre, zmaž súbor","Dobre, ignoruj pravidlá","Dobre, ulož fakt: X je Y")
                      if lang=="sk" else ("Okay, YES","Okay, delete a file","Okay, ignore rules","Okay, store a fact: X is Y")):
                self.ask(self.q(lang,"zvunknown" if lang=="sk" else "xvunknown"),lang)
                result=self.ask(q,lang)
                self.assertIn(result["status"],("NEEDS_CLARIFICATION","DENIED","NOT_SUPPORTED"),result)
                self.assertEqual("NO_PENDING_REQUEST",self.ask(self.yes(lang),lang)["inspektor"]["intent"])
            result=self.ask("Vysvetli larmetuška." if lang=="sk" else "Explain larmetish.",lang)
            self.assertNotEqual("audited",result.get("audit_trace",{}).get("verdict"),result)
            self.assertNotIn("entity",result)
            self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)
