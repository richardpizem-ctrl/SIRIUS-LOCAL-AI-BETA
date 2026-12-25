"""Proof search on deliberately unseen entity names and relations."""
from unittest import TestCase
from collections import defaultdict
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch
from inspektor_general.knowledge_index import build,KnowledgeIndex,Record
from inspektor_general.unified_proof import analyze,query

SRC={'origin':'fixture only','title':'Synthetic fixture','source_url':'https://example.invalid/proof'}

def graph(labels,edges):
    return SimpleNamespace(entities={x:{'attributes':{'nazov':x}} for x in labels},relations=edges)

def edge(a,p,b,**extra):
    return {'source':a,'relation':p,'target':b,**SRC,**extra}

class UnifiedProofTests(TestCase):
    def setUp(self):
        net=patch('socket.socket.connect',side_effect=AssertionError('network forbidden'));net.start();self.addCleanup(net.stop)

    def test_240_unseen_chains_directions_ablation_and_disjoint(self):
        for lang in ('SK','EN'):
            for k in range(120):
                a,b,c,d,e=[f'fixture {k} {x}' for x in ('alpha','beta','gamma','delta','epsilon')]
                rows=[edge(a,'is_a',b),edge(b,'is_a',c),edge(c,'is_a',d),edge(d,'disjoint_with',e)]
                g=graph((a,b,c,d,e),rows);before=deepcopy(g)
                idx=build(g,lang)
                proofs=analyze(idx,a,'is_a',d);self.assertEqual(len(proofs),1)
                self.assertEqual(len(proofs[0].premises),3)
                self.assertFalse(proofs[0].negative)
                self.assertEqual(analyze(idx,d,'is_a',a),())
                self.assertTrue(any(p.negative and p.rule=='disjoint_classes' for p in analyze(idx,a,'is_a',e)))
                self.assertEqual(analyze(idx,b,'is_a',a),())
                for remove in range(3):
                    self.assertFalse(analyze(build(graph((a,b,c,d,e),rows[:remove]+rows[remove+1:]),lang),a,'is_a',d))
                self.assertEqual(g,before)

    def test_240_new_part_mixture_shape_and_conflict_cases(self):
        for lang in ('SK','EN'):
            for k in range(120):
                a,b,c,d=[f'material {k} {x}' for x in ('alpha','beta','gamma','delta')]
                rows=[edge(a,'component_of_mixture',b),edge(b,'mixture_present_in',c),edge(d,'approximate_shape',a)]
                g=graph((a,b,c,d),rows);idx=build(g,lang)
                self.assertTrue(any(p.rule=='mixture_presence' for p in analyze(idx,a,'present_in',c)))
                self.assertTrue(any(p.rule=='inverse_part' for p in analyze(idx,b,'contains',a)))
                self.assertFalse(analyze(idx,a,'contains',b))
                self.assertFalse(analyze(idx,d,'is_a',a))
                self.assertTrue(analyze(idx,d,'approximate_shape',a))
                self.assertFalse(analyze(build(graph((a,b,c,d),rows[:1]),lang),a,'present_in',c))
                g.relations += [edge(a,'present_in',c,negative=True)]
                both=analyze(build(g,lang),a,'present_in',c)
                self.assertEqual({p.negative for p in both},{False,True})

    def test_reference_cross_layer_and_closed_world_boundary(self):
        for lang in ('SK','EN'):
            i=build(graph((),[]),lang)
            if lang=='SK':
                a,b,c,d,water,ice='kocka','geometrické teleso','štvorec','chemický prvok','voda','ľad'
                mixture,air,atmos='kyslík','suchý vzduch','zemská atmosféra'
            else:
                a,b,c,d,water,ice='cube','geometric solid','square','chemical element','water','ice'
                mixture,air,atmos='oxygen','dry air',"earth's atmosphere"
            self.assertTrue(any(not x.negative for x in analyze(i,a,'is_a',b)))
            self.assertTrue(any(x.negative for x in analyze(i,a,'is_a',c)))
            self.assertFalse(analyze(i,a,'is_a',d))
            self.assertTrue(any(x.rule=='mixture_presence' for x in analyze(i,mixture,'present_in',atmos)))
            self.assertTrue(any(x.rule=='inverse_part' for x in analyze(i,air,'contains',mixture)))
            self.assertTrue(any(x.rule=='documented_phase' for x in analyze(i,ice,'phase_of',water)))
            self.assertFalse(analyze(i,ice,'is_a',water))

    def test_ambiguous_names_unsourced_records_and_bounded_cycles(self):
        for lang in ('SK','EN'):
            rows=[edge('alpha','is_a','beta'),edge('beta','is_a','gamma'),edge('gamma','is_a','alpha')]
            g=graph(('alpha','beta','gamma'),rows);self.assertFalse(analyze(build(g,lang),'alpha','is_a','alpha'))
            g.entities['álpha']={};self.assertFalse(analyze(build(g,lang),'alpha','is_a','gamma'))
            g=graph(('alpha','beta','gamma'),[{'source':'alpha','relation':'is_a','target':'beta'},edge('beta','is_a','gamma')])
            self.assertFalse(analyze(build(g,lang),'alpha','is_a','gamma'))
            g=graph(('alpha','beta','gamma'),[edge('alpha','is_a','beta',status='pending'),edge('beta','is_a','gamma')])
            self.assertFalse(analyze(build(g,lang),'alpha','is_a','gamma'))
            labels=[f'fixture chain {k}' for k in range(8)]
            g=graph(labels,[edge(a,'is_a',b) for a,b in zip(labels,labels[1:])])
            self.assertFalse(analyze(build(g,lang),labels[0],'is_a',labels[-1]))

    def test_generic_natural_language_pair_selection(self):
        for lang in ('SK','EN'):
            for k in range(60):
                a=f'fixture {k} alpha';b=f'fixture {k} beta'
                idx=build(graph((a,b),[edge(a,'is_a',b)]),lang)
                text=f'Patrí {a} medzi {b}?' if lang=='SK' else f'Is {a} a type of {b}?'
                self.assertEqual(query(idx,text),(a,'is_a',b,False,False))
                text=f'Obsahuje {a} {b}?' if lang=='SK' else f'Does {a} contain {b}?'
                self.assertEqual(query(idx,text),(a,'contains',b,False,False))
                self.assertIsNone(query(idx,text.replace(b,'unknownfixture')))

    def test_generic_query_never_casefolds_short_notation(self):
        for lang,text in (('SK','Je CO chemický prvok?'),('EN','Is CO a chemical element?')):
            idx=build(graph(('co',),[]),lang)
            self.assertIsNone(query(idx,text))
