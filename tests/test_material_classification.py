"""Material class proofs: open-world, overlap, provenance, scope and ablation."""
import json
from copy import deepcopy
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch
import test_element_classification as fixture
from inspektor_general import material_classification as material
from inspektor_general.knowledge_index import KnowledgeIndex
from runtime5.chemistry_reference import _elements

class MaterialClassification(TestCase):
    setUp=fixture.ElementClassification.setUp
    ask=fixture.ElementClassification.ask
    def question(self,lang,name,i):
        category=material._CLASSES[lang][i]
        return f"Je {name} {category}?" if lang=="SK" else f"Is {name} a{'n' if category[0] in 'aeiou' else ''} {category}?"
    def verdict(self,lang,q,expected):
        result=self.ask(q,lang);trace=result.get("audit_trace",{})
        if expected is None:
            self.assertTrue(result["knowledge_gap"],(q,result))
            self.assertFalse(trace.get("claims"),(q,result))
        else:
            self.assertFalse(result["knowledge_gap"],(q,result))
            self.assertEqual("audited",trace["verdict"],(q,result))
            if result["inspektor"]["intent"]=="ELEMENT_CLASSIFICATION_CHECK":
                self.assertTrue(expected,(q,result))
            else:
                self.assertEqual("supported" if expected else "contradicted",result["claim_verdict"],(q,result))
            self.assertTrue(trace["claims"] and trace["evidence"],(q,result))
            for e in trace["evidence"]:self.assertTrue(e["provenance"].get("source_url"))
        return result
    def test_known_material_cross_matrix(self):
        for lang,names in (("SK",("oce\u013e","voda","vzduch","oxid uho\u013enat\u00fd","kobalt")),
                           ("EN",("steel","water","air","carbon monoxide","cobalt"))):
            for name,expected in zip(names,[(False,False,True,True),(False,True,False,False),
                    (False,False,True,None),(False,True,False,False),(True,False,False,False)]):
                for i,v in enumerate(expected):
                    with self.subTest(lang=lang,name=name,i=i):self.verdict(lang,self.question(lang,name,i),v)
    def test_all_118_elements_cross_classes(self):
        for row in _elements().values():
            for lang,name in (("SK",row["nazov"]),("EN",row["name_en"])):
                for i in (1,2,3):
                    with self.subTest(lang=lang,name=name,i=i):self.verdict(lang,self.question(lang,name,i),False)
    def test_formula_case_and_subscripts(self):
        for lang in ("SK","EN"):
            for name,expected in (("H2O",(False,True)),("H\u2082O",(False,True)),("CO",(False,True)),("Co",(True,False))):
                for i,v in enumerate(expected):
                    r=self.verdict(lang,self.question(lang,name,i),v)
                    self.assertIn("name_evidence",r["audit_trace"])
    def test_fictitious_classes_ablation_and_conflict(self):
        src={"origin":"Synthetic fixture","title":"Synthetic fixture only","source_url":"https://example.invalid/material"}
        for lang,graph in (("SK",self.app.kg_sk),("EN",self.app.kg_en)):
            classes=material._CLASSES[lang]
            for i in range(12):
                name=f"talvorn{chr(97+i)}lan"
                graph.entities[name]={}
                edge={"source":name,"relation":"is_a","target":classes[i%4],**src}
                graph.relations.append(edge)
                expected=((True,False,False,False),(False,True,False,False),
                          (False,False,True,None),(False,False,True,True))[i%4]
                for n,v in enumerate(expected):self.verdict(lang,self.question(lang,name,n),v)
                graph.relations.remove(edge)
                for n in range(4):self.verdict(lang,self.question(lang,name,n),None)
                graph.relations.append(edge)
                conflicting={"source":name,"relation":"is_a","target":classes[2 if i%4 in (0,1) else 0],**src}
                graph.relations.append(conflicting)
                for n in range(4):
                    result=self.verdict(lang,self.question(lang,name,n),None)
                    self.assertEqual("contradictory_evidence",result["audit_trace"]["gaps"][0])
                graph.relations.remove(conflicting);graph.relations.remove(edge)
            name="notoriousunknown"
            for n in range(4):self.verdict(lang,self.question(lang,name,n),None)
    def test_material_field_source_and_ablation(self):
        for lang,graph in (("SK",self.app.kg_sk),("EN",self.app.kg_en)):
            name="relvanium";classes=material._CLASSES[lang]
            field={"text":classes[3],"origin":"Synthetic fixture","title":"Synthetic fixture only","source_url":"https://example.invalid/material"}
            graph.entities[name]={"comparison_material_kind":field}
            self.verdict(lang,self.question(lang,name,0),False)
            self.verdict(lang,self.question(lang,name,2),True)
            field["status"]="pending"
            self.verdict(lang,self.question(lang,name,0),None)
            field.pop("status");field["verification_status"]="user_asserted"
            self.verdict(lang,self.question(lang,name,0),None)
            field.pop("verification_status");field.pop("source_url")
            self.verdict(lang,self.question(lang,name,0),None)
    def test_steel_ablation_and_no_alloy_mixture_disjointness(self):
        original=material.material_index
        for lang,name in (("SK","oce\u013e"),("EN","steel")):
            def without_steel(graph,language):
                index,classes=original(graph,language)
                rows=[r for r in index.records if not (r.layer=="material_kind" and r.subject==index.resolve(name))]
                return KnowledgeIndex(language,rows,index._aliases),classes
            with patch.object(material,"material_index",side_effect=without_steel):
                self.verdict(lang,self.question(lang,name,0),None)
            def without_hierarchy(graph,language):
                index,classes=original(graph,language)
                rows=[r for r in index.records if not (r.layer=="material_reference" and r.subject==classes[3] and r.value==classes[2])]
                return KnowledgeIndex(language,rows,index._aliases),classes
            with patch.object(material,"material_index",side_effect=without_hierarchy):
                self.verdict(lang,self.question(lang,name,2),None)
    def test_language_scope_and_no_mutation(self):
        a,b=self.app.kg_sk,self.app.kg_en
        a.entities["zaltorium"]={}
        a.relations.append({"source":"zaltorium","relation":"is_a","target":material._CLASSES["SK"][3],
                            "origin":"fixture","title":"fixture","source_url":"https://example.invalid/material"})
        before=deepcopy((a.entities,a.relations,b.entities,b.relations))
        self.verdict("SK",self.question("SK","zaltorium",0),False)
        self.verdict("EN",self.question("EN","zaltorium",0),None)
        self.assertEqual(before,(a.entities,a.relations,b.entities,b.relations))
        self.assertFalse(list(self.root.iterdir()))

    def test_explicit_polarity_source_panel_and_independent_veto(self):
        from inspektor_general.unified_audit import verify, registries
        from inspektor_general.unified_proof import analyze
        for lang,graph,name in (("SK",self.app.kg_sk,"oce\u013e"),("EN",self.app.kg_en,"steel")):
            index,classes=material.material_index(graph,lang)
            entity=index.resolve(name)
            proofs=analyze(index,entity,"is_a",classes[0]);self.assertTrue(proofs)
            proof=next(p for p in proofs if p.negative)
            denials,quarantine=registries(graph)
            self.assertEqual("audited",verify(index,proof,denials,quarantine))
            altered=replace(proof.premises[0],value="forged target")
            self.assertEqual("missing_or_changed_premise",verify(index,replace(proof,premises=(altered,*proof.premises[1:])),denials,quarantine))
            result=self.verdict(lang,self.question(lang,name,0),False)
            self.assertEqual("not_is_a",result["audit_trace"]["claims"][0]["predicate"])
            self.assertIn("is not a" if lang=="EN" else "nepatr\u00ed do skupiny",result["source_details"])
            q=("Is steel not a chemical element?" if lang=="EN" else "Nie je oce\u013e chemick\u00fd prvok?")
            self.verdict(lang,q,True)
            p=self.root/"anti_graph.json"
            p.write_text(json.dumps({"schema":"sirius.answer-denials.v1","denied":[{"language":lang,"subject":entity,"predicate":"taxonomy","value":classes[3]}]}),encoding="utf-8")
            result=self.verdict(lang,self.question(lang,name,0),None)
            self.assertEqual("denied_by_anti_graph",result["audit_trace"]["gaps"][0]);p.unlink()
