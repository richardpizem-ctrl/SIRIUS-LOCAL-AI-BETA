"""Offline BETA acceptance for extending WHAT/HOW/WHY beyond formation."""
from copy import deepcopy
from types import SimpleNamespace
import socket
import unittest
from unittest.mock import patch

from inspektor_general import InspectorGeneral
from inspektor_general.question_answering import answer_question, parse_question


class OperationTests(unittest.TestCase):
    def setUp(self):
        def legacy(_):
            self.fail("Grounded operation questions must not trigger the legacy dispatcher")
        self.sk = SimpleNamespace(entities={}, relations=[])
        self.en = SimpleNamespace(entities={}, relations=[])
        self.runtime = SimpleNamespace(kg_sk=self.sk, kg_en=self.en, _process_legacy=legacy)
        self.inspector = InspectorGeneral(self.runtime)
        network = patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden'))
        network.start()
        self.addCleanup(network.stop)

    def ask(self, query, lang='SK', session='test', channel='chat'):
        return self.inspector.process({'input': query, 'language': lang,
                                       'session_id': session, 'channel': channel})

    def test_slovak_verb_first_operation(self):
        self.assertEqual(parse_question('Ako funguje čerpadlo?', 'SK'),
                         {'topic': 'cerpadlo', 'kind': 'how', 'aspect': 'operation'})

    def test_slovak_entity_first_operation(self):
        self.assertEqual(parse_question('Prečo fotosyntéza funguje?', 'SK'),
                         {'topic': 'fotosynteza', 'kind': 'why', 'aspect': 'operation'})

    def test_english_plural_operation(self):
        self.assertEqual(parse_question('How do centrifugal pumps operate?', 'EN'),
                         {'topic': 'centrifugal pumps', 'kind': 'how', 'aspect': 'operation'})

    def test_english_operating_principle_not_definition(self):
        self.assertEqual(parse_question('What is the operating principle of a centrifugal pump?', 'EN'),
                         {'topic': 'a centrifugal pump', 'kind': 'how', 'aspect': 'operation'})

    def test_slovak_inflected_operating_principle_uses_alias(self):
        r = self.ask('Aký je princíp fungovania odstredivého čerpadla?')
        self.assertEqual(r['entity'], 'odstredivé čerpadlo')
        self.assertEqual(r['evidence'][0]['attribute'], 'operation_mechanism')

    def test_procedure_is_not_operation(self):
        self.assertIsNone(parse_question('How to install a pump?', 'EN'))
        self.assertIsNone(parse_question('Ako opraviť čerpadlo?', 'SK'))

    def test_photo_definition_mechanism_cause_and_products_bilingual(self):
        cases = {
            'SK': [('Čo je fotosyntéza?', 'definition_brief'), ('Ako funguje fotosyntéza?', 'operation_mechanism'),
                   ('Prečo fotosyntéza funguje?', 'operation_causes'), ('Čo vytvára fotosyntéza?', 'products')],
            'EN': [('What is photosynthesis?', 'definition_brief'), ('How does photosynthesis work?', 'operation_mechanism'),
                   ('Why does photosynthesis work?', 'operation_causes'), ('What does photosynthesis produce?', 'products')],
        }
        for lang, rows in cases.items():
            texts = set()
            for query, attribute in rows:
                with self.subTest(query=query):
                    r = self.ask(query, lang)
                    self.assertFalse(r['knowledge_gap'])
                    self.assertEqual([x['attribute'] for x in r['evidence']], [attribute])
                    self.assertIn('monash.edu', r['message'])
                    texts.add(r['evidence'][0]['text'])
            self.assertEqual(len(texts), 4)

    def test_pump_definition_mechanism_cause_bilingual(self):
        cases = {
            'SK': ['Čo je odstredivé čerpadlo?', 'Ako fungujú odstredivé čerpadlá?', 'Prečo funguje odstredivé čerpadlo?'],
            'EN': ['What is a centrifugal pump?', 'How do centrifugal pumps work?', 'Why does a centrifugal pump function?'],
        }
        for lang, rows in cases.items():
            texts = set()
            for query, attr in zip(rows, ['definition_brief', 'operation_mechanism', 'operation_causes']):
                with self.subTest(query=query):
                    r = self.ask(query, lang)
                    self.assertFalse(r['knowledge_gap'])
                    self.assertEqual([x['attribute'] for x in r['evidence']], [attr])
                    self.assertIn('energy.gov', r['message'])
                    texts.add(r['evidence'][0]['text'])
            self.assertEqual(len(texts), 3)

    def test_named_definition_then_contextual_mechanism(self):
        for lang, q, follow, name in [('SK','Čo je fotosyntéza?', 'A ako to funguje?', 'fotosyntéza'),
                                      ('EN','What is a centrifugal pump?', 'And how does it work?', 'centrifugal pump')]:
            with self.subTest(lang=lang):
                self.ask(q, lang)
                r = self.ask(follow, lang)
                self.assertEqual(r['entity'], name)
                self.assertEqual(r['inspektor']['intent'], 'CONTEXT_FOLLOWUP')
                self.assertEqual(r['evidence'][0]['attribute'], 'operation_mechanism')

    def test_bare_why_after_operation_keeps_operation_aspect(self):
        for lang, q, follow in [('SK','Ako funguje fotosyntéza?', 'A prečo?'),
                                 ('EN','How does photosynthesis function?', 'Why?')]:
            with self.subTest(lang=lang):
                self.ask(q, lang)
                self.assertEqual(self.ask(follow, lang)['evidence'][0]['attribute'], 'operation_causes')

    def test_context_does_not_cross_channel_session_or_language(self):
        self.ask('Čo je fotosyntéza?')
        for q, lang, session, channel in [('Ako to funguje?', 'SK', 'other', 'chat'),
                                          ('Ako to funguje?', 'SK', 'test', 'terminal'),
                                          ('How does it operate?', 'EN', 'test', 'chat')]:
            with self.subTest(lang=lang, session=session, channel=channel):
                r = self.ask(q, lang, session, channel)
                self.assertEqual(r['status'], 'NEEDS_CLARIFICATION')
                self.assertEqual(r['evidence'], [])

    def test_operation_does_not_recycle_definition_or_formation(self):
        self.en.entities['fixture'] = {'definition': 'definition-only', 'formation_process': 'formation-only',
                                        'cause':'generic-only', 'formation_causes':'formation-cause-only'}
        for q in ('How does a fixture work?', 'Why does a fixture work?'):
            with self.subTest(query=q):
                r = self.ask(q, 'EN')
                self.assertTrue(r['knowledge_gap'])
                self.assertEqual(r['evidence'], [])
                self.assertNotIn('-only', r['message'])

    def test_formation_does_not_recycle_operation(self):
        r = self.ask('How does a centrifugal pump form?', 'EN')
        self.assertTrue(r['knowledge_gap'])
        self.assertEqual(r['evidence'], [])
        self.assertNotIn('impeller', r['message'])

    def test_relation_must_be_explicit_and_keep_provenance(self):
        self.sk.entities['model'] = {}
        self.sk.relations = [
            {'source':'model', 'relation':'funguje pomocou', 'target':'mechanizmu', 'source_url':'https://example.invalid/test-mechanizmus'},
            {'source':'model', 'relation':'funguje vďaka', 'target':'podmienke', 'source_url':'https://example.invalid/test-podmienka'},
            {'source':'model', 'relation':'súvisí s', 'target':'nesúvisiace-s-vysvetlením'}]
        self.assertIn('test-mechanizmus', self.ask('Ako funguje model?')['message'])
        r = self.ask('Prečo funguje model?')
        self.assertIn('test-podmienka', r['message'])
        self.assertNotIn('test-mechanizmus', r['message'])
        self.assertNotIn('nesúvisiace', r['message'])

    def test_missing_evidence_and_unknown_topic_are_distinct(self):
        unknown = self.ask('Ako funguje neznámy model?')
        self.assertEqual(unknown['status'], 'NEEDS_CLARIFICATION')
        self.sk.entities['známy model'] = {}
        gap = self.ask('Ako funguje známy model?')
        self.assertTrue(gap['knowledge_gap'])
        self.assertIn('mechanizmus fungovania', gap['message'])
        self.assertFalse(self.runtime._awaiting_envoy_confirmation)

    def test_existing_typed_evidence_precedes_supplement(self):
        self.en.entities['photosynthesis'] = {'attributes': {
            'operation_mechanism': {'text': 'CURRENT_FIXTURE', 'source_url': 'https://example.invalid/a'}}}
        result = self.ask('How does photosynthesis work?', 'EN')
        self.assertIn('CURRENT_FIXTURE', result['message'])
        self.assertNotIn('monash.edu', result['message'])

    def test_question_does_not_mutate_graph(self):
        before = deepcopy([self.sk.__dict__, self.en.__dict__])
        self.ask('Ako funguje fotosyntéza?')
        self.ask('Why does photosynthesis work?', 'EN')
        self.assertEqual(before, [self.sk.__dict__, self.en.__dict__])

    def test_ambiguity_requests_specific_topic(self):
        self.sk.entities['prvý'] = {'aliases':['model']}
        self.sk.entities['druhý'] = {'aliases':['model']}
        r = answer_question(self.sk, parse_question('Ako funguje model?', 'SK'), 'SK')
        self.assertEqual(r['status'], 'AMBIGUOUS')
        self.assertEqual(r['evidence'], [])
