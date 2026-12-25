"""Independent deterministic fixtures for new Professor links and review."""
from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import quote
import json

from inspektor_general.auditor import audit_professor_relationship
from professor.technic_explanation import (
    formation_proposal, relationship_batch, relationship_proposals, relationship_queue_summary,
)
from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_export_import_5 import KGExportImport5
from runtime5.kg_quality_review import digest
import test_envoy_definitions as fixture


def document(subject, text, lang):
    return {"nazov":subject, "stav":"obohatené_cez_envoy", "zhrnutie":text,
            "zhrnutie_provenance":{"origin":"Wikipedia", "article_title":subject,
                "source_url":f"https://{lang.lower()}.wikipedia.org/wiki/{quote(subject.replace(' ','_'))}"}}


class ProfessorRelationshipTests(TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch("sirius_paths.DATA_ROOT",self.root))
        stack.enter_context(patch("socket.socket.connect",side_effect=AssertionError("network forbidden")))
        stack.enter_context(redirect_stdout(StringIO()))
        self.owner=SimpleNamespace()
        self.anti=self.root/"anti_graph.json"

    def make(self, subject, target, verb, lang, *, target_known=True):
        kg=KnowledgeGraph()
        kg.add_entity(subject,document(subject,f"{subject.capitalize()} {verb} {target}.",lang))
        if target_known:
            kg.add_entity(target)
        proposals=relationship_proposals(subject,kg.get_attributes(subject),lang)
        self.assertEqual(len(proposals),1,proposals)
        return kg,proposals[0]

    def audit(self, graph, lang, proposal):
        return audit_professor_relationship(graph,lang,proposal,anti_graph_path=self.anti)

    def test_explicit_taxonomy_and_purpose_cannot_use_plain_copula_or_input_relation(self):
        fx=fixture.EnvoyDefinitions();fx.setUp()
        self.addCleanup(fx.doCleanups)
        for lang,s,t,u,copula,input_rel,purpose_rel,kind_q,purpose_q in (
            ("sk","model alfa","typ beta","činnosť gama","je","používa","používa sa na",
             "Je model alfa druh typ beta?","Slúži model alfa na činnosť gama?"),
            ("en","fixture alpha","group beta","process gamma","is","uses","used for",
             "Is fixture alpha a type of group beta?","Is fixture alpha used for process gamma?"),
        ):
            g=fx.app.kg_sk if lang=="sk" else fx.app.kg_en
            for name in (s,t,u):g.add_entity(name)
            def edge(ref,target):
                g.add_relation(s,ref,target,silent=True)
                g.find_relation(s,ref,target).update(origin="fixture",source_url="https://example.invalid/fixture")
            edge(copula,t);edge(input_rel,u)
            for q in (kind_q,purpose_q):
                r=fx.ask(q,lang);self.assertEqual("unknown",r.get("claim_verdict"),r)
            edge("is_a",t);edge(purpose_rel,u)
            for q in (kind_q,purpose_q):
                r=fx.ask(q,lang);self.assertEqual("supported",r.get("claim_verdict"),r)
                self.assertEqual("audited",r["audit_trace"]["verdict"],r)
            # Explicit taxonomic or purpose denial must veto the same
            # assertion after semantic mapping; it is not a negative fact.
            denial=fx.root/"anti_graph.json"
            denial.write_text(json.dumps({"schema":"sirius.answer-denials.v1","denied":[
                {"language":lang.upper(),"subject":s,"predicate":"is_a","value":t},
                {"language":lang.upper(),"subject":s,"predicate":purpose_rel,"value":u}]}),encoding="utf-8")
            for q in (kind_q,purpose_q):
                r=fx.ask(q,lang);self.assertEqual("unknown",r.get("claim_verdict"),r)
                self.assertIn("denied_by_anti_graph",r.get("audit_trace",{}).get("gaps",[]),r)
            denial.unlink()
        self.assertFalse(fx.calls)

    def test_compound_held_out_agreement_and_exact_multiword_scope(self):
        for lang,s,t,u,text in (
            ("SK","odmerka","meracia nádoba","meranie objemu","Odmerka je meracia nádoba slúžiaca na meranie objemu."),
            ("SK","stopky","meracie prístroje","meranie času","Stopky sú meracie prístroje slúžiace na meranie času."),
            ("SK","skúšobná šablóna","pomôcka","prenos rozmeru","Skúšobná šablóna je pomôcka, ktorá sa používa na prenos rozmeru."),
            ("EN","fixture timers","digital instruments","time measurement","Fixture timers are digital instruments used for time measurement."),
            ("EN","fixture gauge","precision instrument","measurement of pressure","Fixture gauge is a precision instrument, which is used for measurement of pressure."),
        ):
            with self.subTest(lang=lang,s=s):
                g=KnowledgeGraph();g.add_entity(s,document(s,text,lang));g.add_entity(t);g.add_entity(u)
                proposals=relationship_proposals(s,g.get_attributes(s),lang)
                self.assertEqual(2,len(proposals),proposals)
                for p in proposals:
                    reason,edge=self.audit(g,lang,p)
                    self.assertEqual("audited",reason,p)
                    self.assertEqual(text,edge["evidence"])
                # Do not silently downgrade a precise class or purpose to
                # a shorter, coincidentally existing endpoint.
                for p in proposals:
                    parts=p["target"].split()
                    if len(parts)>1:
                        shorter=parts[-1]
                        g.add_entity(shorter)
                        forged={**p,"target":shorter,"literal_target":shorter}
                        self.assertIsNone(self.audit(g,lang,forged)[1],forged)

    def test_definitions_split_type_and_purpose_without_entity_specific_rules(self):
        for lang, class_stem, purpose_stem, forms in (
            ("SK","merací prístroj","meranie veličiny",(
                "{s} je {t} slúžiaci na {u}.", "{s} je {t} používaný na {u}.",
                "{s} je {t}, ktorý slúži na {u}.", "{s} je {t}, ktorý sa používa na {u}.")),
            ("EN","optical instrument","measurement process",(
                "{s} is an {t} used for {u}.", "{s} is a type of {t} used for {u}.",
                "{s} is an {t} that is used for {u}.", "{s} is an {t}, which is used for {u}.")),
        ):
            use="používa sa na" if lang=="SK" else "used for"
            for index in range(60):
                token=chr(97+index//26)+chr(97+index%26)+"ex"
                subject=("skúšobný snímač " if lang=="SK" else "fixture scanner ")+token
                typ=class_stem+" "+token;purpose=purpose_stem+" "+token
                statement=forms[index%len(forms)].format(s=subject.capitalize(),t=typ,u=purpose)
                with self.subTest(lang=lang,index=index):
                    kg=KnowledgeGraph()
                    kg.add_entity(subject,document(subject,statement,lang))
                    for target in (typ,purpose):kg.add_entity(target)
                    proposals=relationship_proposals(subject,kg.get_attributes(subject),lang)
                    self.assertEqual({("is_a",typ),(use,purpose)},{(p["relation"],p["target"]) for p in proposals})
                    self.assertEqual(2,len(proposals))
                    for proposal in proposals:
                        self.assertEqual(statement,proposal["evidence"])
                        reason,edge=self.audit(kg,lang,proposal)
                        self.assertEqual("audited",reason,proposal)
                        self.assertEqual(statement,edge["evidence"])
                        self.assertEqual("supported_by_stored_source",edge["verification_status"])
                    path=self.root/(lang+"-"+token+".json")
                    KGExportImport5(kg).export_to_file(str(path))
                    relationship_batch(SimpleNamespace(),kg,lang,path,lambda:False)
                    self.assertEqual({("is_a",typ),(use,purpose)},{(e["relation"],e["target"]) for e in kg.relations})
                    restored=KnowledgeGraph()
                    KGExportImport5(restored).import_from_file(str(path))
                    self.assertEqual(kg.relations,restored.relations)

    def test_definition_split_rejects_reversed_qualified_and_ambiguous_assertions(self):
        for lang,s,t,u,positive,unsafe,negative in (
          ("SK","skúšobný snímač","merací prístroj","meranie tlaku",
           "Skúšobný snímač je merací prístroj slúžiaci na meranie tlaku.",
           ("Skúšobný snímač nie je merací prístroj slúžiaci na meranie tlaku.",
            "Skúšobný snímač je merací prístroj slúžiaci na meranie tlaku iba keď je zapnutý.",
            "Skúšobný snímač je fotografia meracieho prístroja slúžiaceho na meranie tlaku.",
            "Skúšobný snímač je merací prístroj slúžiaci na meranie tlaku alebo teploty.",
            "Skúšobný snímač môže byť merací prístroj slúžiaci na meranie tlaku.",
            "Skúšobný snímač je merací prístroj neslúžiaci na meranie tlaku.",
            "Skúšobný snímač je iný merací prístroj slúžiaci na meranie tlaku."),
           "Skúšobný snímač je merací prístroj neslúžiaci na meranie tlaku."),
          ("EN","fixture scanner","optical instrument","image acquisition",
           "Fixture scanner is an optical instrument used for image acquisition.",
           ("Fixture scanner is not an optical instrument used for image acquisition.",
            "Fixture scanner is an optical instrument used for image acquisition only when active.",
            "Fixture scanner is a photograph of an optical instrument used for image acquisition.",
            "Fixture scanner is an optical instrument used for image acquisition or storage.",
            "Fixture scanner may be an optical instrument used for image acquisition.",
            "Fixture scanner is an optical instrument not used for image acquisition.",
            "Fixture scanner is another optical instrument used for image acquisition."),
           "Fixture scanner is an optical instrument not used for image acquisition."),
        ):
            use="používa sa na" if lang=="SK" else "used for"
            kg=KnowledgeGraph();kg.add_entity(s,document(s,positive,lang))
            kg.add_entity(t);kg.add_entity(u)
            proposals=relationship_proposals(s,kg.get_attributes(s),lang)
            for p in proposals:
                forged={**p,"relation":use if p["relation"]=="is_a" else "is_a"}
                self.assertIsNone(self.audit(kg,lang,forged)[1],forged)
                forged={**p,"target":u if p["target"]==t else t,"literal_target":u if p["target"]==t else t}
                self.assertIsNone(self.audit(kg,lang,forged)[1],forged)
                forged={**p,"source":p["target"],"target":s,"literal_target":s}
                self.assertIsNone(self.audit(kg,lang,forged)[1],forged)
            # Other active source with a contrary use remains a review gap.
            kg.set_attribute(s,"definition",{"text":negative,**document(s,negative,lang)["zhrnutie_provenance"]})
            purpose=next(p for p in proposals if p["relation"]==use)
            self.assertEqual("contradictory_or_modal_source",self.audit(kg,lang,purpose)[0])
            self.assertFalse(kg.relations)
            for i,statement in enumerate(unsafe):
                with self.subTest(lang=lang,statement=statement):
                    g=KnowledgeGraph();g.add_entity(s,document(s,statement,lang));g.add_entity(t);g.add_entity(u)
                    # Even a stored full/improper endpoint does not
                    # license the split to the two shorter identities.
                    props=relationship_proposals(s,g.get_attributes(s),lang)
                    self.assertFalse(any((p["relation"],p["target"]) in {("is_a",t),(use,u)} for p in props),props)
                    forged={**purpose,"evidence":statement}
                    self.assertIsNone(self.audit(g,lang,forged)[1],forged)

    def test_real_definition_type_and_purpose_await_endpoints_and_answer_after_envoy(self):
        fx=fixture.EnvoyDefinitions();fx.setUp()
        self.addCleanup(fx.doCleanups)
        for lang,s,t,u,statement,questions,checks,negative,reverse in (
            ("sk","teplomer","zariadenie","meranie teploty","Teplomer je zariadenie slúžiace na meranie teploty.",
             ("Kam patrí teplomer?","Na čo slúži teplomer?"),
             ("Je teplomer druh zariadenia?","Slúži teplomer na meranie teploty?","Je pravda, že teplomer je druh zariadenia?","Používa sa teplomer na meranie teploty?","Teplomer slúži na meranie teploty?"),
             ("Nie je teplomer druh zariadenia?","Neslúži teplomer na meranie teploty?"),
             ("Je zariadenie druh teplomera?","Slúži meranie teploty na teplomer?","Používa teplomer meranie teploty?")),
            ("en","thermometer","device","temperature measurement","Thermometer is a device used for temperature measurement.",
             ("What is thermometer classified as?","What is thermometer used for?"),
             ("Is thermometer a type of device?","Is thermometer used for temperature measurement?","Is it true that thermometer is a type of device?","Is it true that thermometer is used for temperature measurement?"),
             ("Isn't thermometer a type of device?","Is thermometer not used for temperature measurement?"),
             ("Is device a type of thermometer?","Is temperature measurement used for thermometer?","Does thermometer use temperature measurement?")),
        ):
            g=fx.app.kg_sk if lang=="sk" else fx.app.kg_en
            lang_code=lang.upper();use="používa sa na" if lang=="sk" else "used for"
            g.add_entity(s,document(s,statement,lang_code))
            path=Path(fx.app.sk_file if lang=="sk" else fx.app.en_file)
            KGExportImport5(g).export_to_file(str(path))
            owner=SimpleNamespace()
            relationship_batch(owner,g,lang_code,path,lambda:False)
            self.assertEqual({s},set(g.entities))
            self.assertFalse(g.relations)
            queue=json.loads((fx.root/"professor_relationship_proposals.json").read_bytes())["items"]
            self.assertEqual({("is_a",t),(use,u)},{(p["relation"],p["target"]) for p in queue if p["source"]==s and p["language"]==lang_code})
            for target,relation in ((t,"is_a"),(u,use)):
                text=f"{target.capitalize()} je skúšobný pojem." if lang=="sk" else f"{target.capitalize()} is a fixture."
                fx.records[(lang,target)]=fixture.page(target.capitalize(),text,lang)
                fx.results[(lang,target)]=[target.capitalize()]
                fx.accepted(("Čo je " if lang=="sk" else "What is ")+target+"?",lang)
                relationship_batch(owner,g,lang_code,path,lambda:False)
                self.assertIsNotNone(g.find_relation(s,relation,target))
                if target==t:self.assertIsNone(g.find_relation(s,use,u))
            n=len(fx.calls)
            fx.app=fx.runtime()
            for query,expected,predicate in zip(questions,(t,u),("is_a",use)):
                answer=fx.ask(query,lang)
                self.assertEqual("audited",answer["audit_trace"]["verdict"],answer)
                self.assertIn((predicate,expected),{(c["predicate"],c["value"]) for c in answer["audit_trace"]["claims"]})
                self.assertIn(statement,answer["source_details"])
            for query in checks:
                answer=fx.ask(query,lang)
                self.assertEqual("supported",answer.get("claim_verdict"),(query,answer))
                self.assertEqual("audited",answer["audit_trace"]["verdict"],answer)
            for query in negative:
                answer=fx.ask(query,lang)
                self.assertEqual("contradicted",answer.get("claim_verdict"),(query,answer))
            for query in reverse:
                answer=fx.ask(query,lang)
                self.assertEqual("unknown",answer.get("claim_verdict"),(query,answer))
            self.assertEqual(n,len(fx.calls))

    def test_alternate_sourced_passage_survives_older_duplicates(self):
        # Independent subjects, fields and source failures. A complete-looking
        # provenance is NOT approval: the Auditor can reject that source and
        # must still get the independently valid alternative.
        for lang, verb, stem, target_stem, denial in (
            ("SK","obsahuje","skúšobný zásobník","skúšobná zložka","neobsahuje"),
            ("EN","contains","fixture reservoir","fixture ingredient","does not contain"),
        ):
            for index in range(24):
                token=chr(97+index//26)+chr(97+index%26)+"ex"
                subject=stem+" "+token; target=target_stem+" "+token
                sentence=f"{subject.capitalize()} {verb} {target}."
                metadata=document(subject,sentence,lang)["zhrnutie_provenance"]
                for variant in ("old_unsourced","bad_url","inactive","quarantined_negative","only_old","conflict","negative_metadata","denied"):
                    with self.subTest(lang=lang,index=index,variant=variant):
                        attrs={"nazov":subject,"stav":"obohatené_cez_envoy","zhrnutie":sentence}
                        if variant!="only_old":
                            attrs["definition"]={"text":sentence,**metadata}
                        if variant=="bad_url":
                            attrs["zhrnutie_provenance"]={**metadata,"source_url":"https://example.invalid/fixture"}
                        elif variant=="inactive":
                            attrs["zhrnutie"]={"text":sentence,**metadata,"status":"quarantined"}
                        elif variant=="quarantined_negative":
                            attrs["zhrnutie"]={"text":f"{subject.capitalize()} {denial} {target}.",**metadata,"status":"quarantined"}
                        elif variant=="negative_metadata":
                            attrs["zhrnutie"]={"text":sentence,**metadata,"polarity":"negative"}
                        elif variant=="conflict":
                            # The other field's active explicit negative remains
                            # a review conflict even with a fully valid later source.
                            attrs["zhrnutie"]=f"{subject.capitalize()} {denial} {target}."
                        kg=KnowledgeGraph()
                        kg.add_entity(subject,attrs);kg.add_entity(target)
                        path=self.root/(lang+"-"+token+"-"+variant+".json")
                        self.assertEqual("ok",KGExportImport5(kg).export_to_file(str(path))["status"])
                        self.anti.unlink(missing_ok=True)
                        if variant=="denied":
                            self.anti.write_text(json.dumps({"schema":"sirius.answer-denials.v1",
                                "denied":[{"language":lang,"subject":subject,"predicate":verb,"value":target}]}),encoding="utf-8")
                        owner=SimpleNamespace()
                        relationship_batch(owner,kg,lang,path,lambda:False)
                        edge=kg.find_relation(subject,verb,target)
                        if variant in {"old_unsourced","bad_url","inactive","quarantined_negative"}:
                            self.assertIsNotNone(edge)
                            self.assertEqual(metadata["source_url"],edge["source_url"])
                            self.assertEqual(sentence,edge["evidence"])
                            self.assertEqual(1,len(kg.relations))
                            queue=json.loads((self.root/"professor_relationship_proposals.json").read_bytes()) if (self.root/"professor_relationship_proposals.json").exists() else {"items":[]}
                            self.assertFalse(any(x["source"]==subject and x["language"]==lang for x in queue["items"]))
                        else:
                            self.assertIsNone(edge)
                            self.assertFalse(kg.relations)
                            queue=json.loads((self.root/"professor_relationship_proposals.json").read_bytes())
                            own=[x for x in queue["items"] if x["language"]==lang and x["source"]==subject]
                            self.assertEqual(1,len(own),own)
                            self.assertEqual({"only_old":"missing_source","conflict":"contradictory_or_modal_source",
                                              "negative_metadata":"contradictory_or_modal_source","denied":"denied_by_anti_graph"}[variant],own[0]["reason"])
                        restored=KnowledgeGraph()
                        self.assertEqual("ok",KGExportImport5(restored).import_from_file(str(path))["status"])
                        self.assertEqual(kg.relations,restored.relations)
                        relationship_batch(SimpleNamespace(),restored,lang,path,lambda:False)
                        self.assertEqual(kg.relations,restored.relations)
                self.anti.unlink(missing_ok=True)

    def test_alternate_after_batch_boundary_clears_earlier_review(self):
        for lang,s,verb,prefix in (
            ("SK","skúšobný zásobník","obsahuje","skúšobná zložka"),
            ("EN","fixture reservoir","contains","fixture ingredient"),
        ):
            targets=[prefix+" "+chr(97+i)+"ex" for i in range(12)]
            sentences=[f"{s.capitalize()} {verb} {t}." for t in targets]
            attrs=document(s," ".join(sentences),lang)
            meta=deepcopy(attrs["zhrnutie_provenance"])
            # Put the bad complete source first for the last assertion only.
            # The first 11 use the correct summary. Independent alternate
            # definitions then occupy the next candidate slots.
            attrs["zhrnutie"]=" ".join(sentences[:11])
            attrs["definition"]={"text":sentences[-1],**meta,"source_url":"https://example.invalid/fixture"}
            attrs["definition_brief"]={"text":sentences[-1],**meta}
            kg=KnowledgeGraph();kg.add_entity(s,attrs)
            for t in targets:kg.add_entity(t)
            path=self.root/(lang+"-boundary.json")
            KGExportImport5(kg).export_to_file(str(path))
            owner=SimpleNamespace()
            relationship_batch(owner,kg,lang,path,lambda:False)
            self.assertEqual(11,len(kg.relations))
            self.assertIn(targets[-1],relationship_queue_summary(lang))
            relationship_batch(owner,kg,lang,path,lambda:False)
            self.assertEqual(12,len(kg.relations))
            self.assertNotIn(s,relationship_queue_summary(lang))
            edge=kg.find_relation(s,verb,targets[-1])
            self.assertEqual(meta["source_url"],edge["source_url"])

    def test_candidate_budget_continuation_and_late_target_survive_restart(self):
        from inspektor_general import auditor
        for lang, subject, verb, prefix in (
            ("SK","skúšobný zásobník","obsahuje","skúšobná zložka"),
            ("EN","fixture reservoir","contains","fixture ingredient"),
        ):
            for count in (12,13,25,37):
                with self.subTest(lang=lang,count=count):
                    targets=[prefix+" "+chr(97+i//26)+chr(97+i%26)+"ex" for i in range(count)]
                    sentences=[f"{subject.capitalize()} {verb} {t}." for t in targets]
                    kg=KnowledgeGraph();kg.add_entity(subject,document(subject," ".join(sentences),lang))
                    # An early and a late target remain unconfirmed across
                    # chunks; all other existing identities are learned.
                    missing={targets[0],targets[-1]}
                    for t in targets:
                        if t not in missing:kg.add_entity(t)
                    path=self.root/(lang+"-long-"+str(count)+".json")
                    self.assertEqual("ok",KGExportImport5(kg).export_to_file(str(path))["status"])
                    self.assertEqual(count,len(relationship_proposals(subject,kg.get_attributes(subject),lang)))
                    owner=SimpleNamespace()
                    for i in range((count+11)//12+1):
                        with patch.object(auditor,"audit_professor_relationship",wraps=auditor.audit_professor_relationship) as audited:
                            relationship_batch(owner,kg,lang,path,lambda:False)
                            self.assertLessEqual(audited.call_count,12)
                    self.assertEqual(count-2,len(kg.relations))
                    self.assertTrue(all(kg.find_relation(subject,verb,t) is None for t in missing))
                    queue=json.loads((self.root/"professor_relationship_proposals.json").read_bytes())
                    pending={x["target"] for x in queue["items"] if x["language"]==lang and x["source"]==subject}
                    self.assertEqual(missing,pending)
                    for t in missing:kg.add_entity(t)  # independently confirmed endpoint
                    KGExportImport5(kg).export_to_file(str(path))
                    for i in range((count+11)//12+1):
                        relationship_batch(owner,kg,lang,path,lambda:False)
                    self.assertEqual(count,len(kg.relations))
                    self.assertNotIn(subject,relationship_queue_summary(lang))
                    for i,t in enumerate(targets):
                        edge=kg.find_relation(subject,verb,t)
                        self.assertEqual(sentences[i],edge["evidence"])
                        self.assertEqual("supported_by_stored_source",edge["verification_status"])
                    restored=KnowledgeGraph()
                    KGExportImport5(restored).import_from_file(str(path))
                    restarted=SimpleNamespace()
                    before=path.read_bytes()
                    for _ in range((count+11)//12+1):
                        relationship_batch(restarted,restored,lang,path,lambda:False)
                    self.assertEqual(kg.relations,restored.relations)
                    self.assertEqual(before,path.read_bytes())

    def test_many_long_topics_all_get_a_slice_without_exceeding_budget(self):
        from collections import Counter
        from inspektor_general import auditor
        for lang,stem,verb,prefix in (
            ("SK","skúšobný zásobník","obsahuje","skúšobná zložka"),
            ("EN","fixture reservoir","contains","fixture ingredient"),
        ):
            kg=KnowledgeGraph()
            subjects=[stem+" "+chr(97+i)+"ex" for i in range(18)]
            targets=[prefix+" "+chr(97+i)+"ex" for i in range(13)]
            for t in targets:kg.add_entity(t)
            for s in subjects:
                kg.add_entity(s,document(s," ".join(f"{s.capitalize()} {verb} {t}." for t in targets),lang))
            path=self.root/(lang+"-many-topics.json");KGExportImport5(kg).export_to_file(str(path))
            owner=SimpleNamespace()
            for _ in range(6):
                with patch.object(auditor,"audit_professor_relationship",wraps=auditor.audit_professor_relationship) as audited:
                    relationship_batch(owner,kg,lang,path,lambda:False)
                    counts=Counter(c.args[2]["source"] for c in audited.call_args_list)
                    self.assertLessEqual(len(counts),16)
                    self.assertTrue(all(n<=12 for n in counts.values()),counts)
            self.assertEqual(len(subjects)*len(targets),len(kg.relations))
            for s in subjects:
                for t in targets:self.assertIsNotNone(kg.find_relation(s,verb,t))
            self.assertEqual(len(subjects),len(owner._professor_relation_scan[lang]))
            self.assertFalse(owner._professor_relation_progress[lang])

    def test_continuation_is_retryable_on_export_failure_and_changed_source(self):
        kg=KnowledgeGraph();s="fixture reservoir";verb="contains"
        targets=["fixture ingredient "+chr(97+i//26)+chr(97+i%26)+"ex" for i in range(25)]
        sentences=[f"{s.capitalize()} {verb} {t}." for t in targets]
        kg.add_entity(s,document(s," ".join(sentences),"EN"))
        for t in targets:kg.add_entity(t)
        path=self.root/"retry.json";KGExportImport5(kg).export_to_file(str(path))
        owner=SimpleNamespace();relationship_batch(owner,kg,"EN",path,lambda:False)
        self.assertEqual(12,len(kg.relations))
        cursor=deepcopy(owner._professor_relation_progress)
        before=path.read_bytes();edges=deepcopy(kg.relations)
        with patch.object(KGExportImport5,"export_to_file",return_value={"status":"error","error":"fixture"}):
            with self.assertRaises(RuntimeError):relationship_batch(owner,kg,"EN",path,lambda:False)
        self.assertEqual(edges,kg.relations)
        self.assertEqual(before,path.read_bytes())
        self.assertEqual(cursor,owner._professor_relation_progress)
        # Source changes while the cursor is pending. Re-start against
        # current evidence, do not release a removed assertion.
        kg.set_attribute(s,"zhrnutie"," ".join(sentences[:-1]))
        for _ in range(4):relationship_batch(owner,kg,"EN",path,lambda:False)
        self.assertEqual(24,len(kg.relations))
        self.assertIsNone(kg.find_relation(s,verb,targets[-1]))
        self.assertNotIn(s,owner._professor_relation_progress.get("EN",{}))

    def test_zero_saves_do_not_end_pending_candidate_scan(self):
        for lang,s,verb,prefix in (
            ("SK","skúšobný zásobník","obsahuje","skúšobná zložka"),
            ("EN","fixture reservoir","contains","fixture ingredient"),
        ):
            targets=[prefix+" "+chr(97+i)+"ex" for i in range(13)]
            kg=KnowledgeGraph()
            kg.add_entity(s,document(s," ".join(f"{s.capitalize()} {verb} {t}." for t in targets),lang))
            kg.add_entity(targets[-1])
            path=self.root/(lang+"-zero.json")
            KGExportImport5(kg).export_to_file(str(path));owner=SimpleNamespace()
            relationship_batch(owner,kg,lang,path,lambda:False)
            self.assertFalse(kg.relations)
            self.assertIn(s,owner._professor_relation_progress[lang])
            relationship_batch(owner,kg,lang,path,lambda:False)
            self.assertEqual(1,len(kg.relations))
            self.assertIsNotNone(kg.find_relation(s,verb,targets[-1]))
            queue=json.loads((self.root/"professor_relationship_proposals.json").read_bytes())["items"]
            self.assertEqual(set(targets[:-1]),{x["target"] for x in queue if x["language"]==lang and x["source"]==s})

    def test_late_mock_envoy_target_is_learned_via_actual_idle_entrypoint(self):
        import sirius_orchestrator as orch
        fx=fixture.EnvoyDefinitions();fx.setUp()
        self.addCleanup(fx.doCleanups)
        for lang,s,verb,prefix in (
            ("sk","model alfa","obsahuje","zložka"),
            ("en","fixture alpha","contains","ingredient"),
        ):
            g=fx.app.kg_sk if lang=="sk" else fx.app.kg_en
            targets=[prefix+" "+chr(97+i)+"ex" for i in range(13)]
            target=targets[-1]
            sentences=[f"{s.capitalize()} {verb} {t}." for t in targets]
            g.add_entity(s,document(s," ".join(sentences),lang.upper()))
            for t in targets[:-1]:g.add_entity(t)
            path=Path(fx.app.sk_file if lang=="sk" else fx.app.en_file)
            KGExportImport5(g).export_to_file(str(path))
            app=orch.SiriusOrchestrator.__new__(orch.SiriusOrchestrator)
            app.runtime=fx.app;app._professor_scan={}
            def idle():
                app._professor_language=lang.upper()
                with patch.object(orch,"REQ_FILE",str(fx.root/"missing-request.json")),patch.object(orch,"shutdown_requested",Event()):
                    app._professor_idle_batch()
            for _ in range(2):idle()
            self.assertEqual(12,len(g.relations))
            self.assertIn(target,relationship_queue_summary(lang.upper()))
            text=f"{target.capitalize()} je skúšobný pojem." if lang=="sk" else f"{target.capitalize()} is a fixture."
            fx.records[(lang,target)]=fixture.page(target.capitalize(),text,lang)
            fx.results[(lang,target)]=[target.capitalize()]
            fx.accepted(("Čo je " if lang=="sk" else "What is ")+target+"?",lang)
            self.assertIn(target,g.entities)
            n=len(fx.calls)
            for _ in range(3):idle()
            self.assertIsNotNone(g.find_relation(s,verb,target))
            queue=json.loads((fx.root/"professor_relationship_proposals.json").read_bytes())["items"]
            self.assertFalse(any(x["language"]==lang.upper() and x["source"]==s and x["target"]==target for x in queue))
            fx.app=fx.runtime()
            query=f"Čo obsahuje {s}?" if lang=="sk" else f"What does {s} contain?"
            answer=fx.ask(query,lang)
            self.assertEqual("audited",answer["audit_trace"]["verdict"],answer)
            self.assertEqual(set(targets),{c["value"] for c in answer["audit_trace"]["claims"]},answer)
            self.assertIn(sentences[-1],answer["source_details"])
            self.assertEqual(n,len(fx.calls))

    def test_real_panel_reads_late_audited_relation_after_restart(self):
        fx=fixture.EnvoyDefinitions();fx.setUp()
        self.addCleanup(fx.doCleanups)
        for lang,s,verb,prefix,q in (
            ("SK","skúšobný zásobník","obsahuje","skúšobná zložka","Čo obsahuje skúšobný zásobník?"),
            ("EN","fixture reservoir","contains","fixture ingredient","What does fixture reservoir contain?"),
        ):
            g=fx.app.kg_sk if lang=="SK" else fx.app.kg_en
            targets=[prefix+" "+chr(97+i)+"ex" for i in range(13)]
            sentences=[f"{s.capitalize()} {verb} {t}." for t in targets]
            attrs=document(s," ".join(sentences),lang)
            g.add_entity(s,attrs)
            for t in targets[:-1]:g.add_entity(t)
            path=Path(fx.app.sk_file if lang=="SK" else fx.app.en_file)
            KGExportImport5(g).export_to_file(str(path))
            owner=SimpleNamespace()
            relationship_batch(owner,g,lang,path,lambda:False)
            relationship_batch(owner,g,lang,path,lambda:False)
            self.assertEqual(12,len(g.relations))
            self.assertIn(targets[-1],relationship_queue_summary(lang))
            g.add_entity(targets[-1]);KGExportImport5(g).export_to_file(str(path))
            fx.app=fx.runtime()  # fresh runtime and Professor, stored graph
            g=fx.app.kg_sk if lang=="SK" else fx.app.kg_en
            owner=SimpleNamespace()
            for _ in range(3):relationship_batch(owner,g,lang,path,lambda:False)
            fx.app=fx.runtime()
            ret=fx.ask(q,lang.lower())
            trace=ret["audit_trace"]
            self.assertEqual("audited",trace["verdict"],ret)
            self.assertEqual(set(targets),{c["value"] for c in trace["claims"]},ret)
            self.assertIn(attrs["zhrnutie_provenance"]["source_url"],ret["source_details"])
            self.assertIn(sentences[-1],ret["source_details"])
            self.assertFalse(fx.calls)

    def test_many_unseen_subjects_direction_and_evidence(self):
        # Synthetic names and source records are fixtures, not real claims.
        for lang,verbs in (
          ("SK",(("obsahuje","obsahuje"),("patrí medzi","patrí medzi"),
                 ("sa používa na","používa sa na"),("vytvára","vytvára"),
                 ("potrebuje","potrebuje"),("používa","používa"))),
          ("EN",(("contains","contains"),("is a type of","is_a"),
                 ("is used for","used for"),("produces","produces"),
                 ("requires","requires"),("uses","uses")))):
            for idx in range(100):
                token=chr(97+idx//26)+chr(97+idx%26)+"ex"
                subject=("skúšobný predmet " if lang=="SK" else "fixture subject ")+token
                target=("skúšobný pojem " if lang=="SK" else "fixture target ")+token
                verb,relation=verbs[idx%len(verbs)]
                with self.subTest(lang=lang,idx=idx):
                    kg,p=self.make(subject,target,verb,lang)
                    reason,edge=self.audit(kg,lang,p)
                    self.assertEqual("audited",reason,p)
                    self.assertEqual((subject,relation,target),tuple(edge[k] for k in ("source","relation","target")))
                    self.assertEqual(p["evidence"],edge["evidence"])
                    self.assertEqual("supported_by_stored_source",edge["verification_status"])
                    self.assertEqual([],kg.relations)

    def test_missing_target_queue_then_new_entity_unlocks_it(self):
        for lang,subject,target,verb in (
          ("SK","skúšobný ventil","skúšobný plyn","obsahuje"),
          ("EN","fixture valve","fixture gas","contains")):
            kg,p=self.make(subject,target,verb,lang,target_known=False)
            path=self.root/(lang+".json")
            self.assertEqual("ok",KGExportImport5(kg).export_to_file(str(path))["status"])
            relationship_batch(self.owner,kg,lang,path,lambda:False)
            self.assertNotIn(target,kg.entities)
            self.assertFalse(kg.relations)
            summary=relationship_queue_summary(lang)
            self.assertIn(subject,summary)
            self.assertIn(target,summary)
            # New entity has been independently acquired/confirmed; no new
            # relationship is manually added. Previously unbound proposal
            # is re-evaluated and accepted automatically.
            kg.add_entity(target)
            relationship_batch(self.owner,kg,lang,path,lambda:False)
            self.assertEqual(len(kg.relations),1)
            edge=kg.relations[0]
            self.assertEqual(edge["target"],target)
            self.assertIn("evidence",edge)
            self.assertIn("source_url",edge)
            self.assertNotIn(subject,relationship_queue_summary(lang))
            before=path.read_bytes()
            relationship_batch(self.owner,kg,lang,path,lambda:False)
            self.assertEqual(path.read_bytes(),before)
            # Persistence after reload and repeat scan.
            restored=KnowledgeGraph()
            self.assertEqual("ok",KGExportImport5(restored).import_from_file(str(path))["status"])
            self.assertEqual(restored.relations,kg.relations)
            relationship_batch(SimpleNamespace(),restored,lang,path,lambda:False)
            self.assertEqual(len(restored.relations),1)

    def test_formation_is_general_and_conditions_are_not_erased(self):
        for lang,s,t,verb in (("SK","skúšobná hmla","kondenzácia vodnej pary","vzniká"),
                             ("EN","fixture fog","condensation","forms by")):
            surface="kondenzáciou vodnej pary" if lang=="SK" else t
            kg=KnowledgeGraph()
            kg.add_entity(t)
            raw=f"{s.capitalize()} {verb} {surface}."
            conditional=raw+(" "+s.capitalize()+" vzniká vtedy, keď sa ochladí." if lang=="SK" else " "+s.capitalize()+" forms when air cools.")
            kg.add_entity(s,document(s,raw,lang))
            p=formation_proposal(s,kg.get_attributes(s),lang)
            self.assertEqual(p["target"],t)
            self.assertEqual("audited",self.audit(kg,lang,p)[0])
            kg.set_attribute(s,"zhrnutie",conditional)
            p=formation_proposal(s,kg.get_attributes(s),lang)
            self.assertTrue(p["condition"])
            self.assertIsNone(self.audit(kg,lang,p)[1])
            self.assertIsNone(self.audit(kg,lang,{**p,"condition":""})[1])

    def test_relative_clause_is_supported_but_plain_copula_not_taxonomy(self):
        for lang,s,t,verb,relative in (
            ("SK","skúšobný nápoj","skúšobná zložka","obsahuje",", ktorá je rozpustená"),
            ("EN","fixture drink","fixture ingredient","contains",", which is dissolved")):
            kg=KnowledgeGraph();kg.add_entity(t)
            sentence=f"{s.capitalize()} {verb} {t}{relative}."
            kg.add_entity(s,document(s,sentence,lang))
            p=relationship_proposals(s,kg.get_attributes(s),lang)[0]
            self.assertEqual(p["target"],t)
            self.assertEqual(self.audit(kg,lang,p)[0],"audited")
        kg,p=self.make("skúšobný kužeľ","skúšobné teleso","je","SK")
        self.assertEqual(p["relation"],"je")
        self.assertEqual(self.audit(kg,"SK",p)[0],"copula_needs_review")

    def test_reject_tampering_source_alias_conflict_and_notation(self):
        kg,p=self.make("fixture fluid","fixture gas","contains","EN")
        for changed in (
            {**p,"target":"different target"}, {**p,"evidence":"Fixture fluid contains another gas."},
            {**p,"relation":"is_a"}, {**p,"language":"SK"},
            {**p,"provenance":{**p["provenance"],"source_url":"https://example.invalid/fixture"}}):
            self.assertIsNone(self.audit(kg,"EN",changed)[1],changed)
        attrs=kg.get_attributes(p["source"])
        good=deepcopy(attrs)
        for url in ("https://en.wikipedia.org/wiki/Other", "https://en.wikipedia.org.evil.invalid/wiki/fixture_fluid"):
            attrs["zhrnutie_provenance"]["source_url"]=url
            fresh=relationship_proposals(p["source"],attrs,"EN")[0]
            self.assertIsNone(self.audit(kg,"EN",fresh)[1])
        attrs.clear();attrs.update(deepcopy(good))
        attrs["zhrnutie"] += " Fixture fluid does not contain fixture gas."
        fresh=relationship_proposals(p["source"],attrs,"EN")[0]
        self.assertIsNone(self.audit(kg,"EN",fresh)[1])
        attrs.clear();attrs.update(deepcopy(good))
        kg.add_entity("fixture alias",{"type":"alias"})
        kg.add_relation("fixture gas","alias","fixture alias")
        self.assertIsNone(self.audit(kg,"EN",p)[1])
        kg,p=self.make("fixture fluid","CO","contains","EN")
        self.assertEqual("notation_needs_typed_reference",self.audit(kg,"EN",p)[0])

    def test_negated_qualified_fragments_never_promoted(self):
        for lang,s,examples in (
            ("SK","skúšobný predmet",("Skúšobný predmet neobsahuje plyn.","Skúšobný predmet môže obsahovať plyn.",
                 "Skúšobný predmet obsahuje plyn alebo vodu.", "Skúšobný predmet obsahuje plyn")),
            ("EN","fixture subject",("Fixture subject does not contain gas.","Fixture subject may contain gas.",
                 "Fixture subject contains gas or water.","Fixture subject contains gas"))):
            for text in examples:
                self.assertEqual(relationship_proposals(s,document(s,text,lang),lang),(),text)

    def test_manufacturing_lists_inflection_and_aid_are_distinct(self):
        for lang,subject,raw,targets,expect in (
            ("SK","skúšobný výrobok",
             "Skúšobný výrobok je súčiastka vyrábaná z plastu, dreva a gumy pomocou lepidla.",
             ["plast","drevo","guma","lepidlo"],
             {"plast":"vyrába sa z","drevo":"vyrába sa z","guma":"vyrába sa z","lepidlo":"vyrába sa pomocou"}),
            ("EN","fixture panel",
             "Fixture panel is a component made from plastic, wood and rubber using glue.",
             ["plastic","wood","rubber","glue"],
             {"plastic":"made from","wood":"made from","rubber":"made from","glue":"produced using"})):
            kg=KnowledgeGraph();kg.add_entity(subject,document(subject,raw,lang))
            for t in targets:kg.add_entity(t)
            proposals=relationship_proposals(subject,kg.get_attributes(subject),lang)
            self.assertEqual(len(proposals),4,proposals)
            edges={}
            for proposal in proposals:
                reason,edge=self.audit(kg,lang,proposal)
                self.assertEqual("audited",reason,proposal)
                edges[edge["target"]]=edge["relation"]
                if edge["relation"] in ("vyrába sa z","made from"):
                    self.assertEqual("3",edge["source_list_size"])
                else:
                    self.assertNotIn("source_list_size",edge)
                    forged={**proposal,"relation":"vyrába sa z" if lang=="SK" else "made from"}
                    self.assertIsNone(self.audit(kg,lang,forged)[1])
            self.assertEqual(expect,edges)
        kg=KnowledgeGraph()
        kg.add_entity("skúšobný nápoj",document("skúšobný nápoj","Skúšobný nápoj sa vyrába z vody a sladu.","SK"))
        kg.add_entity("voda")
        kg.add_entity("vody")
        p=relationship_proposals("skúšobný nápoj",kg.get_attributes("skúšobný nápoj"),"SK")[0]
        self.assertEqual("unbound_target",self.audit(kg,"SK",p)[0])

    def test_material_answer_partial_until_other_targets_confirmed(self):
        fx=fixture.EnvoyDefinitions()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        kg=fx.app.kg_sk
        subject="skúšobný nápoj"
        kg.add_entity(subject,document(subject,"Skúšobný nápoj sa vyrába z vody a sladu pomocou kvasiniek.","SK"))
        kg.add_entity("voda")
        path=Path(fx.app.sk_file)
        KGExportImport5(kg).export_to_file(str(path))
        owner=SimpleNamespace()
        relationship_batch(owner,kg,"SK",path,lambda:False)
        r=fx.ask("Z čoho sa vyrába skúšobný nápoj?","sk")
        self.assertEqual("partial",r["answer_state"],r)
        self.assertEqual({"voda"},{c["value"] for c in r["audit_trace"]["claims"]})
        for subject2 in ("slad","kvasinky"):
            kg.add_entity(subject2)
        relationship_batch(owner,kg,"SK",path,lambda:False)
        self.assertIsNotNone(kg.find_relation(subject,"vyrába sa pomocou","kvasinky"))
        r=fx.ask("Z čoho sa vyrába skúšobný nápoj?","sk")
        self.assertEqual("supported",r["answer_state"],r)
        self.assertEqual({"voda","slad"},{c["value"] for c in r["audit_trace"]["claims"]})
        self.assertFalse(fx.calls)

    def test_denial_quarantine_and_membership_cycle(self):
        kg,p=self.make("fixture child","fixture parent","is a type of","EN")
        self.anti.write_text(json.dumps({"schema":"sirius.answer-denials.v1",
            "denied":[{"language":"EN","subject":"fixture child","predicate":"is_a","value":"fixture parent"}]}),encoding="utf-8")
        self.assertEqual("denied_by_anti_graph",self.audit(kg,"EN",p)[0])
        self.anti.unlink()
        rec={"source":"fixture child","relation":"is_a","target":"fixture parent"}
        kg.quality_quarantine=[{"kind":"relation","record":rec,"fingerprint":digest(rec),"reason":"fixture"}]
        self.assertEqual("quarantined_assertion",self.audit(kg,"EN",p)[0])
        kg.quality_quarantine=[]
        kg.add_relation("fixture parent","is_a","fixture child")
        self.assertEqual("membership_cycle",self.audit(kg,"EN",p)[0])

    def test_transaction_rolls_back_on_foreground_or_export_failure(self):
        kg,p=self.make("fixture object","fixture material","is made of","EN")
        path=self.root/"en.json"
        KGExportImport5(kg).export_to_file(str(path))
        before=path.read_bytes(); interrupted=Event()
        export=KGExportImport5.export_to_file
        def enqueue(adapter, target):
            result=export(adapter,target)
            interrupted.set()
            return result
        with patch.object(KGExportImport5,"export_to_file",autospec=True,side_effect=enqueue):
            relationship_batch(self.owner,kg,"EN",path,interrupted.is_set)
        self.assertEqual([],kg.relations)
        self.assertEqual({},kg.relation_index)
        self.assertEqual(path.read_bytes(),before)
        interrupted.clear()
        with patch.object(KGExportImport5,"export_to_file",return_value={"status":"error","error":"fixture"}):
            with self.assertRaises(RuntimeError):
                relationship_batch(self.owner,kg,"EN",path,lambda:False)
        self.assertEqual([],kg.relations)
        self.assertEqual(path.read_bytes(),before)
        relationship_batch(self.owner,kg,"EN",path,lambda:False)
        self.assertEqual(1,len(kg.relations))

    def test_real_runtime_answer_and_queue_command(self):
        fx=fixture.EnvoyDefinitions()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        kg=fx.app.kg_en
        subject,target="fixture vessel","fixture metal"
        kg.add_entity(subject,document(subject,"Fixture vessel is made of fixture metal.","EN"))
        kg.add_entity(target)
        path=Path(fx.app.en_file)
        KGExportImport5(kg).export_to_file(str(path))
        # Ask via real RuntimeCore, not just extraction.
        # Exercise the actual idle orchestrator entry point, not just
        # the helper. No HTTP listener or real network is started.
        import sirius_orchestrator as orch
        app=orch.SiriusOrchestrator.__new__(orch.SiriusOrchestrator)
        app.runtime=fx.app
        app._professor_scan={}
        app._professor_language="EN"
        with patch.object(orch,"REQ_FILE",str(self.root/"missing-request.json")), \
                patch.object(orch,"shutdown_requested",Event()):
            app._professor_idle_batch()
        self.assertIsNotNone(kg.find_relation(subject,"made of",target))
        r=fx.ask("What is fixture vessel made of?","en")
        self.assertFalse(r.get("knowledge_gap"),r)
        self.assertTrue(any("Fixture vessel is made of fixture metal." in
                        str(e.get("provenance",{})) for e in r.get("audit_trace",{}).get("evidence",[])),r)
        self.assertIn("Fixture vessel is made of fixture metal.",r["source_details"])
        self.assertNotIn("supported_by_stored_source",r["message"])
        start=fx.ask("What is Zorunavex?","en")
        self.assertIn(start["status"],("pending_confirmation","ENVOY_PROPOSAL"))
        r=fx.ask("Show professor proposals","en")
        self.assertEqual(r["inspektor"]["intent"],"PROFESSOR_PROPOSALS")
        self.assertEqual(fx.ask("YES","en")["inspektor"]["intent"],"NO_PENDING_REQUEST")
        self.assertFalse(fx.calls)

    def test_alias_proof_many_unseen_sk_en_and_reject_unsupported(self):
        for lang in ("SK","EN"):
            for n in range(60):
                token=chr(97+n//26)+chr(97+n%26)+"x"
                subj=("skúšobný predmet " if lang=="SK" else "fixture object ")+token
                alias=("skúšobný materiál " if lang=="SK" else "fixture material ")+token
                canonical=("skúšobná látka " if lang=="SK" else "fixture substance ")+token
                verb="obsahuje" if lang=="SK" else "contains"
                with self.subTest(lang=lang,n=n):
                    kg,proposal=self.make(subj,alias,verb,lang,target_known=False)
                    lead=(f"{canonical.capitalize()}, nazývaná aj {alias}, je skúšobná látka."
                          if lang=="SK" else f"{canonical.capitalize()}, also known as {alias}, is a fixture.")
                    kg.add_entity(canonical,document(canonical,lead,lang))
                    kg.add_entity(alias,{"type":"alias"})
                    kg.add_relation(alias,"alias",canonical)
                    reason,edge=self.audit(kg,lang,proposal)
                    self.assertEqual("audited",reason)
                    self.assertEqual(canonical,edge["target"])
                    self.assertEqual("explicit_stored_alternate_name",edge["alias_binding"])
                    self.assertEqual(lead,edge["alias_evidence"])
                    self.assertEqual(alias,edge["alias_name"])
                    kg.set_attribute(canonical,"zhrnutie",f"{canonical.capitalize()} is a fixture.")
                    self.assertIsNone(self.audit(kg,lang,proposal)[1])
                    kg.set_attribute(canonical,"zhrnutie",lead)
                    kg.add_entity("other fixture")
                    kg.add_relation(alias,"alias","other fixture")
                    self.assertIsNone(self.audit(kg,lang,proposal)[1])

    def test_context_alias_live_case_and_scope(self):
        from inspektor_general.professor_aliases import binding_current
        from runtime5.TECHNIC import _edges
        kg=KnowledgeGraph()
        doc="Pivo je kvasený nápoj vyrábaný z vody a chmeľu pomocou pivných kvasiniek."
        kg.add_entity("pivo",document("pivo",doc,"SK"))
        kg.add_entity("voda")
        kg.add_entity("chmeľ obyčajný",document("chmeľ obyčajný","Chmeľ obyčajný je rastlina.","SK"))
        kg.add_entity("chmeľ",{"type":"alias"})
        kg.add_relation("chmeľ","alias","chmeľ obyčajný")
        p=next(x for x in relationship_proposals("pivo",kg.get_attributes("pivo"),"SK") if x["target"]=="chmeľ")
        reason,edge=self.audit(kg,"SK",p)
        self.assertEqual("audited",reason)
        self.assertEqual("chmeľ obyčajný",edge["target"])
        self.assertEqual("reviewed_relation_context",edge["alias_binding"])
        self.assertIn("prazdroj.sk",edge["alias_source_url"])
        self.assertTrue(binding_current(edge,kg.entities,_edges(kg),"SK"))
        # No global equivalence or different predicate from the context row.
        kg.add_entity("iný nápoj",document("iný nápoj","Iný nápoj obsahuje chmeľ.","SK"))
        other=relationship_proposals("iný nápoj",kg.get_attributes("iný nápoj"),"SK")[0]
        self.assertIsNone(self.audit(kg,"SK",other)[1])
        self.anti.write_text(json.dumps({"schema":"sirius.answer-denials.v1",
            "denied":[{"language":"SK","subject":"chmeľ","predicate":"alias","value":"chmeľ obyčajný"}]}),encoding="utf-8")
        self.assertEqual("denied_by_anti_graph",self.audit(kg,"SK",p)[0])
        self.anti.unlink()
        rec={"source":"chmeľ","relation":"alias","target":"chmeľ obyčajný"}
        kg.quality_quarantine=[{"kind":"relation","record":rec,"fingerprint":digest(rec),"reason":"fixture"}]
        self.assertEqual("quarantined_assertion",self.audit(kg,"SK",p)[0])
        kg.quality_quarantine=[]
        kg.add_entity("iný chmeľ")
        kg.add_relation("chmeľ","alias","iný chmeľ")
        self.assertFalse(binding_current(edge,kg.entities,_edges(kg),"SK"))
        self.assertIsNone(self.audit(kg,"SK",p)[1])

    def test_alias_source_answer_and_queue_revisit(self):
        fx=fixture.EnvoyDefinitions()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        kg=fx.app.kg_en
        subject,alias,canonical="fixture vessel","fixture metal","fixture alloy"
        kg.add_entity(subject,document(subject,"Fixture vessel is made of fixture metal.","EN"))
        path=Path(fx.app.en_file)
        KGExportImport5(kg).export_to_file(str(path))
        owner=SimpleNamespace()
        relationship_batch(owner,kg,"EN",path,lambda:False)
        self.assertIn(alias,relationship_queue_summary("EN"))
        lead="Fixture alloy, also known as fixture metal, is a fixture."
        kg.add_entity(canonical,document(canonical,lead,"EN"))
        kg.add_entity(alias,{"type":"alias"})
        kg.add_relation(alias,"alias",canonical)
        for i in range(25):
            name="fresh fixture "+chr(97+i)
            kg.add_entity(name,document(name,f"{name.capitalize()} is a fixture.","EN"))
        relationship_batch(owner,kg,"EN",path,lambda:False)
        self.assertIsNotNone(kg.find_relation(subject,"made of",canonical))
        r=fx.ask("What is fixture vessel made of?","en")
        self.assertIn(canonical,r["message"])
        self.assertIn(lead,r["source_details"])
        self.assertIn("Name binding evidence",r["source_details"])
        self.assertFalse(fx.calls)
        kg.set_attribute(canonical,"zhrnutie","Fixture alloy is a fixture.")
        r=fx.ask("What is fixture vessel made of?","en")
        self.assertNotIn(canonical,r["message"])

    def test_acquired_envoy_alias_sk_en_without_manual_relationship(self):
        for lang,subject,alias,canonical,statement,lead in (
            ("SK","skúšobná nádoba","kov vzor","kov vzor typ","Skúšobná nádoba obsahuje kov vzor.",
             "Kov vzor typ, nazývaný aj kov vzor, je skúšobná látka."),
            ("EN","fixture vessel","fixture ore","fixture ore sample","Fixture vessel contains fixture ore.",
             "Fixture ore sample, also known as fixture ore, is a fixture.")):
            with self.subTest(lang=lang):
                fx=fixture.EnvoyDefinitions()
                fx.setUp()
                try:
                    kg=fx.app.kg_sk if lang=="SK" else fx.app.kg_en
                    kg.add_entity(subject,document(subject,statement,lang))
                    path=Path(fx.app.sk_file if lang=="SK" else fx.app.en_file)
                    KGExportImport5(kg).export_to_file(str(path))
                    owner=SimpleNamespace()
                    relationship_batch(owner,kg,lang,path,lambda:False)
                    self.assertFalse(kg.relations)
                    fx.results[(lang.lower(),alias)]=[canonical.title()]
                    fx.records[(lang.lower(),canonical)]=fixture.page(canonical.title(),lead,lang.lower())
                    result=fx.accepted(("Čo je " if lang=="SK" else "What is ")+alias+"?",lang.lower())
                    self.assertIn(canonical,kg.entities,result)
                    self.assertIsNotNone(kg.find_relation(alias,"alias",canonical))
                    calls=len(fx.calls)
                    relationship_batch(owner,kg,lang,path,lambda:False)
                    edge=kg.find_relation(subject,"obsahuje" if lang=="SK" else "contains",canonical)
                    self.assertIsNotNone(edge)
                    self.assertEqual("explicit_stored_alternate_name",edge["alias_binding"])
                    self.assertEqual(calls,len(fx.calls))
                finally:
                    fx.doCleanups()

    def test_grammar_forms_held_out_realistic_roles(self):
        rows=(
            ("SK","sklo","vyrába sa z","kremičitý piesok","Sklo sa vyrába z kremičitého piesku."),
            ("SK","bobor","žije v","rieka","Bobor žije v rieke."),
            ("SK","pstruh","žije v","sladká voda","Pstruh žije v sladkej vode."),
            ("SK","turbína","používa","para","Turbína používa paru."),
            ("SK","kompas","používa sa na","navigácia","Kompas sa používa na navigáciu."),
            ("SK","mikroskop","používa sa na","pozorovanie","Mikroskop slúži na pozorovanie."),
            ("SK","drevená stolička","vyrába sa z","drevo","Drevená stolička je vyrobená z dreva."),
            ("SK","kvasinka","is_a","huba","Kvasinka je druh huby."),
            ("EN","beaver","lives in","river","Beaver lives in rivers."),
            ("EN","compass","used for","navigation","A compass is used for navigation."),
            ("EN","microscope","used for","observation","A microscope is used for observation."),
        )
        for lang,subject,relation,target,source in rows:
            with self.subTest(lang=lang,subject=subject):
                kg=KnowledgeGraph()
                kg.add_entity(subject,document(subject,source,lang))
                p=relationship_proposals(subject,kg.get_attributes(subject),lang)[0]
                self.assertIsNone(self.audit(kg,lang,p)[1])
                kg.add_entity(target)
                reason,edge=self.audit(kg,lang,p)
                self.assertEqual("audited",reason)
                self.assertEqual((subject,relation,target),tuple(edge[k] for k in ("source","relation","target")))
                self.assertEqual(source,edge["evidence"])
                self.assertIsNone(self.audit(kg,lang,{**p,"target":"arbitrary wrong target"})[1])

    def test_grammar_forms_many_unseen_and_collisions(self):
        from inspektor_general.grammar_forms import literal_matches
        for n in range(60):
            token=chr(97+n//26)+chr(97+n%26)+"x"
            for lang,subject,relation,target,literal,verb in (
                ("SK","skúšobná nádoba "+token,"obsahuje","skúšobná látka "+token,"skúšobnú látku "+token,"obsahuje"),
                ("EN","fixture subject "+token,"lives in","fixture "+token+" river","fixture "+token+" rivers","lives in")):
                with self.subTest(lang=lang,n=n):
                    kg=KnowledgeGraph()
                    kg.add_entity(subject,document(subject,f"{subject.capitalize()} {verb} {literal}.",lang))
                    p=relationship_proposals(subject,kg.get_attributes(subject),lang)[0]
                    self.assertIsNone(self.audit(kg,lang,p)[1])
                    kg.add_entity(target)
                    reason,edge=self.audit(kg,lang,p)
                    self.assertEqual("audited",reason)
                    self.assertEqual(target,edge["target"])
                    # If the same spelling is also an independent real
                    # concept, never rank the inflected interpretation.
                    kg.add_entity(literal)
                    self.assertIsNone(self.audit(kg,lang,p)[1])
        self.assertFalse(literal_matches("poru","para","SK","používa"))
        self.assertFalse(literal_matches("rieke","rieka","SK","používa"))
        self.assertFalse(literal_matches("glasses","glass","EN","contains"))
        self.assertFalse(literal_matches("cos","co","EN","contains"))
        self.assertFalse(literal_matches("navigaciu","navigácia","SK","používa sa na"))

    def test_inflected_pending_target_prioritized(self):
        kg=KnowledgeGraph()
        subject="skúšobný bobor"
        kg.add_entity(subject,document(subject,"Skúšobný bobor žije v rieke.","SK"))
        path=self.root/"habitat.json"
        KGExportImport5(kg).export_to_file(str(path))
        owner=SimpleNamespace()
        relationship_batch(owner,kg,"SK",path,lambda:False)
        self.assertIn("rieke",relationship_queue_summary("SK"))
        for i in range(40):
            other="čerstvý model "+chr(97+i//26)+chr(97+i%26)
            kg.add_entity(other,document(other,f"{other.capitalize()} je skúšobný predmet.","SK"))
        kg.add_entity("rieka")
        relationship_batch(owner,kg,"SK",path,lambda:False)
        self.assertIsNotNone(kg.find_relation(subject,"žije v","rieka"))
        self.assertNotIn(subject,relationship_queue_summary("SK"))

    def test_grammar_opposing_forms_are_never_combined(self):
        for lang,subject,target,source in (
            ("SK","skúšobný bobor","rieka","Skúšobný bobor žije v rieke. Skúšobný bobor nežije v rieka."),
            ("SK","skúšobná turbína","para","Skúšobná turbína používa paru. Skúšobná turbína nepoužíva para."),
            ("EN","fixture beaver","river","Fixture beaver lives in rivers. Fixture beaver does not live in a river.")):
            with self.subTest(lang=lang,subject=subject):
                kg=KnowledgeGraph()
                kg.add_entity(subject,document(subject,source,lang))
                kg.add_entity(target)
                proposal=relationship_proposals(subject,kg.get_attributes(subject),lang)[0]
                self.assertEqual("contradictory_or_modal_source",self.audit(kg,lang,proposal)[0])
