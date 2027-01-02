"""A06: measurement and purpose remain sourced, directed and language-scoped."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from inspektor_general import InspectorGeneral
from inspektor_general.measurement_purpose import View, verify
from inspektor_general.question_answering import parse_input_question
from inspektor_general.explanation_contract import assertion
import test_shared_definition_context as fixtures

SRC=fixtures.SRC

class MeasurementPurposeTests(TestCase):
    setUp=fixtures.SharedDefinitionContextTests.setUp
    ask=fixtures.SharedDefinitionContextTests.ask
    def entity(self,lang,name,attrs=None):self.g[lang].entities[name]={'attributes':attrs or {}}
    def edge(self,lang,a,p,b,**metadata):
        self.entity(lang,a,self.g[lang].entities.get(a,{}).get('attributes',{}));self.entity(lang,b,self.g[lang].entities.get(b,{}).get('attributes',{}))
        row={'source':a,'relation':p,'target':b,**SRC,**metadata};self.g[lang].relations.append(row);return row
    def claim(self,lang,q,subject,quantity,rule):
        r=self.ask(lang,q);self.assertEqual('OK',r['status'],r);t=r['audit_trace'];self.assertEqual('audited',t['verdict'],r)
        self.assertIn((subject,quantity,rule),[(c['subject'],c['value'],c['rule_id']) for c in t['claims']],r)
        self.assertEqual({e['evidence_id'] for e in t['evidence']},{p for c in t['claims'] for p in c['evidence_ids']});return t
    def gap(self,lang,q):
        r=self.ask(lang,q);self.assertTrue(r.get('knowledge_gap') or r['status']=='NEEDS_CLARIFICATION',r);self.assertNotEqual('audited',(r.get('audit_trace') or {}).get('verdict'),r);return r
    def definitions(self,lang):
        if lang=='SK':subject='teplomer';quantity='teplota';body='Teplomer je zariadenie slúžiace na meranie teploty. Ďalšia veta opisuje konštrukciu.'
        else:subject='thermometer';quantity='temperature';body='A thermometer is a device used to measure temperature. Another sentence describes construction.'
        self.entity(lang,subject,{'zhrnutie':body,'zhrnutie_provenance':{**SRC,'article_title':subject}});self.entity(lang,quantity);return subject,quantity,body
    def test_sourced_definition_both_directions_and_purpose(self):
        for l,queries in [('SK',('Čo meria teplomer?','Na čo sa používa teplomer?','Čím sa meria teplota?')),('EN',('What does a thermometer measure?','What is a thermometer used for?','What measures temperature?'))]:
            a,b,body=self.definitions(l);before=deepcopy((self.g[l].entities,self.g[l].relations))
            for q in queries:
                t=self.claim(l,q,a,b,'measurement_definition');self.assertEqual(body,t['evidence'][0]['text']);self.assertEqual(SRC['source_url'],t['evidence'][0]['provenance']['source_url'])
            purpose=self.ask(l,queries[1])
            self.assertIn("slúži na meranie teploty." if l=="SK" else "used to measure temperature.",purpose["message"])
            self.assertEqual(before,(self.g[l].entities,self.g[l].relations))
    def test_context_source_and_language_reset(self):
        for l,qs in [('SK',('Čo je teplomer?','Čo meria?','Na čo sa používa?','Odkiaľ to máš?')),('EN',('What is a thermometer?','What does it measure?','What is it used for?','Where did you get that?'))]:
            a,b,_=self.definitions(l);r=self.ask(l,qs[0]);self.assertEqual('OK',r['status'],r)
            self.claim(l,qs[1],a,b,'measurement_definition');t=self.claim(l,qs[2],a,b,'measurement_definition');r=self.ask(l,qs[3]);self.assertIn(SRC['source_url'],r['message'])
            self.app=InspectorGeneral(self.app.runtime);self.gap(l,qs[1])
    def test_unseen_synthetic_instruments_and_plural_forms(self):
        for l in ('SK','EN'):
            quantity='veličina' if l=='SK' else 'quantity'
            for suffix in 'abcdefghijkl':
                subject='novomer'+suffix;self.entity(l,quantity)
                self.edge(l,subject,'meria' if l=='SK' else 'measures',quantity)
                q=f'Čo meria {subject}?' if l=='SK' else f'What do {subject}s measure?';self.claim(l,q,subject,quantity,'measurement_relation')
            q='Čím sa meria veličina?' if l=='SK' else 'What measures quantity?';r=self.ask(l,q);self.assertEqual('OK',r['status'],r);self.assertEqual(12,len(r['audit_trace']['claims']),r)
    def test_direct_precedence_uses_is_not_purpose_and_negation(self):
        for l in ('SK','EN'):
            a,b,_=self.definitions(l);other='tlak' if l=='SK' else 'pressure';self.edge(l,a,'uses' if l=='EN' else 'používa',other)
            q='Čo meria teplomer?' if l=='SK' else 'What does a thermometer measure?';self.claim(l,q,a,b,'measurement_definition')
            edge=self.edge(l,a,'measures',other);self.claim(l,q,a,other,'measurement_relation')
            self.edge(l,a,'measures',other,negative=True);self.gap(l,q)
            self.g[l].relations.clear();self.g[l].entities[a]['attributes']['zhrnutie_provenance'].pop('source_url');self.gap(l,q)
    def test_negative_incomplete_definition_and_wrong_article(self):
        for l in ('SK','EN'):
            a,b,_=self.definitions(l);q='Čo meria teplomer?' if l=='SK' else 'What does a thermometer measure?'
            attrs=self.g[l].entities[a]['attributes'];attrs['zhrnutie']='Teplomer sa nepoužíva na meranie teploty.' if l=='SK' else 'A thermometer is not a device used to measure temperature.';self.gap(l,q)
            attrs['zhrnutie']='Nesúvisiaca vec. Teplomer je zariadenie na meranie teploty.' if l=='SK' else 'An unrelated note. A thermometer is a device used to measure temperature.';self.gap(l,q)
            self.definitions(l);self.g[l].entities[a]['attributes']['zhrnutie_provenance']['article_title']='wrong thing';self.gap(l,q)
    def test_scope_and_two_step_inheritance_ablation_and_override(self):
        for l in ('SK','EN'):
            a='podtyp' if l=='SK' else 'subtype';middle='stredomer' if l=='SK' else 'midgauge';parent='zakladomer' if l=='SK' else 'basegauge';v='teplota' if l=='SK' else 'temperature';q=f'Čo meria {a}?' if l=='SK' else f'What does {a} measure?';
            self.edge(l,a,'is_a',middle);self.edge(l,middle,'is_a',parent);self.edge(l,parent,'measures',v);self.gap(l,q)
            statement=f'Všetky podtypy {parent} merajú {v}.' if l=='SK' else f'All subtypes of {parent} measure {v}.'
            scope=self.edge(l,parent,'measurement_scope_all_subtypes',v,evidence=statement)
            t=self.claim(l,q,a,v,'measurement_inherited');self.assertEqual(4,len(t['evidence']))
            scope['evidence']='Some only';self.gap(l,q);scope['evidence']=statement
            self.g[l].relations[1].pop('source_url');self.gap(l,q);self.g[l].relations[1]['source_url']=SRC['source_url']
            self.edge(l,a,'measures','tlak' if l=='SK' else 'pressure');self.claim(l,q,a,'tlak' if l=='SK' else 'pressure','measurement_relation')
    def test_proof_tamper_removal_and_cross_language(self):
        a,b,_=self.definitions('EN');view=View(self.g['EN'],'EN');p=view.propose(a)[0];self.assertEqual('audited',verify(view,p,set(),()))
        self.assertNotEqual('audited',verify(view,replace(p,quantity='water'),set(),()))
        self.assertNotEqual('audited',verify(view,p,{assertion('EN',a,'measures',b)},()))
        self.assertNotEqual('audited',verify(View(self.g['SK'],'SK'),p,set(),()))
        self.g['EN'].entities[a]['attributes']['zhrnutie_provenance'].pop('source_url');self.assertNotEqual('audited',verify(View(self.g['EN'],'EN'),p,set(),()))
    def test_purpose_edge_measurement_not_material(self):
        for l in ('SK','EN'):
            a='dolomer' if l=='SK' else 'novagauge';v='teplota' if l=='SK' else 'temperature';self.entity(l,v)
            self.edge(l,a,'slúži na' if l=='SK' else 'used for','meranie teploty' if l=='SK' else 'measuring temperature')
            q=f'Čo meria {a}?' if l=='SK' else f'What does {a} measure?';self.claim(l,q,a,v,'measurement_purpose')
    def test_unknown_and_dimension_collision(self):
        for l,q,dim in [('SK','Čo merajú hodiny?','Koľko meria teplomer?'),('EN','What does a barometer measure?','How tall is a thermometer?')]:
            self.gap(l,q);p,_=parse_input_question(dim,l);self.assertTrue(not p or p['aspect'] not in {'measures','measured_by'},p)
        self.assertEqual([],self.legacy)

    def test_comparison_from_context_and_followup_new_subject(self):
        for l in ('SK','EN'):
            a,b,_=self.definitions(l);other='novomer' if l=='SK' else 'novagauge';self.edge(l,other,'measures',b)
            q=f'Čo meria {a}?' if l=='SK' else f'What does {a} measure?';self.claim(l,q,a,b,'measurement_definition')
            q=f'A {other}?' if l=='SK' else f'And {other}?';self.claim(l,q,other,b,'measurement_relation')
            r=self.ask(l,'Porovnaj ich.' if l=='SK' else 'Compare them.');self.assertEqual('OK',r['status'],r);self.assertEqual({a,other},set(r['comparison_terms']),r);self.assertTrue(all(x['audit_trace']['verdict']=='audited' for x in r['comparison_audit']),r)
            r=self.ask(l,'Čo majú spoločné?' if l=='SK' else 'What do they have in common?');self.assertEqual('OK',r['status'],r);self.assertIn(b,r['message']);self.assertTrue(all(x['audit_trace']['verdict']=='audited' for x in r['comparison_audit']))

    def test_conditional_scope_and_intermediate_override(self):
        for l in ('SK','EN'):
            a='novomer';mid='stredomer';parent='zakladomer';value='teplota' if l=='SK' else 'temperature';q='Čo meria novomer?' if l=='SK' else 'What does novomer measure?'
            self.edge(l,a,'is_a',mid);self.edge(l,mid,'is_a',parent);edge=self.edge(l,parent,'measures',value,scope='some variants');stmt=f'Všetky podtypy {parent} merajú {value}.' if l=='SK' else f'All subtypes of {parent} measure {value}.';self.edge(l,parent,'measurement_scope_all_subtypes',value,evidence=stmt);self.gap(l,q)
            edge.pop('scope');self.claim(l,q,a,value,'measurement_inherited');self.edge(l,mid,'measures','tlak' if l=='SK' else 'pressure');self.gap(l,q)
