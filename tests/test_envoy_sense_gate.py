"""ENVOY pre-write sense gate: no network outside deterministic fixtures."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from hashlib import sha256
from pathlib import Path
import test_envoy_definitions as fixtures
from runtime5.kg_export_import_5 import KGExportImport5
from inspektor_general import envoy_write_guard as gate

class EnvoySenseGate(TestCase):
    setUp=fixtures.EnvoyDefinitions.setUp
    runtime=fixtures.EnvoyDefinitions.runtime
    api=fixtures.EnvoyDefinitions.api
    ask=fixtures.EnvoyDefinitions.ask
    def graph(self,lang):return self.app.kg_sk if lang=="sk" else self.app.kg_en
    def q(self,lang,name):return ("Čo je " if lang=="sk" else "What is ")+name+"?"
    def yes(self,lang):return "ÁNO" if lang=="sk" else "YES"
    def no(self,lang):return "NIE" if lang=="sk" else "NO"
    def persist(self):
        for lang in ("sk","en"):
            self.graph(lang).add_entity("fixture anchor",{"local_marker":"keep"})
            self.assertEqual("ok",KGExportImport5(self.graph(lang)).export_to_file(str(self.root/(lang+".json")))["status"])
    def state(self):
        return [(sha256((self.root/(l+".json")).read_bytes()).hexdigest() if (self.root/(l+".json")).exists() else None,
                 deepcopy(self.graph(l).entities),deepcopy(self.graph(l).relations)) for l in ("sk","en")]
    def lookup(self,lang,name,session="user"):
        n=len(self.calls)
        q=self.ask(self.q(lang,name),lang,session)
        self.assertIn("[ÁNO/NIE]" if lang=="sk" else "[YES/NO]",q["message"],q)
        self.assertEqual(n,len(self.calls))
        return self.ask(self.yes(lang),lang,session)
    def record(self,lang,name,title,body,**kw):
        self.records[lang,name.casefold()]=fixtures.page(title,body,lang,**kw)
    def check_no_write(self,before):
        self.assertEqual(before,self.state())
    def test_exact_ordinary_wrong_sense_first_yes_never_writes(self):
        self.persist()
        for lang,name,title,body in (
            ("sk","časomiera","Časomerný veršový systém","Časomerný veršový systém je systém veršov v poézii."),
            ("en","spring","Spring","Spring is a season between winter and summer."),
            ("en","second","Second","Second is an ordinal number indicating a position."),
        ):
            with self.subTest(lang=lang,name=name):
                self.record(lang,name,title,body)
                if name.casefold()!=title.casefold():self.redirects[lang,name.casefold()]=title
                before=self.state();r=self.lookup(lang,name)
                self.assertIn(r["status"],("NEEDS_CLARIFICATION","pending_confirmation"),r)
                self.check_no_write(before)
                self.ask(self.no(lang),lang);self.ask(self.yes(lang),lang);self.check_no_write(before)
                self.app=self.runtime();self.check_no_write(before)
    def test_two_choices_no_first_article_selection_and_scoped_save(self):
        self.persist()
        for lang,stem,first,second,body in (
            ("sk","velon","Velon (zariadenie)","Velon (umenie)","Velon je zariadenie na meranie."),
            ("en","vorlen","Vorlen (device)","Vorlen (art)","Vorlen is an instrument for measurement."),
        ):
            self.results[lang,stem]=[second,first,stem.title()]
            self.record(lang,first,first,body)
            before=self.state();r=self.lookup(lang,stem)
            self.assertEqual("ENVOY_MEANING_CHOICE",r["inspektor"]["intent"],r)
            self.assertIn(first,r["message"]);self.assertIn(second,r["message"])
            self.check_no_write(before)
            self.assertFalse(any("titles" in args for l,args in self.calls if l==lang and args.get("titles")==[first]))
            r=self.ask(first,lang);self.assertEqual("ENVOY_MEANING_APPROVAL",r["inspektor"]["intent"],r)
            r=self.ask(self.yes(lang),lang);self.assertEqual("ENVOY_WRITE_CONFIRMATION",r["inspektor"]["intent"],r)
            self.check_no_write(before);n=len(self.calls)
            r=self.ask(self.yes(lang),lang);self.assertEqual("audited",r["audit_trace"]["verdict"],r)
            self.assertNotIn(stem,self.graph(lang).entities)
            self.assertIn(first.casefold(),self.graph(lang).entities)
            self.assertEqual(n,len(self.calls))
            self.app=self.runtime()
            self.assertIn(first.casefold(),self.graph(lang).entities)
            self.assertNotIn(stem,self.graph(lang).entities)
            offline=self.ask(self.q(lang,first),lang)
            self.assertEqual("audited",offline["audit_trace"]["verdict"],offline)
            self.assertEqual(n,len(self.calls))
    def test_explicit_domain_conflict_and_unrelated_redirect(self):
        self.persist()
        for lang,topic,title,body in (
            ("sk","zvanor v optike","Zvanor (hudba)","Zvanor je druh hudby."),
            ("en","farnex in optics","Farnex (music)","Farnex is a musical form."),
            ("sk","časomiera","Časomerný veršový systém","Časomerný veršový systém je systém veršov."),
            ("en","morkex","Completely different","Completely different is a fictional topic."),
        ):
            before=self.state()
            r=gate.preview(topic,{"title":title,"summary":body,
                "provenance":{"origin":"Wikipedia / Envoy","article_title":title,
                "source_url":fixtures.page(title,body,lang)["canonicalurl"]},"scope_kind":"redirect"},lang.upper())
            self.assertIn(r["status"],("NOT_FOUND","NEEDS_CLARIFICATION"),r)
            self.assertNotIn("envoy_write_candidate",r)
            self.check_no_write(before)
    def test_synthetic_exact_pages_require_separate_local_consent_and_restart(self):
        self.persist()
        for lang in ("sk","en"):
            for i in range(12):
                # Distinct lexical stems, not artificial one-letter typos
                # that intentionally activate the existing typo resolver.
                name=("zv" if lang=="sk" else "xv")+("lomark","bexurk","cazint","dofrel","enpakz","fugnis","giltev","harnox","ivodat","jeksum","kulpez","moxybr")[i]
                body=(name.capitalize()+" je zariadenie na meranie." if lang=="sk" else name.capitalize()+" is a measuring instrument.")
                self.record(lang,name,name.capitalize(),body)
                before=self.state();r=self.lookup(lang,name)
                self.assertEqual("ENVOY_WRITE_CONFIRMATION",r["inspektor"]["intent"],r)
                self.check_no_write(before);n=len(self.calls)
                if i%2:
                    self.ask(self.no(lang),lang);self.ask(self.yes(lang),lang);self.check_no_write(before)
                else:
                    done=self.ask(self.yes(lang),lang)
                    self.assertEqual("audited",done["audit_trace"]["verdict"],done)
                    self.assertIn(name,self.graph(lang).entities)
                    self.assertEqual(before[1 if lang=="sk" else 0],self.state()[1 if lang=="sk" else 0])
                    self.app=self.runtime();offline=self.ask(self.q(lang,name),lang)
                    self.assertEqual("audited",offline["audit_trace"]["verdict"],offline)
                    self.assertIn(body,offline["message"])
                self.assertEqual(n,len(self.calls))
    def test_expiry_duplicate_wrong_session_language_channel_and_new_topic(self):
        self.persist()
        for lang,name in (("sk","zorvin"),("en","zarvon")):
            body=(name.capitalize()+" je zariadenie." if lang=="sk" else name.capitalize()+" is a device.")
            self.record(lang,name,name.capitalize(),body);before=self.state()
            self.lookup(lang,name);n=len(self.calls)
            self.ask(self.yes(lang),lang,session="other");self.check_no_write(before)
            self.app.process({"input":self.yes(lang),"language":lang.upper(),"session_id":"user","channel":"terminal"})
            self.check_no_write(before)
            self.ask(self.no(lang),lang);self.ask(self.yes(lang),lang);self.check_no_write(before)
            self.lookup(lang,name)
            self.ask(self.yes("en" if lang=="sk" else "sk"),"en" if lang=="sk" else "sk")
            self.ask(self.yes(lang),lang);self.check_no_write(before)
            self.lookup(lang,name);self.ask("Čo je voda?" if lang=="sk" else "What is water?",lang)
            self.ask(self.yes(lang),lang);self.check_no_write(before)
            self.lookup(lang,name)
            with patch.object(gate,"monotonic",return_value=10**12):
                self.assertEqual("EXPIRED",self.ask(self.yes(lang),lang)["status"])
            self.ask(self.yes(lang),lang);self.check_no_write(before)
            self.lookup(lang,name);self.app=self.runtime()
            self.ask(self.yes(lang),lang);self.check_no_write(before)
    def test_missing_url_incomplete_wrong_url_and_subject_fail_closed(self):
        self.persist()
        for lang in ("sk","en"):
            name="zermix" if lang=="sk" else "vermix"
            good=name.capitalize()+(" je zariadenie." if lang=="sk" else " is a device.")
            for kind in ("missing","incomplete","wrong_url","wrong_subject","disambiguation"):
                body={"missing":good,"incomplete":good.rstrip("."),"wrong_url":good,
                      "wrong_subject":"Different topic is a device." if lang=="en" else "Iný pojem je zariadenie.",
                      "disambiguation":name.capitalize()+(" môže označovať viac významov." if lang=="sk" else " may refer to several subjects.")}[kind]
                self.record(lang,name,name.capitalize(),body,source=kind!="missing")
                if kind=="wrong_url":self.records[lang,name]["canonicalurl"]=f"https://{lang}.wikipedia.org/wiki/Other"
                before=self.state();r=self.lookup(lang,name)
                self.assertIn(r["status"],("NOT_FOUND","NEEDS_CLARIFICATION"),r)
                self.assertNotEqual("ENVOY_WRITE_CONFIRMATION",r["inspektor"]["intent"])
                self.ask(self.yes(lang),lang);self.check_no_write(before)
    def test_auditor_veto_and_atomic_write_failure(self):
        self.persist()
        for lang,name in (("sk","zvonex"),("en","velnex")):
            body=name.capitalize()+(" je zariadenie." if lang=="sk" else " is a device.")
            self.record(lang,name,name.capitalize(),body)
            before=self.state();self.lookup(lang,name)
            from inspektor_general import auditor
            with patch.object(auditor,"inspect",return_value=auditor.Verdict("rejected",reasons=("fixture_veto",))):
                result=self.ask(self.yes(lang),lang)
                self.assertEqual("NOT_FOUND",result["status"],result)
            self.check_no_write(before)
            self.lookup(lang,name)
            with patch("inspektor_general.targeted_envoy.os.replace",side_effect=OSError("test")):
                self.assertEqual("ERROR",self.ask(self.yes(lang),lang)["status"])
            self.check_no_write(before)
    def test_existing_definition_inserted_between_turns_is_never_overwritten(self):
        self.persist()
        for lang,name in (("sk","zonyx"),("en","vonyx")):
            body=name.capitalize()+(" je zariadenie." if lang=="sk" else " is a device.")
            self.record(lang,name,name.capitalize(),body);self.lookup(lang,name)
            g=self.graph(lang);g.add_entity(name,{"definition":"Existing trusted definition."})
            KGExportImport5(g).export_to_file(str(self.root/(lang+".json")))
            before=self.state();r=self.ask(self.yes(lang),lang)
            self.assertEqual("NOT_FOUND",r["status"],r);self.check_no_write(before)
    def test_targeted_aspect_requires_new_local_write_approval(self):
        self.persist()
        for lang,name,q,body in (
            ("sk","zerlix","Na čo slúži zerlix?","Zerlix sa používa na meranie."),
            ("en","farlix","What is farlix used for?","Farlix is used for measurement."),
        ):
            g=self.graph(lang);g.add_entity(name,{"definition":"Existing local definition."})
            KGExportImport5(g).export_to_file(str(self.root/(lang+".json")))
            self.record(lang,name,name.capitalize(),body)
            before=self.state();self.assertEqual("ENVOY_PROPOSAL",self.ask(q,lang)["status"])
            r=self.ask(self.yes(lang),lang);self.assertEqual("ENVOY_WRITE_CONFIRMATION",r["inspektor"]["intent"],r)
            candidate_label="candidate evidence" if lang=="en" else "kandidát na uloženie"
            stored_label="(stored attribute)" if lang=="en" else "(uložený podklad)"
            saved_label="Evidence saved." if lang=="en" else "Podklad uložený."
            self.assertEqual("pending",r["answer_state"])
            self.assertIn(candidate_label,r["source_details"])
            self.assertNotIn(stored_label,r["source_details"])
            self.assertIn("C1:",r["source_details"]);self.assertIn("E1:",r["source_details"])
            self.assertIn(self.records[lang,name]["canonicalurl"],r["source_details"])
            self.check_no_write(before);declined=self.ask(self.no(lang),lang);self.check_no_write(before)
            self.assertEqual("cancelled",declined["answer_state"]);self.assertNotIn(saved_label,declined["message"])
            self.ask(q,lang);self.ask(self.yes(lang),lang)
            with patch("inspektor_general.targeted_envoy.os.replace",side_effect=OSError("test")):
                failed=self.ask(self.yes(lang),lang)
            self.assertEqual("error",failed["answer_state"]);self.assertNotIn(saved_label,failed["message"])
            self.check_no_write(before)
            self.ask(q,lang);self.ask(self.yes(lang),lang)
            with patch("inspektor_general.targeted_envoy.monotonic",return_value=10**12):
                expired=self.ask(self.yes(lang),lang)
            self.assertEqual("cancelled",expired["answer_state"]);self.assertNotIn(saved_label,expired["message"])
            self.check_no_write(before)
            self.ask(q,lang);preview=self.ask(self.yes(lang),lang);n=len(self.calls)
            done=self.ask(self.yes(lang),lang)
            self.assertEqual("audited",done["audit_trace"]["verdict"],done)
            self.assertEqual(preview["audit_trace"],done["audit_trace"])
            self.assertIn(stored_label,done["source_details"]);self.assertNotIn(candidate_label,done["source_details"])
            self.assertIn(saved_label,done["message"])
            self.assertIn("envoy_aspect_use",g.entities[name]["attributes"])
            self.assertEqual(n,len(self.calls))
            self.app=self.runtime()
            restarted=self.ask(q,lang)
            self.assertEqual(done["audit_trace"],restarted["audit_trace"])
            self.assertNotIn(saved_label,restarted["message"])
            self.assertIn(stored_label,restarted["source_details"])
            self.assertEqual(n,len(self.calls))
    def test_direct_legacy_never_writes_without_inspector_session(self):
        self.persist();before=self.state()
        self.record("en","verlon","Verlon","Verlon is a device.")
        self.app._process_legacy({"input":"What is Verlon?","language":"EN"})
        result=self.app._process_legacy({"input":"YES","language":"EN"})
        self.assertEqual("pending_confirmation",result["status"],result)
        self.app._process_legacy({"input":"YES","language":"EN"})
        self.check_no_write(before)


    def test_raw_html_normalizer_cannot_import_nodes_or_measurements(self):
        self.persist()
        before=self.state()
        self.app.envoy_normalizer.normalize("<html><head><title>Fixture weird concept</title></head><body><p>Fixture weird concept is a device. Weight 10 kg. This fictional page describes several invented objects.</p></body></html>")
        self.check_no_write(before)

    def test_explicit_free_context_full_runtime_mock(self):
        self.persist()
        for lang,query,title,body in (
            ("sk","Čo je časomiera na meranie času?","Časomerný veršový systém","Časomerný veršový systém je systém veršov v poézii."),
            ("en","What is a second as a unit of time?","Second","Second is an ordinal number indicating a position."),
            ("sk","Čo je zarnox v umení?","Zarnox (zariadenie)","Zarnox je zariadenie na meranie."),
            ("en","What is a fralux in engineering?","Fralux (art)","Fralux is a form of art."),
        ):
            before=self.state();r=self.ask(query,lang)
            self.assertIn("[ÁNO/NIE]" if lang=="sk" else "[YES/NO]",r["message"],r)
            session=self.app.inspektor_general.sessions[("user","chat",lang.upper())]
            name=session.state["last_queried_entity"]
            self.record(lang,name,title,body);self.redirects[lang,name.casefold()]=title
            r=self.ask(self.yes(lang),lang)
            self.assertEqual("NEEDS_CLARIFICATION",r["status"],r)
            self.ask(self.yes(lang),lang);self.check_no_write(before)

    def test_source_identity_does_not_remove_case_or_diacritics(self):
        for lang,title,wrong in (("sk","Čap","Cap"),("en","CO","Co")):
            source={"origin":"Wikipedia / Envoy","article_title":title,
                    "source_url":fixtures.page(wrong,"Fixture.",lang)["canonicalurl"]}
            self.assertFalse(gate._source_valid(source,title,lang.upper()))
            source["source_url"]=fixtures.page(title,"Fixture.",lang)["canonicalurl"]
            self.assertTrue(gate._source_valid(source,title,lang.upper()))
