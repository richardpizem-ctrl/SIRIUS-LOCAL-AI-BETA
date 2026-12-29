"""Point 1: generic evidence inventory, no authored answers per query."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from inspektor_general.knowledge_index import build,aspect_view
from inspektor_general import classification_pack,geometry_reference,comparison_profiles,documented_names
from runtime5 import chemistry_reference

SRC={'origin':'fixture only','title':'Fixture only','source_url':'https://example.invalid/fixture'}

def graph(entities=None,relations=None):return SimpleNamespace(entities=entities or {},relations=relations or [])

class KnowledgeIndexTests(TestCase):
    def setUp(self):
        net=patch('socket.socket.connect',side_effect=AssertionError('network forbidden'))
        net.start();self.addCleanup(net.stop)

    def test_all_reference_layers_and_names(self):
        for lang in ('SK','EN'):
            index=build(graph(),lang)
            layers={r.layer for r in index.records}
            self.assertEqual(layers,{'chemistry','geometry','classification','comparison','aspects','documented_names','material_presence','structured','earth','quantifier_reference','molecular_reference'})
            nodes,_,_,_,_=classification_pack._load()
            for names in nodes.values():
                for name in names[lang]:
                    with self.subTest(lang=lang,name=name):self.assertEqual(index.resolve(name),names[lang][0])
            nodes,_,_,_=geometry_reference.load()
            for names in nodes.values():
                for name in names[lang]:
                    with self.subTest(lang=lang,name=name):self.assertEqual(index.resolve(name),names[lang][0])
            for name in comparison_profiles._PROFILES[lang]:
                with self.subTest(lang=lang,name=name):self.assertTrue(any(r.layer=='comparison' for r in index.for_topic(name,traceable_only=True)))

    def test_all_elements_and_provenance(self):
        for lang in ('SK','EN'):
            index=build(graph(),lang)
            for row in chemistry_reference._elements().values():
                name=row['nazov' if lang=='SK' else 'name_en'].lower()
                values={r.predicate:r.value for r in index.for_topic(name,traceable_only=True) if r.layer=='chemistry'}
                with self.subTest(lang=lang,name=name):
                    self.assertEqual(values['symbol'],row['znacka']);self.assertEqual(values['atomic_number'],row['protonove_cislo'])
                    self.assertEqual(values['is_a'],'chemický prvok' if lang=='SK' else 'chemical element')
            self.assertIsNone(index.resolve('CO'));self.assertIsNone(index.resolve('Co'))

    def test_heldout_nodes_readonly_and_next_snapshot(self):
        for lang in ('SK','EN'):
            parent='cicavce' if lang=='SK' else 'mammals'
            entities={parent:{}}
            rows=[]
            for i in range(120):
                label=f'novy pojem alfa {i}' if lang=='SK' else f'novel topic beta {i}'
                entities[label]={'definition':{'text':f'fixture {i}',**SRC}}
                rows.append(dict(source=label,relation='is_a',target=parent,**SRC))
            g=graph(entities,rows);before=deepcopy((g.entities,g.relations));index=build(g,lang)
            for row in rows:
                with self.subTest(lang=lang,name=row['source']):
                    facts=index.for_topic(row['source'],traceable_only=True)
                    self.assertEqual({r.predicate for r in facts},{'definition','is_a'})
                    self.assertTrue(all(r.language==lang for r in facts))
            self.assertEqual(len([r for r in index.for_topic(parent,incoming=True) if r.layer=='kg']),120)
            self.assertEqual((g.entities,g.relations),before)
            g.entities['post snapshot']={'definition':{'text':'new',**SRC}}
            self.assertIsNone(index.resolve('post snapshot'));self.assertEqual(build(g,lang).resolve('post snapshot'),'post snapshot')

    def test_conflicting_names_alias_scope_and_untrusted_edges(self):
        g=graph({'ocel':{'nazov':'Oceľ'},'dóm':{},'dom':{},'alfa':{},'beta':{},'fake alias':{'type':'alias'}},[
            dict(source='alfa',relation='is_a',target='beta',status='pending',**SRC),
            dict(source='alfa',relation='part_of',target='beta',origin='fixture',source_url='http://example.invalid/a'),
            dict(source='alfa',relation='is_a',target='beta',negated=True,**SRC),
            dict(source='fake alias',relation='alias',target='alfa')])
        idx=build(g,'SK');self.assertEqual(idx.resolve('oceľ'),'ocel');self.assertTrue(any(r.layer=='aspects' for r in idx.for_topic('oceľ')))
        self.assertIsNone(idx.resolve('dom'));self.assertIsNone(idx.resolve('fake alias'))
        self.assertTrue(any(r.negative for r in idx.for_topic('alfa')))
        self.assertFalse(any(r.predicate=='part_of' for r in idx.for_topic('alfa',traceable_only=True)))
        self.assertEqual(len([r for r in idx.for_topic('alfa') if r.predicate=='is_a']),1)
        aliases=[r for r in idx.records if r.layer=='documented_names'];self.assertTrue(aliases)
        self.assertTrue(all(r.scope and r.kind=='alias' for r in aliases))
        self.assertIsNone(idx.resolve('H2O'))
        self.assertEqual(idx.documented_name('H2O',('what','definition')).canonical,'voda')
        self.assertIsNone(idx.documented_name('H2O',('what','use')))
        self.assertEqual(idx.documented_name('Co',('what','definition')).canonical,'kobalt')
        self.assertIsNone(idx.documented_name('CO',('what','use')))

    def test_aspect_view_compatible_and_data_retained(self):
        g=graph({'voda':{'attributes':{'definition':'local fixture'}}});before=deepcopy(g.entities)
        after=aspect_view(g,'SK',include_counts=True,include_causes=True)
        self.assertEqual(after['voda']['attributes']['definition'],'local fixture');self.assertEqual(g.entities,before)
