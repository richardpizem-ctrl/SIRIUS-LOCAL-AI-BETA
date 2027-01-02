"""A02: real and synthetic molecular proofs, language and scope safeguards."""
import unittest
from dataclasses import replace
from copy import deepcopy
from unittest.mock import patch
from pathlib import Path
from hashlib import sha256
from test_shared_question_routing import public_graph
import test_envoy_sense_gate as fixture_module
from inspektor_general import molecular_composition as mc
from inspektor_general.explanation_contract import assertion
from runtime5.kg_export_import_5 import KGExportImport5

class MolecularCompositionTests(unittest.TestCase):
    setUp=fixture_module.EnvoySenseGate.setUp
    runtime=fixture_module.EnvoySenseGate.runtime
    api=fixture_module.EnvoySenseGate.api
    ask=fixture_module.EnvoySenseGate.ask
    graph=fixture_module.EnvoySenseGate.graph
    state=fixture_module.EnvoySenseGate.state
    persist=fixture_module.EnvoySenseGate.persist

    def load_public(self):
        for lang,fname in (("sk","autosave_kg.json"),("en","autosave_kg_en.json")):
            fixture=public_graph(fname)
            g=self.graph(lang)
            g.entities.update(fixture.entities);g.relations.extend(fixture.relations)
        self.persist()

    def asserted(self,result,predicate,value):
        self.assertEqual("OK",result["status"],result)
        self.assertEqual("audited",result["audit_trace"]["verdict"],result)
        self.assertEqual("one_molecule",result["audit_trace"]["quantity_basis"],result)
        self.assertEqual(predicate,result["audit_trace"]["claims"][0]["predicate"],result)
        self.assertEqual(value,result["audit_trace"]["claims"][0]["value"],result)
        self.assertTrue(result["evidence"],result)
        return result

    def gap(self,result):
        self.assertNotEqual("audited",result.get("audit_trace",{}).get("verdict"),result)
        self.assertFalse(result.get("audit_trace",{}).get("claims"),result)

    def put(self,lang,name,formula,counts,*,source=True):
        origin={"origin":"Synthetic fixture","source_url":"https://example.invalid/"+name}
        attrs={}
        if formula is not None:attrs["molecular_formula"]={"text":formula,**(origin if source else {})}
        if counts is not None:attrs["documented_atom_counts"]={"text":counts,**(origin if source else {})}
        self.graph(lang).add_entity(name,attrs)

    def test_existing_water_formulations_and_counts(self):
        self.load_public();before=self.state()
        for lang,comps,counts in (
            ("sk",("Z čoho sa skladá voda?","Aké je zloženie vody?","Čo voda obsahuje?",
                   "Čo obsahuje voda?","Z čoho je zložená voda?","Z čoho sa skladá H₂O?",
                   "Čo obsahuje molekula vody?","Aké atómy obsahuje molekula vody?"),
             (("Koľko atómov vodíka má molekula vody?","2 H"),("Koľko atómov kyslíka je v molekule vody?","1 O"),
              ("Koľko atómov má voda?","3"),("Koľko atómov obsahuje jedna molekula vody?","3"),
              ("Koľko atómov uhlíka má molekula vody?","0 C"))),
            ("en",("What does water consist of?","What is the composition of water?","What does water contain?",
                   "What is water composed of?","What is H2O made of?","What atoms are in a water molecule?",
                   "What is a molecule of water made of?"),
             (("How many hydrogen atoms are in a water molecule?","2 H"),("How many oxygen atoms does a molecule of water have?","1 O"),
              ("How many atoms are in one molecule of water?","3"),("How many atoms does H₂O contain?","3"),
              ("How many carbon atoms are in a water molecule?","0 C"))),
        ):
            for q in comps:
                with self.subTest(lang=lang,q=q):
                    result=self.asserted(self.ask(q,lang),"atom_counts_in_molecule","2 H + 1 O")
                    self.assertIn("pubchem.ncbi.nlm.nih.gov/compound/962",result["source_details"])
            for q,v in counts:
                with self.subTest(lang=lang,q=q):
                    result=self.asserted(self.ask(q,lang),"atom_count_per_molecule",v)
                    self.assertIn("pubchem.ncbi.nlm.nih.gov/compound/962",result["source_details"])
                    if " " in v:self.assertIn("iupac.org",result["source_details"])
                    else:
                        self.assertIn("celkový počet atómov" if lang=="sk" else "total atom count",result["source_details"])
                        self.assertEqual("total",result["audit_trace"]["condition"])
                        if lang=="sk":self.assertNotIn(": total",result["source_details"])
        self.assertEqual(before,self.state());self.assertEqual([],self.calls)

    def test_context_prior_topic_restart_and_language(self):
        self.load_public();before=self.state()
        for lang,definition,follow,count,thanks,source,other,wrong in (
            ("sk","Čo je voda?","Z čoho sa skladá?","Koľko atómov vodíka má?","Ďakujem za pomoc","Ukáž zdroj","Čo je energia?","A ľad?"),
            ("en","What is water?","What is it made of?","How many hydrogen atoms are in it?","Thanks for your help","Show source","What is energy?","And ice?"),
        ):
            sess="context-"+lang
            d=self.ask(definition,lang,sess)
            self.assertEqual("audited",d["audit_trace"]["verdict"],d)
            self.asserted(self.ask(follow,lang,sess),"atom_counts_in_molecule","2 H + 1 O")
            # A different language or conversation cannot borrow the subject.
            self.gap(self.ask(count,lang,"other-"+lang))
            self.gap(self.ask(wrong,lang,sess))
            self.ask(definition,lang,sess)
            a=self.asserted(self.ask(count,lang,sess),"atom_count_per_molecule","2 H")
            self.ask(thanks,lang,sess)
            self.assertEqual(a["audit_trace"],self.ask(source,lang,sess)["audit_trace"])
            self.ask(other,lang,sess)
            self.gap(self.ask(count,lang,sess))
        self.assertEqual(before,self.state())
        # The existing loader normalizes old graph metadata in memory on
        # restart; compare the disk hashes separately, then the new state.
        self.app=self.runtime()
        after_restart=self.state()
        self.assertEqual([x[0] for x in before],[x[0] for x in after_restart])
        self.gap(self.ask("How many hydrogen atoms are in it?","en","context-en"))
        self.gap(self.ask("Koľko atómov vodíka má?","sk","context-sk"))
        self.asserted(self.ask("What does water consist of?","en"),"atom_counts_in_molecule","2 H + 1 O")
        self.assertEqual(after_restart,self.state());self.assertEqual([],self.calls)

    def test_language_switch_cannot_reuse_old_molecular_subject(self):
        self.load_public();before=self.state()
        self.ask("Čo je voda?","sk","switch")
        self.asserted(self.ask("Z čoho sa skladá?","sk","switch"),"atom_counts_in_molecule","2 H + 1 O")
        self.ask("What is water?","en","switch")
        self.asserted(self.ask("What is it made of?","en","switch"),"atom_counts_in_molecule","2 H + 1 O")
        self.gap(self.ask("Koľko má atómov?","sk","switch"))
        self.assertEqual(self.ask("Where did you get that?","en","switch")["inspektor"]["intent"],"PROVENANCE")
        self.gap(self.ask("How many atoms does it have?","en","switch"))
        self.ask("What is water?","en","switch")
        self.asserted(self.ask("How many atoms does it have?","en","switch"),"atom_count_per_molecule","3")
        self.assertEqual(before,self.state());self.assertEqual([],self.calls)

    def test_synthetic_molecules_general_no_hardcoding(self):
        for lang,query in (("sk","Ak\u00fd je vzorec objemu kocky?"),("en","What is the volume formula of a cube?")):
            answer=self.ask(query,lang)
            self.assertEqual("GEOMETRY_REFERENCE",answer["inspektor"]["intent"],answer)
            self.assertEqual("audited",answer["audit_trace"]["verdict"],answer)
        for lang,query in (("sk","Ak\u00fd je vzorec vody?"),("en","What is the formula of water?")):
            answer=self.ask(query,lang)
            self.assertEqual("audited",answer["audit_trace"]["verdict"],answer)
            self.assertEqual("STRUCTURED_REFERENCE",answer["inspektor"]["intent"],answer)
        names=("zvlomark","zvbexurk","zvcazint","zvdofrel","zvenpakz","zvfugnis",
               "zvgiltev","zvharnox","zvivodat","zvjeksum","zvkulpez","zvmoxybr")
        for lang in ("sk","en"):
            for i,stem in enumerate(names,1):
                name=stem if lang=="sk" else "en"+stem
                a,b=(i+1,i+2)
                self.put(lang,name,f"C{a}H{b}",f"{a} C + {b} H" if i%2 else None)
        self.persist();before=self.state()
        for lang in ("sk","en"):
            for i,stem in enumerate(names,1):
                name=stem if lang=="sk" else "en"+stem
                a,b=(i+1,i+2)
                comps=f"Z čoho sa skladá {name}?" if lang=="sk" else f"What does {name} consist of?"
                count=f"Koľko atómov vodíka má molekula {name}?" if lang=="sk" else f"How many hydrogen atoms are in a {name} molecule?"
                total=f"Koľko atómov má {name}?" if lang=="sk" else f"How many atoms does {name} have?"
                with self.subTest(lang=lang,name=name):
                    self.asserted(self.ask(comps,lang),"atom_counts_in_molecule",f"{a} C + {b} H")
                    self.asserted(self.ask(count,lang),"atom_count_per_molecule",f"{b} H")
                    self.asserted(self.ask(total,lang),"atom_count_per_molecule",str(a+b))
                    other="en" if lang=="sk" else "sk"
                    wrong=f"How many atoms does {name} have?" if other=="en" else f"Koľko atómov má {name}?"
                    self.gap(self.ask(wrong,other))
        self.app=self.runtime()
        self.assertEqual(before,self.state())
        self.assertEqual([],self.calls)

    def test_ablation_tamper_conflict_provenance(self):
        for lang,name in (("sk","zgrolen"),("en","xgrolen")):
            self.put(lang,name,"N2O3","2 N + 3 O")
            graph=self.graph(lang);lang_upper=lang.upper()
            body=f"Koľko atómov kyslíka má {name}?" if lang=="sk" else f"How many oxygen atoms does {name} have?"
            question=mc.parse(body,lang_upper)
            entity,evidence,problem=mc.snapshot(graph,lang_upper,question,None)
            self.assertIsNone(problem)
            claim=mc.derive(entity,question,evidence)
            self.assertTrue(mc.audit(graph,lang_upper,question,None,evidence,claim,set()))
            for e in evidence:
                self.assertFalse(mc.audit(graph,lang_upper,question,None,tuple(x for x in evidence if x!=e),claim,set()))
                self.assertFalse(mc.audit(graph,lang_upper,question,None,tuple(replace(x,value="wrong") if x==e else x for x in evidence),claim,set()))
                self.assertFalse(mc.audit(graph,lang_upper,question,None,evidence,claim,{assertion(e.language,e.subject,e.predicate,e.value)}))
            self.assertFalse(mc.audit(graph,lang_upper,question,None,evidence,replace(claim,value="99 O"),set()))
            self.assertFalse(mc.audit(graph,lang_upper,question,None,evidence,claim,{assertion(lang_upper,claim.subject,claim.predicate,claim.value)}))
            # The evidence must still exist in the actual active graph.
            node=deepcopy(graph.entities[name])
            for pred in ("molecular_formula","documented_atom_counts"):
                graph.entities[name]=deepcopy(node)
                attrs=graph.entities[name].get("attributes",graph.entities[name])
                attrs.pop(pred)
                if pred=="molecular_formula":
                    self.gap(self.ask(body,lang))
                else:
                    # Formula-only is independently sufficient; the old
                    # certificate containing removed E4 is nevertheless invalid.
                    self.asserted(self.ask(body,lang),"atom_count_per_molecule","3 O")
                self.assertFalse(mc.audit(graph,lang_upper,question,None,evidence,claim,set()))
            graph.entities[name]=deepcopy(node)
            graph.relations.append({"source":name,"relation":"molecular_formula","target":"N3O3","origin":"fixture","source_url":"https://example.invalid/conflict"})
            self.gap(self.ask(body,lang));graph.relations.pop()
            graph.entities[name]=deepcopy(node)
            attrs=graph.entities[name].get("attributes",graph.entities[name])
            attrs["documented_atom_counts"]["text"]="2 N + 4 O"
            self.gap(self.ask(body,lang))
            graph.entities[name]=deepcopy(node)
            attrs=graph.entities[name].get("attributes",graph.entities[name])
            attrs["molecular_formula"].pop("source_url")
            self.gap(self.ask(body,lang))
        self.assertEqual([],self.calls)

    def test_invalid_notation_unknown_and_sample_boundaries(self):
        for lang,queries in (
            ("sk",("Z čoho sa skladá h2o?","Koľko atómov má Co?","Koľko atómov má CO?",
                   "Koľko atómov má pitná voda?","Koľko atómov vibránia má voda?","Koľko atómov má vzduch?")),
            ("en",("What does h2o consist of?","How many atoms does Co have?","How many atoms does CO have?",
                   "How many atoms are in tap water?","How many unobtanium atoms are in water?","How many atoms are in air?")),
        ):
            for q in queries:
                with self.subTest(lang=lang,q=q):self.gap(self.ask(q,lang))
        for bad in ("H2O!","H02O","h2o","H2O.NaCl","Ca(OH)2)","H0","Xx2","Co2+","H99999"):
            self.assertIsNone(mc._formula(bad),bad)
        self.assertEqual({"C":2,"H":4,"O":2},mc._formula("CH3COOH"))
        self.assertEqual({"Ca":1,"O":2,"H":2},mc._formula("Ca(OH)₂"))
        self.assertEqual({"N":2,"H":8,"S":1,"O":4},mc._formula("(NH4)2SO4"))
        self.assertEqual({"K":4,"O":14,"N":2,"S":4},mc._formula("K4(ON(SO3)2)2"))
        self.assertIsNone(mc._documented_counts("2 H + 1 H"))
        self.assertEqual([],self.calls)

    def test_real_formula_only_reference_rows(self):
        self.persist();before=self.state()
        for lang,rows in (
            ("sk",(("oxid uhličitý","CO2","one_molecule","1 C + 2 O","3","nist.gov"),
                   ("metán","CH4","one_molecule","1 C + 4 H","5","nist.gov"),
                   ("kyselina sírová","H2SO4","one_molecule","2 H + 1 S + 4 O","7","nist.gov"),
                   ("hydroxid vápenatý","Ca(OH)₂","formula_unit","1 Ca + 2 O + 2 H","5","pubchem"),
                   ("chlorid sodný","NaCl","formula_unit","1 Na + 1 Cl","2","pubchem"))),
            ("en",(("carbon dioxide","CO2","one_molecule","1 C + 2 O","3","nist.gov"),
                   ("methane","CH4","one_molecule","1 C + 4 H","5","nist.gov"),
                   ("sulfuric acid","H2SO4","one_molecule","2 H + 1 S + 4 O","7","nist.gov"),
                   ("calcium hydroxide","Ca(OH)₂","formula_unit","1 Ca + 2 O + 2 H","5","pubchem"),
                   ("sodium chloride","NaCl","formula_unit","1 Na + 1 Cl","2","pubchem"))),
        ):
            for name,formula,basis,composition,count,domain in rows:
                for term in (name,formula):
                    with self.subTest(lang=lang,term=term):
                        q=f"Z čoho sa skladá {term}?" if lang=="sk" else f"What does {term} consist of?"
                        r=self.ask(q,lang);self.assertEqual("OK",r["status"],r)
                        tr=r["audit_trace"];self.assertEqual("audited",tr["verdict"],r)
                        self.assertEqual(basis,tr["quantity_basis"],r)
                        self.assertEqual(composition,tr["claims"][0]["value"],r)
                        self.assertIn(domain,r["source_details"]);self.assertIn("iupac.org",r["source_details"])
                        q=f"Koľko atómov má {term}?" if lang=="sk" else f"How many atoms does {term} have?"
                        r=self.ask(q,lang);self.assertEqual("OK",r["status"],r)
                        self.assertEqual(count,r["audit_trace"]["claims"][0]["value"],r)
                        self.assertEqual(basis,r["audit_trace"]["quantity_basis"],r)
                q=f"Aký chemický vzorec má {name}?" if lang=="sk" else f"What is the chemical formula of {name}?"
                r=self.ask(q,lang);self.assertEqual("OK",r["status"],r)
                self.assertEqual(formula.translate(mc.NOTATION),r["audit_trace"]["claims"][0]["value"],r)
        for lang,q in (("sk","Koľko atómov má molekula NaCl?"),("en","How many atoms are in a NaCl molecule?")):
            r=self.ask(q,lang);self.assertEqual("PARTIAL",r["status"],r)
            self.assertEqual("formula_unit",r["audit_trace"]["quantity_basis"],r)
            self.assertEqual("requested_molecule_basis_not_verified",r["audit_trace"]["gaps"][0],r)
        r=self.asserted(self.ask("Aké je zloženie oxidu uhličitého?","sk"),"atom_counts_in_molecule","1 C + 2 O")
        self.assertIn("uhlík",r["source_details"])
        self.assertIn("kyslík",r["source_details"])
        self.assertEqual(before,self.state());self.assertEqual([],self.calls)


    def test_name_formula_and_explicit_formula_unit_dialogues(self):
        self.load_public();before=self.state()
        for lang,rows in (
            ("sk",(("Ko\u013eko at\u00f3mov m\u00e1 molekula met\u00e1nu CH\u2084?","met\u00e1n","one_molecule","5"),
                   ("Ko\u013eko at\u00f3mov obsahuje vzorcov\u00e1 jednotka Ca(OH)\u2082?","hydroxid v\u00e1penat\u00fd","formula_unit","5"),
                   ("Ko\u013eko at\u00f3mov m\u00e1 molekula met\u00e1nu (CH4)?","met\u00e1n","one_molecule","5"),
                   ("Ko\u013eko at\u00f3mov je v jednej vzorcovej jednotke NaCl?","chlorid sodn\u00fd","formula_unit","2"),
                   ("Ko\u013eko at\u00f3mov vod\u00edka m\u00e1 molekula met\u00e1nu CH4?","met\u00e1n","one_molecule","4 H"))),
            ("en",(("How many atoms are in a molecule of methane CH4?","methane","one_molecule","5"),
                   ("How many atoms are in one formula unit of Ca(OH)2?","calcium hydroxide","formula_unit","5"),
                   ("How many atoms are in a methane (CH4) molecule?","methane","one_molecule","5"),
                   ("How many atoms does a NaCl formula unit have?","sodium chloride","formula_unit","2"),
                   ("How many hydrogen atoms are in methane CH4 molecules?","methane","one_molecule","4 H"))),
        ):
            for q,name,basis,count in rows:
                with self.subTest(lang=lang,q=q):
                    r=self.ask(q,lang);self.assertEqual("OK",r["status"],r)
                    tr=r["audit_trace"];self.assertEqual("audited",tr["verdict"],r)
                    self.assertEqual(name,tr["claims"][0]["subject"],r)
                    self.assertEqual(count,tr["claims"][0]["value"],r)
                    self.assertEqual(basis,tr["quantity_basis"],r)
                    self.assertIn("iupac.org",r["source_details"])
        for lang,q,gap,basis in (
            ("sk","Ko\u013eko at\u00f3mov obsahuje vzorcov\u00e1 jednotka CH4?",
             "requested_formula_unit_basis_not_verified","one_molecule"),
            ("en","How many atoms are in a formula unit of methane CH4?",
             "requested_formula_unit_basis_not_verified","one_molecule"),
            ("sk","Ko\u013eko at\u00f3mov m\u00e1 molekula Ca(OH)2?",
             "requested_molecule_basis_not_verified","formula_unit"),
            ("en","How many atoms are in a molecule of NaCl?",
             "requested_molecule_basis_not_verified","formula_unit"),
        ):
            r=self.ask(q,lang);self.assertEqual("PARTIAL",r["status"],r)
            self.assertEqual(basis,r["audit_trace"]["quantity_basis"],r)
            self.assertIn(gap,r["audit_trace"]["gaps"])
        for lang,queries in (
            ("sk",("Ko\u013eko at\u00f3mov m\u00e1 molekula met\u00e1nu CO2?",
                   "Ko\u013eko at\u00f3mov m\u00e1 molekula neznamena CH4?",
                   "Ko\u013eko at\u00f3mov m\u00e1 molekula met\u00e1nu ch4?")),
            ("en",("How many atoms are in methane CO2 molecules?",
                   "How many atoms are in invented CH4 molecules?",
                   "How many atoms are in methane ch4 molecules?")),
        ):
            for q in queries:self.gap(self.ask(q,lang))
        self.assertEqual(before,self.state());self.assertEqual([],self.calls)

    def test_synthetic_name_formula_scope_and_ablation(self):
        # Distinct unseen names and formulae, both languages, both bases.
        for lang in ("sk","en"):
            for n in range(2,14):
                name=("zvfor" if lang=="sk" else "enfor")+chr(97+n)
                formula=f"C{n}H{n+1}"
                predicate="molecular_formula" if n%2 else "formula_unit"
                self.graph(lang).add_entity(name,{predicate:{"text":formula,"origin":"Synthetic fixture",
                                                            "source_url":"https://example.invalid/"+name}})
        self.persist();before=self.state()
        for lang in ("sk","en"):
            for n in range(2,14):
                name=("zvfor" if lang=="sk" else "enfor")+chr(97+n)
                formula=f"C{n}H{n+1}"
                other=f"C{n+1}H{n+2}"
                head=("molekula" if n%2 else "vzorcov\u00e1 jednotka") if lang=="sk" else ("molecule of" if n%2 else "formula unit of")
                ask=lambda v: f"Ko\u013eko at\u00f3mov obsahuje {head} {name} {v}?" if lang=="sk" else f"How many atoms are in a {head} {name} {v}?"
                with self.subTest(lang=lang,name=name):
                    for body in (ask(formula),ask("("+formula+")")):
                        r=self.ask(body,lang);self.assertEqual("OK",r["status"],r)
                        self.assertEqual(str(2*n+1),r["audit_trace"]["claims"][0]["value"],r)
                        self.assertEqual("one_molecule" if n%2 else "formula_unit",r["audit_trace"]["quantity_basis"],r)
                    self.gap(self.ask(ask(other),lang))
                    q=mc.parse(ask(formula),lang.upper())
                    g=self.graph(lang)
                    subject,evidence,problem=mc.snapshot(g,lang.upper(),q,None)
                    self.assertIsNone(problem)
                    claim=mc.derive(subject,q,evidence)
                    self.assertTrue(mc.audit(g,lang.upper(),q,None,evidence,claim,set()))
                    saved=deepcopy(g.entities[name]);attrs=g.entities[name].get("attributes",g.entities[name])
                    attrs.pop("molecular_formula" if n%2 else "formula_unit")
                    self.gap(self.ask(ask(formula),lang))
                    self.assertFalse(mc.audit(g,lang.upper(),q,None,evidence,claim,set()))
                    g.entities[name]=saved
        self.assertEqual(before,self.state());self.assertEqual([],self.calls)

    def test_nonmolecular_material_uses_ordinary_auditor_and_no_context(self):
        self.load_public();before=self.state()
        for lang,q,missing in (
            ("sk","Z čoho sa skladá oceľ?","Z čoho sa skladá?"),
            ("en","What is steel made of?","What is it made of?"),
        ):
            r=self.ask(missing,lang,"fresh-"+lang)
            self.gap(r)
            r=self.ask(q,lang)
            self.assertEqual("audited",r["audit_trace"]["verdict"],r)
            self.assertNotIn(r["audit_trace"].get("quantity_basis"),{"one_molecule","formula_unit","written_formula"},r)
        self.assertEqual(before,self.state());self.assertEqual([],self.calls)

    def test_no_incorrect_reverse_or_generic_sample_claim(self):
        self.load_public()
        g=self.graph("sk")
        g.add_relation("nádoba","obsahuje","voda")
        edge=g.find_relation("nádoba","obsahuje","voda")
        edge.update(origin="fixture",source_url="https://example.invalid/container")
        # Voda is nominative; vodu is explicitly the object.
        self.asserted(self.ask("Čo obsahuje voda?","sk"),"atom_counts_in_molecule","2 H + 1 O")
        rev=self.ask("Čo obsahuje vodu?","sk")
        self.assertNotEqual("one_molecule",rev.get("audit_trace",{}).get("quantity_basis"),rev)
        self.assertEqual([],self.calls)
