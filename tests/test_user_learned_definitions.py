
"""Confirmed local statements, honest provenance, restart and audit boundary."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

import test_envoy_definitions as fixture
from inspektor_general import analyst,auditor
from inspektor_general.explanation_contract import Evidence,Claim,Draft,Request,RELATION
from inspektor_general.user_definition import (
    METHOD,LEGACY,UNVERIFIED,USER_DEFINITION,USER_DESCRIPTION,ORIGINS,record_sources,
)


class UserLearnedDefinitions(TestCase):
    setUp=fixture.EnvoyDefinitions.setUp
    runtime=fixture.EnvoyDefinitions.runtime
    api=fixture.EnvoyDefinitions.api
    ask=fixture.EnvoyDefinitions.ask

    def graph(self,lang):
        return self.app.kg_sk if lang=="sk" else self.app.kg_en

    def file_hash(self,lang):
        p=self.root/(lang+".json")
        return sha256(p.read_bytes()).hexdigest() if p.exists() else None

    def teach(self,lang,source,predicate,value,*,session="teach"):
        sentence=f"{source.capitalize()} {predicate} {value}."
        before=deepcopy((self.graph(lang).entities,self.graph(lang).relations))
        old=self.file_hash(lang)
        other="en" if lang=="sk" else "sk"
        opposite=self.file_hash(other)
        r=self.ask(sentence,lang,session=session)
        self.assertEqual("pending_confirmation",r["status"],r)
        self.assertIn(value,r["message"],r)
        self.assertEqual(before,(self.graph(lang).entities,self.graph(lang).relations))
        self.assertEqual(old,self.file_hash(lang))
        r=self.ask("\u00c1NO" if lang=="sk" else "YES",lang,session=session)
        self.assertEqual("OK",r["status"],r)
        self.assertNotEqual(old,self.file_hash(lang))
        self.assertEqual(opposite,self.file_hash(other))
        row=self.graph(lang).find_relation(source,predicate,value)
        self.assertIsNotNone(row)
        self.assertEqual(ORIGINS[lang.upper()],row["origin"])
        self.assertEqual(METHOD,row["learning_method"])
        self.assertEqual(lang.upper(),row["learned_language"])
        self.assertEqual(UNVERIFIED,row["verification_status"])
        return row

    def verify_definition(self,lang,q,source,predicate,value,method=METHOD,rule=USER_DEFINITION):
        before=(self.file_hash("sk"),self.file_hash("en"))
        r=self.ask(q,lang,session="reader")
        trace=r.get("audit_trace",{})
        self.assertEqual("audited",trace.get("verdict"),(q,r))
        self.assertEqual("OK" if rule==USER_DEFINITION else "PARTIAL",r["status"],r)
        self.assertEqual(source,r["entity"])
        self.assertEqual(lang.upper(),trace["language"])
        self.assertEqual(["what","definition"],trace["aspect"])
        self.assertEqual(1,len(trace["claims"]))
        c=trace["claims"][0]
        self.assertEqual((source,predicate,value,rule),(c["subject"],c["predicate"],c["value"],c["rule_id"]))
        self.assertEqual(1,len(trace["evidence"]))
        e=trace["evidence"][0]
        self.assertEqual(c["evidence_ids"],[e["evidence_id"]])
        self.assertEqual({"source":source,"relation":predicate,"target":value},e["relation"])
        self.assertEqual({"origin":ORIGINS[lang.upper()],"verification_status":UNVERIFIED,
                          "learned_language":lang.upper(),"learning_method":method},e["provenance"])
        self.assertIn("unverified" if lang=="en" else "neoveren",r["message"])
        self.assertNotIn("Envoy",r["message"])
        self.assertEqual(before,(self.file_hash("sk"),self.file_hash("en")))
        return r

    def test_24_new_entities_confirm_restart_query_both_numbers_and_languages(self):
        rows=[]
        for lang in ("sk","en"):
            for i in range(12):
                # Same names in both languages: different values must not bleed across.
                name="tavorn"+chr(97+i)+"lan"
                predicate="je" if lang=="sk" else "is"
                target="druh zariadenia na triedenie s\u00fa\u010diastok" if lang=="sk" else "a type of portable storage container"
                self.teach(lang,name,predicate,target)
                noun_plural=name+("y" if lang=="sk" else "s")
                q=f"\u010co je {name}?" if lang=="sk" else f"What is {name}?"
                plural=f"\u010co s\u00fa {noun_plural}?" if lang=="sk" else f"What are {noun_plural}?"
                for form in (q,plural):
                    with self.subTest(lang=lang,q=form,before_restart=True):
                        self.verify_definition(lang,form,name,predicate,target)
                rows.append((lang,q,plural,name,predicate,target))
            if lang=="sk":
                for i in range(12):
                    self.assertNotIn("tavorn"+chr(97+i)+"lan",self.graph("en").entities)
                self.assertIsNone(self.file_hash("en"))
        before=(self.file_hash("sk"),self.file_hash("en"))
        self.app=self.runtime()
        self.assertEqual(before,(self.file_hash("sk"),self.file_hash("en")))
        for lang,q,plural,name,predicate,target in rows:
            for form in (q,plural):
                with self.subTest(lang=lang,q=form,after_restart=True):
                    self.verify_definition(lang,form,name,predicate,target)
        self.assertEqual([],self.calls)

    def test_saved_legacy_carrot_uses_original_edge_not_professor_cache(self):
        g=self.graph("sk");name="mrkva";value="druh kore\u0148ovej zeleniny pomarancovej farby"
        g.add_relation(name,"je",value)
        g.find_relation(name,"je",value)["origin"]=ORIGINS["SK"]
        g.set_attribute(name,"professor_explanation",{"language":"SK","text":"Wrong cached text","premises":[]})
        for q in ("\u010co je mrkva?","\u010co s\u00fa mrkvy?"):
            r=self.verify_definition("sk",q,name,"je",value,method=LEGACY)
            self.assertNotIn("Wrong cached text",r["message"])
        g.relations.clear()
        r=self.ask("\u010co je mrkva?")
        self.assertFalse(r.get("audit_trace",{}).get("claims"))
        self.assertFalse(r.get("evidence"))
        self.assertEqual([],self.calls)

    def test_complete_realistic_definitions_and_descriptions(self):
        cases=[
            ("sk","mrkva","je","druh kore\u0148ovej zeleniny v pomaran\u010dovej farbe","\u010co s\u00fa mrkvy?",USER_DEFINITION),
            ("en","carrot","is","a root vegetable with an edible thick root","What are carrots?",USER_DEFINITION),
            ("sk","zelen\u00e1 krabica","je","n\u00e1doba na predmety","\u010co s\u00fa zelen\u00e9 krabice?",USER_DESCRIPTION),
            ("sk","lotan","je","modr\u00fd","\u010co je lotan?",USER_DESCRIPTION),
            ("en","zorbax","is","a bit tired","What is zorbax?",USER_DESCRIPTION),
            ("en","thorvel","is","a type of portable measuring instrument used by field researchers during the winter season","What is thorvel?",USER_DEFINITION),
        ]
        for lang,s,p,v,q,rule in cases:
            with self.subTest(q=q):
                self.teach(lang,s,p,v)
                r=self.verify_definition(lang,q,s,p,v,rule=rule)
                self.assertEqual(rule==USER_DESCRIPTION,r["knowledge_gap"])
        self.app=self.runtime()
        for lang,s,p,v,q,rule in cases:
            self.verify_definition(lang,q,s,p,v,rule=rule)
        self.assertEqual([],self.calls)

    def test_existing_sourced_definitions_have_priority_even_after_restart(self):
        for lang,name,pred,note,question in [
            ("sk","strojol","je","druh ryby","\u010co je strojol?"),
            ("en","machineol","is","a type of fish","What is machineol?")]:
            g=self.graph(lang)
            record={"text":"Reviewed fixture definition; not a fish.","origin":"fixture reviewed",
                    "source_url":"https://example.test/definition"}
            g.set_attribute(name,"definition",deepcopy(record))
            self.teach(lang,name,pred,note)
            self.assertEqual(record,g.entities[name]["attributes"]["definition"])
            for restarted in (False,True):
                if restarted:self.app=self.runtime();g=self.graph(lang)
                r=self.ask(question,lang)
                self.assertEqual("audited",r["audit_trace"]["verdict"],r)
                self.assertEqual(record["text"],r["audit_trace"]["claims"][0]["value"])
                self.assertEqual(record["source_url"],r["audit_trace"]["evidence"][0]["provenance"]["source_url"])
                self.assertNotIn(note,r["message"])
                self.assertEqual(record,g.entities[name]["attributes"]["definition"])
        reference=self.ask("\u010co je kocka?")
        original=self.ask("Kocka je druh kruhu.")
        if original["status"]=="pending_confirmation":
            self.assertEqual("OK",self.ask("\u00c1NO")["status"])
        else:
            # Refusal to write a reference-only/ambiguous name is protective.
            self.assertEqual("NEEDS_CLARIFICATION",original["status"],original)
        r=self.ask("\u010co je kocka?")
        self.assertEqual(reference["audit_trace"]["claims"],r["audit_trace"]["claims"])
        self.assertEqual("audited",r["audit_trace"]["verdict"],r)
        self.assertIn("openstax.org",r["source_details"])
        self.assertNotIn("druh kruhu",r["message"])
        self.assertEqual([],self.calls)

    def test_wrong_language_confirmation_and_decline_leave_graphs_untouched(self):
        before=(self.file_hash("sk"),self.file_hash("en"))
        for lang,text in (("en","Novolan je druh stola."),("sk","Novolan is a type of table.")):
            r=self.ask(text,lang,session="mismatch")
            self.assertEqual("NEEDS_CLARIFICATION",r["status"],r)
            self.assertEqual("wrong_learning_language",r["resolution_reason"])
            self.ask("YES" if lang=="en" else "\u00c1NO",lang,session="mismatch")
            self.assertEqual(before,(self.file_hash("sk"),self.file_hash("en")))
            self.assertFalse(self.graph(lang).relations)
        for lang,decl in (("sk","Novolan je druh stola."),("en","Novolan is a type of table.")):
            self.assertEqual("pending_confirmation",self.ask(decl,lang,session="deny")["status"])
            self.ask("NIE" if lang=="sk" else "NO",lang,session="deny")
            self.assertEqual(before,(self.file_hash("sk"),self.file_hash("en")))
        self.assertEqual([],self.calls)

    def test_conflicting_user_definitions_never_choose_one(self):
        for lang,pred,v1,v2,q in (
           ("sk","je","druh stola","druh rastliny","\u010co je tavorn?"),
           ("en","is","a type of table","a type of plant","What is tavorn?")):
            self.teach(lang,"tavorn",pred,v1)
            self.teach(lang,"tavorn",pred,v2)
            result=self.ask(q,lang)
            audit=result["audit_trace"]
            self.assertEqual("rejected",audit["verdict"],result)
            self.assertIn("ambiguous_user_definition",audit["gaps"])
            self.assertFalse(audit["claims"])
            self.assertNotIn("Envoy",result["message"])
        self.assertEqual([],self.calls)

    def test_duplicate_is_idempotent_and_denial_blocks_user_statement(self):
        value="druh pristroja"
        self.teach("sk","novolan","je",value)
        before=self.file_hash("sk")
        r=self.ask("Novolan je druh pristroja.")
        self.assertEqual("OK",r["status"],r)
        self.assertEqual(before,self.file_hash("sk"))
        (self.root/"anti_graph.json").write_text(json.dumps({"schema":"sirius.answer-denials.v1",
            "denied":[{"language":"SK","subject":"novolan","predicate":"je","value":value}]}),encoding="utf-8")
        r=self.ask("\u010co je novolan?")
        self.assertEqual("rejected",r["audit_trace"]["verdict"],r)
        self.assertIn("denied_by_anti_graph",r["audit_trace"]["gaps"])
        self.assertFalse(r["audit_trace"]["claims"])
        self.assertEqual(before,self.file_hash("sk"))
        self.assertEqual([],self.calls)

    def test_unverified_legacy_and_conflicting_metadata_not_released(self):
        for i,metadata in enumerate((
            {"origin":"nezn\u00e1my"},
            {"origin":"user"},
            {"origin":ORIGINS["SK"],"learned_language":"EN","learning_method":METHOD,"verification_status":UNVERIFIED},
            {"origin":ORIGINS["SK"],"source_url":"https://example.test/pretend"},
            {"origin":ORIGINS["SK"],"status":"pending"},
            {"origin":ORIGINS["SK"],"condition":"only yesterday"},
            {"origin":ORIGINS["SK"],"learning_method":METHOD},
        )):
            name="testolan"+chr(97+i)
            g=self.graph("sk");g.add_relation(name,"je","druh n\u00e1doby")
            g.find_relation(name,"je","druh n\u00e1doby").update(metadata)
            r=self.ask(f"\u010co je {name}?")
            self.assertFalse(r.get("audit_trace",{}).get("claims"),(metadata,r))
        self.assertEqual([],self.calls)

    def test_anticopula_metadata_cannot_forge_claim_or_taxonomy(self):
        sources=record_sources({"source":"novolan","relation":"je","target":"druh pristroja","origin":ORIGINS["SK"]},"SK")
        ev=Evidence("E1","SK","novolan","relation","je","druh pristroja",tuple(sources.items()))
        req=Request("SK","novolan",("what","definition"))
        good=Claim(USER_DEFINITION,"novolan","je","druh pristroja",("E1",))
        self.assertEqual("audited",auditor.inspect(req,(ev,),Draft(req,(good,)),frozenset()).status)
        for forged in (replace(good,value="druh ryby"),replace(good,rule=RELATION),
                       replace(good,rule=USER_DESCRIPTION),replace(good,predicate="is_a"),
                       replace(good,subject="other")):
            self.assertEqual("rejected",auditor.inspect(req,(ev,),Draft(req,(forged,)),frozenset()).status)
        for bad in (replace(ev,language="EN"),replace(ev,negative=True),
                    replace(ev,sources=(("origin","no source"),)),replace(ev,sources=tuple({**sources,"source_url":"https://example.test/false"}.items()))):
            self.assertNotEqual("audited",auditor.inspect(req,(bad,),Draft(req,(good,)),frozenset()).status)
        # A supplied user note is not a new taxonomic edge or external citation.
        self.teach("sk","novolan","je","druh pristroja")
        result=self.ask("Patr\u00ed novolan medzi zariadenia?")
        self.assertNotEqual("supported",result.get("claim_verdict"),result)
        self.assertFalse(self.calls)

    def test_failed_export_no_definition_or_metadata_survives(self):
        before=deepcopy((self.graph("sk").entities,self.graph("sk").relations))
        r=self.ask("Novolan je druh pristroja.")
        self.assertEqual("pending_confirmation",r["status"])
        with patch("runtime5.kg_export_import_5.KGExportImport5.export_to_file",return_value={"status":"error","error":"test"}):
            r=self.ask("\u00c1NO")
        self.assertEqual("ERROR",r["status"],r)
        self.assertEqual(before,(self.graph("sk").entities,self.graph("sk").relations))
        self.assertIsNone(self.file_hash("sk"))
        self.assertFalse(self.calls)
