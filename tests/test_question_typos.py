"""Recovered question input must not change the command/consent grammar."""
from types import SimpleNamespace
import socket
import unittest
from unittest.mock import patch

from inspektor_general import InspectorGeneral
from inspektor_general.question_answering import parse_input_question


class QuestionInputTests(unittest.TestCase):
    def setUp(self):
        self.legacy = []
        def legacy(payload):
            self.legacy.append(payload['input'])
            return {'status': 'OK', 'message': 'LEGACY'}
        self.runtime = SimpleNamespace(kg_sk=SimpleNamespace(entities={}, relations=[]),
                                       kg_en=SimpleNamespace(entities={}, relations=[]),
                                       _process_legacy=legacy)
        self.inspector = InspectorGeneral(self.runtime)
        blocked = patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden'))
        blocked.start()
        self.addCleanup(blocked.stop)

    def ask(self, query, lang='SK', session='test'):
        return self.inspector.process({'input': query, 'language': lang, 'session_id': session})

    def test_exact_recorded_leading_quote_preserves_context(self):
        self.ask('Ako funguje fotosyntéza?')
        r = self.ask('„A prečo?')
        self.assertEqual(r['entity'], 'fotosyntéza')
        self.assertEqual(r['evidence'][0]['attribute'], 'operation_causes')
        self.assertEqual(r['inspektor']['intent'], 'CONTEXT_FOLLOWUP')
        self.assertEqual(self.legacy, [])

    def test_paired_quotes_and_bare_why_with_transposition(self):
        self.ask('Ako funguje fotosyntéza?')
        r = self.ask('„A preoč?“')
        self.assertEqual(r['evidence'][0]['attribute'], 'operation_causes')
        self.assertEqual(self.legacy, [])

    def test_trailing_quote_is_ignored_in_simple_question(self):
        r = self.ask('Čo je fotosyntéza?“')
        self.assertEqual(r['evidence'][0]['attribute'], 'definition_brief')

    def test_other_quote_styles_around_entire_question(self):
        for text in ['“What is photosynthesis?”', '"What is photosynthesis"?',
                     '«What is photosynthesis?»', 'What is photosynthesis?"']:
            with self.subTest(text=text):
                self.assertEqual(self.ask(text, 'EN')['entity'], 'photosynthesis')

    def test_quoted_topic_is_not_a_quoted_command(self):
        self.assertEqual(self.ask('Čo je „fotosyntéza“?')['entity'], 'fotosyntéza')
        self.assertEqual(self.ask('“What is \'photosynthesis\'?”', 'EN')['entity'], 'photosynthesis')

    def test_english_transposed_question_word(self):
        self.ask('What is a centrifugal pump?', 'EN')
        r = self.ask('Hwo does it work?', 'EN')
        self.assertEqual(r['entity'], 'centrifugal pump')
        self.assertEqual(r['evidence'][0]['attribute'], 'operation_mechanism')

    def test_english_transposed_auxiliary(self):
        self.ask('What is a centrifugal pump?', 'EN')
        r = self.ask('How dose it work?', 'EN')
        self.assertEqual(r['evidence'][0]['attribute'], 'operation_mechanism')

    def test_slovak_verb_typo_and_truncated_entity(self):
        r = self.ask('Ako funuje fotosyntéz?')
        self.assertEqual(r['entity'], 'fotosyntéza')
        self.assertTrue(r['topic_typo_recovered'])
        self.assertIn('Rozpoznaný pojem', r['message'])

    def test_english_topic_typo_in_definition(self):
        r = self.ask('What is a centrifugal pmp?', 'EN')
        self.assertEqual(r['entity'], 'centrifugal pump')
        self.assertTrue(r['topic_typo_recovered'])
        self.assertIn('Interpreting this as', r['message'])
        self.assertEqual(self.legacy, [])

    def test_exact_topic_is_not_rewritten(self):
        r = self.ask('What is a centrifugal pump?', 'EN')
        self.assertNotIn('topic_typo_recovered', r)
        self.assertNotIn('Interpreting', r['message'])

    def test_ambiguous_typo_asks_instead_of_guessing(self):
        self.runtime.kg_en.entities.update({'motor': {'definition':'MOTOR'}, 'meter': {'definition':'METER'}})
        r = self.ask('What is a mutor?', 'EN')
        self.assertEqual(r['entity'], 'motor')
        unclear = self.ask('What is a metor?', 'EN')
        self.assertEqual(unclear['status'], 'AMBIGUOUS')
        self.assertEqual(unclear['evidence'], [])
        self.assertIn('motor', unclear['message'])
        self.assertIn('meter', unclear['message'])
        self.assertEqual(self.legacy, [])

    def test_repaired_unknown_definition_does_not_trigger_envoy(self):
        r = self.ask('„Čo je žltý vymyslený stroj?“')
        self.assertEqual(r['status'], 'NEEDS_CLARIFICATION')
        self.assertFalse(self.runtime._awaiting_envoy_confirmation)
        self.assertEqual(self.legacy, [])

    def test_original_unknown_definition_keeps_existing_policy(self):
        self.ask('Čo je neznámy model?')
        self.assertEqual(self.legacy, ['Čo je neznámy model?'])

    def test_repaired_context_does_not_cross_sessions(self):
        self.ask('Ako funguje fotosyntéza?')
        r = self.ask('„A prečo?“', session='other')
        self.assertEqual(r['status'], 'NEEDS_CLARIFICATION')
        self.assertEqual(r['evidence'], [])

    def test_unmatched_context_does_not_invite_envoy(self):
        r = self.ask('„A prečo?')
        self.assertEqual(r['status'], 'NEEDS_CLARIFICATION')
        self.assertEqual(self.legacy, [])

    def test_file_paths_and_commands_are_not_rewritten(self):
        for text in ['terminal: read "folder/file.py"', 'read "my file.py"',
                     'execute "cd tmp"', '„oprav C:\\test\\data.py“']:
            with self.subTest(text=text):
                self.assertIsNone(parse_input_question(text, 'SK')[0])

    def test_wrapped_or_misspelled_yes_is_not_approval(self):
        self.ask('Čo je fotosyntéza?')
        session = self.inspector.sessions[('test', 'chat', 'SK')]
        session.state['_awaiting_envoy_confirmation'] = True
        session.state['last_queried_entity'] = 'fixture'
        for supplied in ('„ÁNO“', 'ANOO', '"YES"'):
            with self.subTest(text=supplied):
                self.ask(supplied)
                self.assertEqual(self.legacy[-1], supplied)
                self.assertIsNone(parse_input_question(supplied, 'SK')[0])
        self.assertFalse(self.runtime._awaiting_envoy_confirmation)
