"""New Professor relations must survive acquisition, restart and panel audit."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json
import unittest

import test_envoy_definitions as fixtures
from professor.technic_explanation import relationship_batch


class LearnedRelationQueries(unittest.TestCase):
    setUp = fixtures.EnvoyDefinitions.setUp
    runtime = fixtures.EnvoyDefinitions.runtime
    api = fixtures.EnvoyDefinitions.api
    ask = fixtures.EnvoyDefinitions.ask
    accepted = fixtures.EnvoyDefinitions.accepted

    def graph(self, lang):
        return self.app.kg_sk if lang == "sk" else self.app.kg_en

    def edge(self, lang, subject, predicate, target, **extra):
        g = self.graph(lang)
        for label in (subject, target):
            if label not in g.entities:
                g.set_attribute(label, "definition", "Fixture only.")
        g.add_relation(subject, predicate, target)
        g.find_relation(subject, predicate, target).update(
            origin="fixture", source_url="https://example.test/record",
            **extra)

    def verify(self, lang, question, expected, aspect=None):
        answer = self.ask(question, lang)
        trace = answer.get("audit_trace", {})
        self.assertEqual("audited", trace.get("verdict"), (question, answer))
        self.assertEqual(expected, {(c["subject"], c["predicate"], c["value"]) for c in trace["claims"]})
        if aspect:
            self.assertEqual(["what", aspect], trace["aspect"])
        self.assertTrue(trace["evidence"])
        self.assertTrue(all(e["provenance"].get("source_url") for e in trace["evidence"]))
        self.assertEqual({e["evidence_id"] for e in trace["evidence"]},
                         {eid for c in trace["claims"] for eid in c["evidence_ids"]})

    def test_new_entities_use_and_containment_both_directions(self):
        for lang in ("sk", "en"):
            for i in range(24):
                code = chr(97+i)
                a, b, c, d = [f"fixture {x}{code}x" for x in ("alfa","beta","gama","delta")]
                contains, uses, group = ("obsahuje", "používa", "patrí medzi") if lang == "sk" else ("contains", "uses", "is_a")
                self.edge(lang, a, contains, b)
                self.edge(lang, a, uses, c)
                self.edge(lang, a, group, d)
                for q, expected, aspect in (
                    [(f"Čo obsahuje {a}?", (a,contains,b),"contents"),
                     (f"Čo {a} obsahuje?", (a,contains,b),"contents"),
                     (f"Kto alebo čo obsahuje {b}?", (a,contains,b),"containers_of"),
                     (f"Čo používa {a}?", (a,uses,c),"inputs_used"),
                     (f"Čo {a} používa?", (a,uses,c),"inputs_used"),
                     (f"Kto používa {c}?", (a,uses,c),"users_of"),
                     (f"Kam patrí {a}?", (a,group,d),"membership"),
                     (f"Do akej skupiny {a} patrí?", (a,group,d),"membership")] if lang=="sk" else
                    [(f"What does the {a} contain?", (a,contains,b),"contents"),
                     (f"Could you tell me what {a} contains?", (a,contains,b),"contents"),
                     (f"What contains {b}?", (a,contains,b),"containers_of"),
                     (f"What does {a} use?", (a,uses,c),"inputs_used"),
                     (f"Tell me what {a} uses.", (a,uses,c),"inputs_used"),
                     (f"What uses {c}?", (a,uses,c),"users_of"),
                     (f"What is {a} classified as?", (a,group,d),"classification"),
                     (f"Which group does {a} belong to?", (a,group,d),"membership")]):
                    with self.subTest(lang=lang,q=q):
                        self.verify(lang,q,{expected},aspect)
        self.assertEqual([], self.calls)

    def test_direction_collision_never_silently_switches(self):
        self.edge("sk","model alfa","používa","model beta")
        self.edge("sk","model gama","používa","model alfa")
        self.edge("sk","model alfa","obsahuje","model delta")
        self.edge("sk","model epsilon","obsahuje","model alfa")
        for q in ("Čo používa model alfa?", "Čo obsahuje model alfa?"):
            a=self.ask(q); self.assertEqual("NEEDS_CLARIFICATION",a["status"],a)
            self.assertFalse(a.get("evidence"))
        self.assertEqual("NEEDS_CLARIFICATION",self.ask("Čo používa model beta?")["status"])
        self.assertEqual("NEEDS_CLARIFICATION",self.ask("Čo obsahuje model delta?")["status"])
        self.verify("sk","Čo model alfa používa?",{("model alfa","používa","model beta")})
        self.verify("sk","Kto používa model alfa?",{("model gama","používa","model alfa")})
        self.verify("sk","Čo model alfa obsahuje?",{("model alfa","obsahuje","model delta")})
        self.edge("sk","nádoba","obsahuje","voda")
        self.edge("sk","voda","obsahuje","látka")
        self.verify("sk","Čo obsahuje vodu?",{("nádoba","obsahuje","voda")},"containers_of")
        self.assertEqual("NEEDS_CLARIFICATION",self.ask("Čo obsahuje voda?")["status"])
        self.verify("sk","Čo voda obsahuje?",{("voda","obsahuje","látka")},"contents")
        self.assertEqual([],self.calls)

    def test_missing_purpose_membership_conflict_and_no_source(self):
        self.edge("en","fixture alpha","used for","fixture purpose")
        self.edge("en","fixture beta","contains","fixture liquid")
        self.edge("en","fixture gamma","belongs to","fixture group")
        self.edge("en","fixture group","belongs to","fixture wider")
        self.edge("en","fixture bad","contains","fixture wrong")
        self.graph("en").find_relation("fixture bad","contains","fixture wrong").pop("source_url")
        self.graph("en").find_relation("fixture bad","contains","fixture wrong").pop("origin",None)
        self.edge("en","fixture beta","does not contain","fixture liquid")
        self.verify("en","What is fixture alpha used for?",{("fixture alpha","used for","fixture purpose")})
        self.verify("en","What group does fixture gamma belong to?",{("fixture gamma","belongs to","fixture group")})
        before=deepcopy((self.graph("en").entities,self.graph("en").relations))
        for q in ("What does fixture alpha use?", "What does fixture beta contain?",
                  "What does fixture bad contain?", "What is fixture gamma classified as?",
                  "What does fixture unknown use?"):
            with self.subTest(q=q):
                r=self.ask(q,"en"); self.assertFalse(r.get("audit_trace",{}).get("claims"),r)
                self.assertFalse(r.get("evidence"),r)
        self.assertEqual(before,(self.graph("en").entities,self.graph("en").relations))
        self.assertEqual([],self.calls)

    def test_explicit_composition_is_a_sourced_fallback_not_a_definition(self):
        for lang,topic,q in (("sk","model alfa","Čo obsahuje model alfa?"),
                             ("en","fixture alpha","What does fixture alpha contain?")):
            g=self.graph(lang)
            g.set_attribute(topic,"definition","Not a composition.")
            g.set_attribute(topic,"composition",{"text":"Fixture A + Fixture B.",
                "origin":"fixture","source_url":"https://example.test/composition"})
            r=self.ask(q,lang)
            self.assertEqual("audited",r["audit_trace"]["verdict"],r)
            self.assertEqual(["composition"],[e["attribute"] for e in r["evidence"]])
            self.assertIn("Fixture A + Fixture B",r["message"])
            rel="obsahuje" if lang=="sk" else "contains"
            self.edge(lang,topic,rel,"fixture component",negated=True)
            r=self.ask(q,lang)
            self.assertFalse(r["audit_trace"]["claims"],r)
        self.assertEqual([],self.calls)

    def test_denial_variant_pending_and_context(self):
        self.edge("en","fixture alpha","contains","fixture one")
        self.edge("en","fixture beta","contains","fixture two")
        self.edge("en","fixture beta","contains","fixture pending",status="pending")
        self.verify("en","What does fixture alpha contain?",{("fixture alpha","contains","fixture one")})
        self.verify("en","And fixture beta?",{("fixture beta","contains","fixture two")})
        (self.root/"anti_graph.json").write_text(json.dumps({"schema":"sirius.answer-denials.v1",
            "denied":[{"language":"EN","subject":"fixture beta","predicate":"contain","value":"fixture two"}]}))
        r=self.ask("What does fixture beta contain?","en")
        self.assertFalse(r.get("audit_trace",{}).get("claims"),r)
        self.assertEqual("rejected",r.get("audit_trace",{}).get("verdict"),r)
        self.assertEqual([],self.calls)

    def test_consent_learning_and_restart_all_six(self):
        cases=[
            ("sk","model alfa","kov alfa","obsahuje","Model alfa obsahuje kov alfa.","Čo obsahuje model alfa?"),
            ("sk","model gama","proces gama","používa","Model gama používa proces gama.","Čo používa model gama?"),
            ("sk","model epsilon","typ epsilon","patrí medzi","Model epsilon patrí medzi typ epsilon.","Kam patrí model epsilon?"),
            ("en","fixture alpha","metal alpha","contains","Fixture alpha contains metal alpha.","What does fixture alpha contain?"),
            ("en","fixture gamma","process gamma","uses","Fixture gamma uses process gamma.","What does fixture gamma use?"),
            ("en","fixture epsilon","group epsilon","is_a","Fixture epsilon is a kind of group epsilon.","What is fixture epsilon classified as?"),
        ]
        for lang,a,b,rel,sentence,q in cases:
            with self.subTest(q=q):
                g=self.graph(lang)
                prefix="Čo je " if lang=="sk" else "What is "
                for topic,statement in ((a,sentence),(b,f"{b.capitalize()} is a fixture." if lang=="en" else f"{b.capitalize()} je skúšobný pojem.")):
                    self.records[(lang,topic)]=fixtures.page(topic.capitalize(),statement,lang)
                    self.results[(lang,topic)]=[topic.capitalize()]
                    self.accepted(prefix+topic+"?",lang)
                n=len(self.calls)
                path=Path(self.app.sk_file if lang=="sk" else self.app.en_file)
                relationship_batch(SimpleNamespace(),g,lang.upper(),path,lambda:False)
                self.assertTrue(g.find_relation(a,rel,b))
                self.app=self.runtime()
                self.verify(lang,q,{(a,rel,b)})
                self.assertEqual(n,len(self.calls))
