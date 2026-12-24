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
