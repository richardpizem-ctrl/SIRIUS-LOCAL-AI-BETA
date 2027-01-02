from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from copy import deepcopy
from dataclasses import replace
from inspektor_general import InspectorGeneral, auditor
from inspektor_general.explanation_contract import Request, Evidence, Claim, Draft, ATTRIBUTE, assertion
from inspektor_general.definition_context import SUMMARY_DEFINITION,PARTIAL_CONTEXT,LEGACY_CONTEXT,classify
from inspektor_general import question_answering as qa

SRC={"origin":"Reviewed fixture","title":"Fixture only","source_url":"https://example.invalid/reference"}

class SharedDefinitionContextTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        p=patch("sirius_paths.DATA_ROOT",Path(temp.name));p.start();self.addCleanup(p.stop)
        net=patch("socket.socket.connect",side_effect=AssertionError("network forbidden"));net.start();self.addCleanup(net.stop)
        self.g={l:SimpleNamespace(entities={},relations=[],write_lock=RLock()) for l in ("SK","EN")}
        self.legacy=[]
        self.app=InspectorGeneral(SimpleNamespace(kg_sk=self.g["SK"],kg_en=self.g["EN"],_process_legacy=lambda p:self.legacy.append(p) or {"status":"NOT_FOUND","message":"legacy"}))
    def ask(self,l,q):return self.app.process({"input":q,"language":l,"session_id":"shared-def"})
    def trace(self,result,rule,partial=False):
        self.assertEqual("PARTIAL" if partial else "OK",result["status"],result)
        self.assertEqual(partial,result["knowledge_gap"],result)
        t=result["audit_trace"];self.assertEqual("audited",t["verdict"],result)
        self.assertIn(rule,t["rules_applied"],result)
        self.assertEqual({e["evidence_id"] for e in t["evidence"]},{i for c in t["claims"] for i in c["evidence_ids"]})
        return t
    def test_reference_only_definitions_use_typed_classification(self):
        for l,queries in (
            ("SK",(("\u010co je pav\u00fak?","pav\u00faky","pav\u00fakovce"),
                   ("\u010co s\u00fa pav\u00faky?","pav\u00faky","pav\u00fakovce"),
                   ("\u010co je pav\u00faka?","pav\u00faky","pav\u00fakovce"),
                   ("\u010co vie\u0161 o pav\u00fakoch?","pav\u00faky","pav\u00fakovce"),
                   ("\u010co vie\u0161 o pav\u00fakovi?","pav\u00faky","pav\u00fakovce"),
                   ("\u010co je mravec?","mravce","hmyz"),
                   ("\u010co je \u017eelezo?","\u017eelezo","chemick\u00fd prvok"))),
            ("EN",(("What is iron?","iron","chemical element"),
                   ("What is oxygen?","oxygen","chemical element"),
                   ("What is a spider?","spiders","arachnids"),
                   ("What are spiders?","spiders","arachnids"),
                   ("What do you know about spiders?","spiders","arachnids"),
                   ("What is an ant?","ants","insects"))),
        ):
            before=deepcopy((self.g[l].entities,self.g[l].relations))
            for q,name,target in queries:
                with self.subTest(l=l,q=q):
                    result=self.ask(l,q)
                    t=self.trace(result,"stored_relation")
                    self.assertEqual(name,result["entity"],result)
                    self.assertIn(target,{c["value"] for c in t["claims"]},result)
                    self.assertTrue(any("source_url" in e["provenance"] for e in t["evidence"]),result)
                    self.assertFalse(any(c["predicate"] in {"leg_count","documented_atom_counts"} for c in t["claims"]))
            self.assertEqual(before,(self.g[l].entities,self.g[l].relations))
        self.assertFalse(self.legacy)

    def test_all_reference_element_names_and_homonym_guard(self):
        from runtime5.chemistry_reference import _elements
        for l in ("SK","EN"):
            before=deepcopy((self.g[l].entities,self.g[l].relations))
            names=[row["nazov" if l=="SK" else "name_en"] for row in _elements().values()]
            self.assertEqual(len(names),118)
            for name in names:
                if l=="EN" and name.casefold()=="mercury":continue
                q=("\u010co je " if l=="SK" else "What is ")+name+"?"
                with self.subTest(l=l,name=name):
                    r=self.ask(l,q); rule="stored_attribute" if (r.get("audit_trace") or {}).get("rules_applied")==["stored_attribute"] else "stored_relation"; t=self.trace(r,rule)
                    self.assertEqual(name.lower(),t["claims"][0]["subject"],r)
                    self.assertIn("iupac.org",r["source_details"])
            self.assertEqual(before,(self.g[l].entities,self.g[l].relations))
        for q in ("What is Mercury?","What is a cat?","What is a spidery?"):
            r=self.ask("EN",q);self.assertFalse((r.get("audit_trace") or {}).get("claims"),r)

    def test_classification_only_synthetic_forms_and_ablation(self):
        for l in ("SK","EN"):
            g=self.g[l]
            for i in range(12):
                n=("zvtest" if l=="SK" else "entopic")+chr(97+i)+"r"
                target=("zvtrieda" if l=="SK" else "enclass")+chr(97+i)
                g.entities[n]={"attributes":{}};g.entities[target]={}
                edge={"source":n,"relation":"is_a","target":target,**SRC}
                g.relations.append(edge)
                definition=("\u010co je " if l=="SK" else "What is ")+n+"?"
                plural=("\u010co s\u00fa "+n+"y?" if l=="SK" else "What are "+n+"s?")
                loc=("\u010co vie\u0161 o "+n+"och?" if l=="SK" else "What do you know about "+n+"s?")
                before=deepcopy((g.entities,g.relations))
                for q in (definition,plural,loc):
                    with self.subTest(l=l,q=q):
                        r=self.ask(l,q);t=self.trace(r,"stored_relation");self.assertEqual(n,r["entity"],r)
                        self.assertEqual(target,t["claims"][0]["value"],r)
                self.assertEqual(before,(g.entities,g.relations))
                g.relations.remove(edge)
                r=self.ask(l,definition);self.assertFalse((r.get("audit_trace") or {}).get("claims"),r)
                g.relations.append({"source":n,"relation":"is_a","target":target})
                r=self.ask(l,definition);self.assertFalse((r.get("audit_trace") or {}).get("claims"),r)
                g.relations.pop()
                g.relations.append(edge)
                wrong=("What is " if l=="SK" else "\u010co je ")+n+"?"
                r=self.ask("EN" if l=="SK" else "SK",wrong)
                self.assertFalse((r.get("audit_trace") or {}).get("claims"),r)

    def test_reference_alias_conflict_and_context_reaudit(self):
        from inspektor_general.topic_resolution import build_resolution,check_topic
        # A reviewed number form is not an alias to a different taxonomic class.
        for l,phrase,entity,other in (("SK","pav\u00fak","pav\u00faky","pav\u00fakovce"),
                                      ("EN","spider","spiders","arachnids")):
            q=("\u010co je " if l=="SK" else "What is ")+phrase+"?"
            r=self.ask(l,q);self.assertEqual(entity,r["entity"],r)
            mode="reference_classification_definition"
            forged=Request(l,other,("what","definition"),build_resolution(phrase,other,l,route=mode))
            self.assertEqual("alias_topic_mismatch",check_topic(forged))
            good=Request(l,entity,("what","definition"),build_resolution(phrase,entity,l,route=mode))
            self.assertIsNone(check_topic(good))
            g=self.g[l]
            g.entities[phrase]={"attributes":{}}
            r=self.ask(l,q);self.assertFalse((r.get("audit_trace") or {}).get("claims"),r)
            g.entities.pop(phrase)
            # Explicit conflicting local alias must not be hidden.
            g.entities[phrase]={"attributes":{"type":"alias"}}
            g.entities[other]={}
            g.relations.append({"source":phrase,"relation":"alias","target":other})
            r=self.ask(l,q);self.assertFalse((r.get("audit_trace") or {}).get("claims"),r)
            g.relations.pop();g.entities.pop(phrase);g.entities.pop(other)
        self.ask("EN","What is iron?");self.ask("EN","What is oxygen?")
        r=self.ask("EN","Compare them.")
        self.assertEqual("OK",r["status"],r)
        self.assertEqual(["iron","oxygen"],r["comparison_terms"],r)
        self.assertFalse(r["knowledge_gap"])

    def test_existing_time_energy_and_laws_both_languages(self):
        cases=[
            ("SK","Čo je čas?","Čo vieš o čase?",PARTIAL_CONTEXT,True),
            ("EN","What is time?","What do you know about time?",PARTIAL_CONTEXT,True),
            ("SK","Čo je energia?","Čo vieš o energii?",SUMMARY_DEFINITION,False),
            ("EN","What is energy?","What do you know about energy?",SUMMARY_DEFINITION,False),
            ("SK","Čo sú fyzikálne zákony?","Čo vieš o fyzikálnych zákonoch?",PARTIAL_CONTEXT,True),
            ("SK","Čo je fyzikálny zákon?","Čo vieš o fyzikálnych zákonoch?",PARTIAL_CONTEXT,True),
            ("EN","What are physical laws?","What do you know about physical laws?",PARTIAL_CONTEXT,True),
            ("EN","What is a physical law?","What do you know about physical laws?",PARTIAL_CONTEXT,True)]
        for l,q,overview,rule,partial in cases:
            with self.subTest(l=l,q=q):
                t=self.trace(self.ask(l,q),rule,partial)
                other=self.ask(l,overview)["audit_trace"]
                self.assertEqual("audited",other["verdict"])
                original=t["evidence"][0];matches=[e for e in other["evidence"] if e["text"]==original["text"] and e["provenance"]==original["provenance"]]
                self.assertTrue(matches,(t,other))
                self.assertTrue(t["claims"][0]["value"] in original["text"])
        self.assertFalse(self.legacy)
    def test_24_new_topics_with_sourced_shared_text(self):
        for l in ("SK","EN"):
            g=self.g[l]
            for i in range(12):
                n=("pojem "+chr(97+i)*4 if l=="SK" else "concept "+chr(97+i)*4)
                sentence=(f"{n.capitalize()} je druh zariadenia na meranie svetla." if l=="SK" else f"{n.capitalize()} is a kind of instrument for measuring light.")
                extra=(" Druhá veta je iba doplnková." if l=="SK" else " The second sentence is only a detail.")
                field=("zhrnutie","overview_intro","overview","summary")[i%4]
                g.entities[n]={"attributes":{field:{"text":sentence+extra,**SRC}}}
                q=("Čo je " if l=="SK" else "What is ")+n+"?"
                overview=("Čo vieš o " if l=="SK" else "What do you know about ")+n+"?"
                before=deepcopy((g.entities,g.relations))
                t=self.trace(self.ask(l,q),SUMMARY_DEFINITION)
                self.assertEqual(sentence,t["claims"][0]["value"])
                self.assertEqual(sentence+extra,t["evidence"][0]["text"])
                self.assertEqual("audited",self.ask(l,overview)["audit_trace"]["verdict"])
                self.assertEqual((g.entities,g.relations),before)
                g.entities[n]["attributes"].pop(field)
                missing=self.ask(l,q);self.assertEqual("gap",missing["audit_trace"]["verdict"]);self.assertFalse(missing["evidence"])
        self.assertFalse(self.legacy)
    def test_irrelevant_fragment_missing_or_mismatched_origin(self):
        for l in ("SK","EN"):
            g=self.g[l];n="kontrolny pojem" if l=="SK" else "control topic"
            q=("Čo je " if l=="SK" else "What is ")+n+"?"
            valid=(f"{n.capitalize()} je druh zariadenia." if l=="SK" else f"{n.capitalize()} is a kind of instrument.")
            bad=["Nesúvisiaci text patrí do kapitoly 3." if l=="SK" else "An unrelated note is in chapter 3.",
                 f"{n.capitalize()} sa meria v sekundách." if l=="SK" else f"{n.capitalize()} is measured in seconds.",
                 f"{n.capitalize()} je kapitola." if l=="SK" else f"{n.capitalize()} is a chapter.",
                 f"Iný pojem je druh zariadenia." if l=="SK" else "Another topic is a kind of instrument.",
                 valid[:-1],valid[:-1]+" resp." if l=="SK" else valid[:-1]+" etc."]
            for field,value in [(f,x) for f in ("zhrnutie","overview_intro","summary") for x in bad]:
                g.entities[n]={"attributes":{field:{"text":value,**SRC}}}
                result=self.ask(l,q)
                self.assertTrue(result["knowledge_gap"],result)
                self.assertFalse(result["evidence"],result)
            for meta in [{},{"origin":"user"},{"origin":"fixture","source_url":"http://example.invalid/f"},
                         {**SRC,"verification_status":"user_asserted"},{**SRC,"status":"quarantined"},
                         {"origin":"Wikipedia","source_url":f"https://{l.lower()}.wikipedia.org/wiki/Other","article_title":n}]:
                g.entities[n]={"attributes":{"zhrnutie":{"text":valid,**meta}}}
                result=self.ask(l,q);self.assertTrue(result["knowledge_gap"],result);self.assertFalse(result["evidence"],result)
    def test_typed_source_priority_and_user_definition(self):
        for l in ("SK","EN"):
            g=self.g[l];n="fixture nova" if l=="SK" else "new fixture";target="trieda testov" if l=="SK" else "fixture class"
            q=("Čo je " if l=="SK" else "What is ")+n+"?"
            summary=f"{n.capitalize()} je druh zariadenia." if l=="SK" else f"{n.capitalize()} is a kind of instrument."
            g.entities={n:{"attributes":{"zhrnutie":{"text":summary,**SRC}}},target:{}}
            g.relations=[{"source":n,"relation":"is_a","target":target,**SRC}]
            r=self.ask(l,q)
            self.assertIn("stored_relation",r["audit_trace"]["rules_applied"],r)
            self.assertNotIn(SUMMARY_DEFINITION,r["audit_trace"]["rules_applied"])
            g.entities[n]={"attributes":{"definition_brief":{"text":"Explicit stored definition.",**SRC},"zhrnutie":{"text":summary,**SRC}}}
            self.assertEqual("Explicit stored definition.",self.ask(l,q)["audit_trace"]["claims"][0]["value"])
            g.entities[n]={"attributes":{}}
            g.relations=[{"source":n,"relation":"je" if l=="SK" else "is","target":"druh zariadenia" if l=="SK" else "a kind of instrument","origin":"používateľ" if l=="SK" else "user"}]
            for query in (q,("Čo vieš o " if l=="SK" else "What do you know about ")+n+"?"):
                r=self.ask(l,query)
                self.assertIn("user_asserted",{e["provenance"].get("verification_status") for e in r["evidence"]},r)
    def test_cross_language_isolation_and_conflicts(self):
        n="bilingual fixture";sentence="Bilingual fixture is a kind of tool."
        self.g["EN"].entities[n]={"attributes":{"zhrnutie":{"text":sentence,**SRC}}}
        self.g["SK"].entities[n]={"attributes":{}}
        en=self.trace(self.ask("EN","What is bilingual fixture?"),SUMMARY_DEFINITION)
        sk=self.ask("SK","Čo je bilingual fixture?")
        self.assertTrue(sk["knowledge_gap"],sk)
        self.assertNotIn(sentence,sk["message"])
        self.g["EN"].entities[n]["attributes"]["zhrnutie"]=[{"text":sentence,**SRC},{"text":sentence,"negated":True,**SRC}]
        r=self.ask("EN","What is bilingual fixture?")
        self.assertEqual("rejected",r["audit_trace"]["verdict"],r)
    def test_independent_audit_rechecks_exact_sentence_source_and_rule(self):
        for l,subject,sentence in [("SK","nový pojem","Nový pojem je druh nástroja."),("EN","new concept","New concept is a kind of tool.")]:
            e=Evidence("E1",l,subject,"attribute","overview_intro",sentence,tuple(SRC.items()))
            request=Request(l,subject,("what","definition"))
            c=Claim(SUMMARY_DEFINITION,subject,"overview_intro",sentence,("E1",))
            draft=Draft(request,(c,))
            keys=qa.ATTRIBUTES[request.aspect]
            self.assertEqual("audited",auditor.inspect(request,(e,),draft,frozenset(),attribute_keys=keys).status)
            for wrong in [replace(e,language="EN" if l=="SK" else "SK"),replace(e,subject="other"),replace(e,value="Different topic is a kind of tool."),replace(e,sources=()),replace(e,negative=True)]:
                self.assertNotEqual("audited",auditor.inspect(request,(wrong,),draft,frozenset(),attribute_keys=keys).status)
            self.assertNotEqual("audited",auditor.inspect(request,(),draft,frozenset(),attribute_keys=keys).status)
            self.assertNotEqual("audited",auditor.inspect(request,(e,),draft,{assertion(l,subject,"overview_intro",sentence)},attribute_keys=keys).status)
            forged=Draft(request,(replace(c,rule=ATTRIBUTE),))
            self.assertNotEqual("audited",auditor.inspect(request,(e,),forged,frozenset(),attribute_keys=keys).status)
            forged=Draft(request,(replace(c,value="Unrelated assertion."),))
            self.assertNotEqual("audited",auditor.inspect(request,(e,),forged,frozenset(),attribute_keys=keys).status)
    def test_sourced_summary_beats_unverified_type_and_shallow_notes(self):
        for l in ("SK","EN"):
            g=self.g[l];n="novy pojem" if l=="SK" else "new concept"
            q=("Čo je " if l=="SK" else "What is ")+n+"?"
            sentence=(f"{n.capitalize()} je druh nástroja." if l=="SK" else f"{n.capitalize()} is a kind of tool.")
            g.entities={n:{"attributes":{"zhrnutie":{"text":sentence,**SRC}}},"other":{}}
            g.relations=[{"source":n,"relation":"is_a","target":"other","origin":"user"}]
            self.trace(self.ask(l,q),SUMMARY_DEFINITION)
            g.relations=[]
            g.entities[n]={"attributes":{"zhrnutie":{"text":"Chapter 3. Other data." if l=="EN" else "Kapitola 3. Iné údaje.","origin":"external_knowledge_base"}}}
            self.assertFalse(self.ask(l,q)["evidence"])
    def test_overview_keeps_sourced_definition_even_with_older_summary(self):
        for l in ("SK","EN"):
            g=self.g[l];n="novy pojem" if l=="SK" else "new concept"
            definition=f"{n.capitalize()} je druh zariadenia." if l=="SK" else f"{n.capitalize()} is a kind of instrument."
            g.entities[n]={"attributes":{"zhrnutie":"Older local note.","zdroj":"local legacy",
                                         "overview_intro":{"text":definition,**SRC}}}
            direct=self.ask(l,("Čo je " if l=="SK" else "What is ")+n+"?")
            over=self.ask(l,("Čo vieš o " if l=="SK" else "What do you know about ")+n+"?")
            t=self.trace(direct,SUMMARY_DEFINITION)
            self.assertEqual("audited",over["audit_trace"]["verdict"])
            self.assertIn(definition,over["message"])
            self.assertTrue(any(e["text"]==t["evidence"][0]["text"] and
                                e["provenance"]==t["evidence"][0]["provenance"]
                                for e in over["audit_trace"]["evidence"]),over)

    def test_reference_fallback_respects_qualified_ambiguity(self):
        g=self.g["EN"]
        g.entities={"sun (newspaper)":{"attributes":{"definition":"A newspaper."}},
                    "sun (star)":{"attributes":{"definition":"A star."}}}
        before=deepcopy((g.entities,g.relations))
        result=self.ask("EN","What is Sun?")
        self.assertEqual("AMBIGUOUS",result["status"],result)
        self.assertEqual(["sun (newspaper)","sun (star)"],result["candidates"])
        self.assertEqual((g.entities,g.relations),before)
        self.assertFalse(self.legacy)

    def test_reference_only_identity_and_empty_reviewed_alias(self):
        for l,q,subject,expected in (("SK","Čo je Slnko?","slnko","hviezda"),
                                     ("EN","What is the Sun?","sun","star")):
            g=self.g[l]
            before=deepcopy((g.entities,g.relations))
            answer=self.ask(l,q)
            t=self.trace(answer,"stored_relation")
            self.assertEqual(subject,t["entity"])
            self.assertTrue(any(c["value"]==expected for c in t["claims"]),t)
            self.assertEqual((g.entities,g.relations),before)
        sk=self.g["SK"]
        sk.entities={"fyzikálny zákon":{},"ohmov zákon":{}}
        sk.relations=[{"source":"ohmov zákon","relation":"je","target":"fyzikálny zákon"}]
        before=deepcopy((sk.entities,sk.relations))
        t=self.trace(self.ask("SK","Čo je fyzikálny zákon?"),PARTIAL_CONTEXT,True)
        self.assertEqual("fyzikálne zákony",t["entity"])
        self.assertEqual((sk.entities,sk.relations),before)
        self.assertFalse(self.legacy)
    def test_legacy_provenance_never_promoted_to_full_definition(self):
        g=self.g["SK"];n="stary zaznam"
        g.entities[n]={"attributes":{"stav":"obohatené_cez_envoy","zhrnutie":"Starý záznam je druh prístroja."}}
        r=self.ask("SK","Čo je stary zaznam?")
        t=self.trace(r,LEGACY_CONTEXT,True)
        self.assertIn("Uložené cez Envoy",r["source_details"])
        self.assertNotIn("https://",r["source_details"])
        self.assertEqual("Starý záznam je druh prístroja.",t["claims"][0]["value"])

    def test_a09_legacy_overview_is_context_not_supported_fact(self):
        for lang in ("SK","EN"):
            g=self.g[lang]
            for i in range(12):
                n=("pojem " if lang=="SK" else "concept ")+chr(97+i)*5
                sentence=f"{n.capitalize()} je druh zariadenia." if lang=="SK" else f"{n.capitalize()} is a kind of instrument."
                question=("Čo vieš o " if lang=="SK" else "What do you know about ")+n+"?"
                field=("zhrnutie","summary","text")[i%3]
                # An imported historical record, not a new asserted relation.
                attrs={field:{"text":sentence,"origin":"External knowledge base"}}
                g.entities[n]={"attributes":attrs}
                before=deepcopy((g.entities,g.relations))
                result=self.ask(lang,question)
                t=self.trace(result,LEGACY_CONTEXT,True)
                self.assertEqual("partial",result["answer_state"])
                self.assertEqual(sentence,t["claims"][0]["value"])
                self.assertIn("zdroj nie je úplne doložený" if lang=="SK" else "source not fully documented",result["message"])
                self.assertIn("starší uložený opis" if lang=="SK" else "legacy stored description",result["source_details"])
                self.assertNotIn("https://",result["source_details"])
                self.assertEqual(before,(g.entities,g.relations))
                source=self.ask(lang,"Odkiaľ to máš?" if lang=="SK" else "Where did you get that?")
                self.assertEqual(result["source_details"],source["source_details"])
                # Same stored text becomes normally usable only with the
                # fixture's real source record, never because of the name.
                attrs[field].update(SRC)
                documented=self.ask(lang,question)
                self.assertEqual("supported",documented["answer_state"],documented)
                self.assertEqual("stored_attribute",documented["audit_trace"]["claims"][0]["rule_id"])
                self.assertIn(SRC["source_url"],documented["source_details"])
                attrs[field].pop("source_url")
                self.trace(self.ask(lang,question),LEGACY_CONTEXT,True)
                attrs[field].pop("origin");attrs[field].pop("title")
                missing=self.ask(lang,question)
                self.assertTrue(missing["knowledge_gap"],missing)
                self.assertNotEqual("supported",missing["answer_state"],missing)
                self.assertFalse(missing.get("evidence"),missing)
        self.assertFalse(self.legacy)

    def test_a09_legacy_overview_forged_rule_and_related_description(self):
        for lang in ("SK","EN"):
            subject="novy pojem" if lang=="SK" else "new concept"
            parent="nadradeny pojem" if lang=="SK" else "parent concept"
            sentence=f"{subject.capitalize()} je druh zariadenia." if lang=="SK" else f"{subject.capitalize()} is a kind of instrument."
            req=Request(lang,subject,("what","overview"))
            ev=Evidence("E1",lang,subject,"attribute","zhrnutie",sentence,(("origin","External knowledge base"),))
            generic=Claim(ATTRIBUTE,subject,"zhrnutie",sentence,("E1",))
            legacy=replace(generic,rule=LEGACY_CONTEXT)
            opts={"attribute_keys":("zhrnutie",)}
            self.assertNotEqual("audited",auditor.inspect(req,(ev,),Draft(req,(generic,)),set(),**opts).status)
            self.assertEqual("audited",auditor.inspect(req,(ev,),Draft(req,(legacy,)),set(),**opts).status)
            self.assertNotEqual("audited",auditor.inspect(req,(ev,),Draft(req,(legacy,)),{assertion(lang,subject,"zhrnutie",sentence)},**opts).status)
            self.assertNotEqual("audited",auditor.inspect(req,(replace(ev,sources=()),),Draft(req,(legacy,)),set(),**opts).status)
            self.assertNotEqual("audited",auditor.inspect(req,(replace(ev,language="EN" if lang=="SK" else "SK"),),Draft(req,(legacy,)),set(),**opts).status)
            g=self.g[lang];g.entities={subject:{"attributes":{"zhrnutie":{"text":sentence,"origin":"External knowledge base"}}},parent:{"attributes":{}}}
            g.relations=[{"source":subject,"relation":"is_a","target":parent,**SRC}]
            answer=self.ask(lang,("Čo vieš o " if lang=="SK" else "What do you know about ")+subject+"?")
            self.assertEqual("partial",answer["answer_state"],answer)
            self.assertIn("stored_relation",answer["audit_trace"]["rules_applied"])
            self.assertIn(LEGACY_CONTEXT,answer["audit_trace"]["rules_applied"])
            # A sourced classification of a child does not make the child's
            # unsourced description reliable in its parent's overview.
            answer=self.ask(lang,("Čo vieš o " if lang=="SK" else "What do you know about ")+parent+"?")
            self.assertEqual("audited",answer["audit_trace"]["verdict"],answer)
            self.assertNotIn(sentence,answer["message"])
            self.assertNotIn("related_topic_description",answer["audit_trace"]["rules_applied"])
        self.assertFalse(self.legacy)
