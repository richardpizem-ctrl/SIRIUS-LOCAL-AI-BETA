"""A01: legacy factual read boundary, provenance and restart."""
from copy import deepcopy
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
import test_envoy_definitions as fixtures
from runtime5.kg_export_import_5 import KGExportImport5
from inspektor_general import auditor
from inspektor_general.explanation_contract import Evidence,Request,Claim,Draft,RELATION
from inspektor_general.legacy_gate import read_request

class LegacyAuditGate(TestCase):
    setUp=fixtures.EnvoyDefinitions.setUp
    runtime=fixtures.EnvoyDefinitions.runtime
    api=fixtures.EnvoyDefinitions.api
    ask=fixtures.EnvoyDefinitions.ask
    def graph(self,lang):return self.app.kg_en if lang=="en" else self.app.kg_sk
    def snapshot(self):
        return deepcopy([(g.entities,g.relations) for g in (self.app.kg_sk,self.app.kg_en)])
    def assert_held(self,res,poison):
        self.assertNotIn(poison.casefold(),res.get("message","").casefold(),res)
        self.assertNotIn(poison.casefold(),res.get("source_details","").casefold(),res)
        tr=res.get("audit_trace") or {}
        self.assertNotEqual("audited",tr.get("verdict"),res)
        self.assertFalse(tr.get("claims"),res)
    def test_second_fragment_runtime_and_restart(self):
        g=self.graph("en");g.add_entity("the second");g.add_entity("the muonic leptons")
        g.add_relation("the second","is","the muonic leptons")
        self.assertEqual("ok", KGExportImport5(g).export_to_file(str(self.root/"en.json"))["status"])
        for attempt in range(2):
            before=self.snapshot()
            self.assertTrue(any(e.get("source")=="the second" and e.get("target")=="the muonic leptons" for e in self.graph("en").relations))
            self.ask("What do you know about time?","en")
            for q in ("What is a second?","What is the second?","What is a second in time?"):
                self.assert_held(self.ask(q,"en"),"muonic leptons")
            self.assertEqual(before,self.snapshot())
            self.app=self.runtime()
        self.assertEqual([],self.calls)
    def test_unknown_origin_synthetic_relations_and_legacy_direct(self):
        cases=[]
        for lang in ("sk","en"):
            g=self.graph(lang)
            for i in range(12):
                subject=("zelvon" if lang=="sk" else "farnex")+chr(97+i)
                poison=f"invalid payload {i}"
                g.add_entity(subject);g.add_entity(poison)
                predicate=("je" if lang=="sk" else "is") if i%2 else "is_a"
                g.add_relation(subject,predicate,poison)
                cases.append((lang,subject,poison))
            self.assertEqual("ok", KGExportImport5(g).export_to_file(str(self.root/(lang+".json")))["status"])
        for restart in range(2):
            before=self.snapshot()
            files=[self.root/"en.json",self.root/"sk.json"]
            hashes=[p.read_bytes() for p in files]
            for lang,subject,poison in cases:
                self.assertTrue(any(e.get("source")==subject and e.get("target")==poison for e in self.graph(lang).relations))
                q=("Čo je " if lang=="sk" else "What is a ")+subject+"?"
                self.assert_held(self.ask(q,lang),poison)
                direct=self.app._process_legacy({"input":q,"language":lang.upper()})
                self.assert_held(direct,poison)
            self.assertEqual(before,self.snapshot())
            self.assertEqual(hashes,[p.read_bytes() for p in files])
            self.app=self.runtime()
        self.assertEqual([],self.calls)
    def test_auditor_independently_refuses_unsourced_forged_claims(self):
        for lang in ("SK","EN"):
            req=Request(lang,"fixture",("what","definition"))
            for sources in ((),(("origin","unknown"),),(("source_url","http://example.invalid"),)):
                e=Evidence("E1",lang,"fixture","relation","is_a","other",sources)
                c=Claim(RELATION,"fixture","is_a","other",("E1",))
                verdict=auditor.inspect(req,(e,),Draft(req,(c,)),frozenset())
                self.assertEqual("rejected",verdict.status)
                self.assertIn("unverified_relation_origin",verdict.reasons)
                valid=replace(e,sources=(("origin","Fixture"),("source_url","https://example.invalid/fact")))
                self.assertEqual("audited",auditor.inspect(req,(valid,),Draft(req,(c,)),frozenset()).status)
    def test_legacy_reconstructs_then_auditor_vetoes(self):
        for lang in ("sk","en"):
            graph=self.graph(lang);entity="testor" if lang=="sk" else "testara"
            graph.add_entity(entity);graph.add_entity("instrument")
            graph.add_relation(entity,"is_a","instrument")
            graph.relations[-1].update(origin="Fixture",source_url="https://example.invalid/fact")
            q=("Čo je " if lang=="sk" else "What is ")+entity+"?"
            raw={"status":"OK","entity":entity,"message":"INVENTED LEGACY STRING"}
            with patch.object(auditor,"inspect",wraps=auditor.inspect) as audit:
                result=read_request(self.app,{"input":q,"language":lang.upper()},raw)
                self.assertEqual("audited",result["audit_trace"]["verdict"],result)
                self.assertTrue(audit.called)
                self.assertNotIn("INVENTED",result["message"])
                trace=result["audit_trace"]
                self.assertTrue(trace["claims"])
                evidence={e["evidence_id"]: e for e in trace["evidence"]}
                for claim in trace["claims"]:
                    self.assertTrue(claim["evidence_ids"])
                    for eid in claim["evidence_ids"]:
                        self.assertEqual("https://example.invalid/fact",evidence[eid]["provenance"]["source_url"])
                self.assertIn("instrument",result["message"])
            with patch.object(auditor,"inspect",return_value=auditor.Verdict("rejected",reasons=("test_veto",))):
                result=read_request(self.app,{"input":q,"language":lang.upper()},raw)
                self.assert_held(result,"invented legacy string")
    def test_regular_language_and_consent_controls(self):
        for lang,qs in (
            ("sk",[("Je oceľ chemický prvok?","contradicted"),("Patria všetky obdĺžniky medzi štvorce?","contradicted"),("Je Slnko hviezda?","supported"),("Je pavúk hmyz?","contradicted")]),
            ("en",[("Is steel a chemical element?","contradicted"),("Are all rectangles squares?","contradicted"),("Is the Sun a star?","supported"),("Are spiders insects?","contradicted")])):
            for q,verdict in qs:
                r=self.ask(q,lang)
                self.assertEqual(verdict,r.get("claim_verdict"),(q,r))
                self.assertEqual("audited",r["audit_trace"]["verdict"])
            self.ask("Čo je neznámystor?" if lang=="sk" else "What is unknownstor?",lang)
            self.ask("Čo je energia?" if lang=="sk" else "What is energy?",lang)
            r=self.ask("ÁNO" if lang=="sk" else "YES",lang)
            self.assertEqual("NO_PENDING_REQUEST",r["inspektor"]["intent"],r)
        self.assertEqual([],self.calls)


    def test_no_unchecked_console_output_and_wrong_subject_or_value(self):
        from contextlib import redirect_stdout
        from io import StringIO
        for lang in ("sk","en"):
            graph=self.graph(lang)
            name="vexal" if lang=="sk" else "banlex"
            poison="LEGACY_UNSUPPORTED_MARKER"
            graph.add_entity(name);graph.add_relation(name,"je" if lang=="sk" else "is",poison)
            q=("Čo je " if lang=="sk" else "What is ")+name+"?"
            rendered=StringIO()
            with redirect_stdout(rendered):
                result=self.app._process_legacy({"input":q,"language":lang.upper()})
            self.assert_held(result,poison)
            self.assertNotIn(poison.casefold(),rendered.getvalue().casefold())
            request=Request(lang.upper(),name,("what","definition"))
            row=Evidence("E1",lang.upper(),name,"relation","is_a","instrument",
                         (("source_url","https://example.invalid/fixture"),))
            for wrong in (Claim(RELATION,"different subject","is_a","instrument",("E1",)),
                          Claim(RELATION,name,"is_a","different target",("E1",))):
                verdict=auditor.inspect(request,(row,),Draft(request,(wrong,)),frozenset())
                self.assertEqual("rejected",verdict.status)

    def test_ambiguous_alias_does_not_use_legacy_first_match(self):
        for lang in ("sk","en"):
            graph=self.graph(lang);term="ambix" if lang=="en" else "zvanor"
            graph.add_entity(term,{"type":"alias"})
            for meaning in (term+" (instrument)",term+" (music)"):
                graph.add_entity(meaning);graph.add_relation(term,"alias",meaning)
                graph.add_entity("fixture class")
                graph.add_relation(meaning,"is_a","fixture class")
                graph.relations[-1].update(origin="Fixture",source_url="https://example.invalid/meaning")
            q=("Čo je " if lang=="sk" else "What is ")+term+"?"
            old={"status":"OK","entity":term,"message":"INVENTED FIRST MATCH"}
            before=self.snapshot()
            self.assert_held(read_request(self.app,{"input":q,"language":lang.upper()},old),"invented first match")
            self.assertEqual(before,self.snapshot())
