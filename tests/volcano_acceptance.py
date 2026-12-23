"""Acceptance tests for distinct question aspects through the actual Runtime."""
import contextlib
import ast
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch

from runtime5.runtime_core_5 import RuntimeCore

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'SK': [('Čo je sopka?', 'definition'), ('Čo sa zo sopky vytvára?', 'products'),
           ('Prečo existuje sopka?', 'existence'), ('Prečo vzniká sopka?', 'formation'),
           ('Ako vzniká sopka?', 'formation')],
    'EN': [('What is a volcano?', 'definition'), ('What does a volcano produce?', 'products'),
           ('Why does a volcano exist?', 'existence'), ('Why does a volcano form?', 'formation'),
           ('How does a volcano form?', 'formation')],
}


class AspectsAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(StringIO()):
            cls.runtime = RuntimeCore()

    def setUp(self):
        self.addCleanup(self.runtime.inspektor_general.reset_session, self.id())
        for owner, name in [(socket.socket, 'connect'), (self.runtime.envoy_execution_layer, 'execute')]:
            guard = patch.object(owner, name, side_effect=AssertionError('Unexpected external call'))
            guard.start()
            self.addCleanup(guard.stop)

    def ask(self, text, lang='SK'):
        with contextlib.redirect_stdout(StringIO()):
            return self.runtime.process({'input': text, 'language': lang, 'channel': 'chat', 'session_id': self.id()})

    def assert_answer(self, result, aspect, entity):
        self.assertEqual(result['status'], 'OK')
        self.assertFalse(result['knowledge_gap'])
        self.assertEqual(result['entity'], entity)
        self.assertEqual(result['question']['aspect'], aspect)
        self.assertTrue(result['evidence'])
        self.assertNotIn('[ÁNO/NIE]', result['message'])
        self.assertNotIn('[YES/NO]', result['message'])

    def test_explicit_aspects_have_distinct_answers_and_evidence(self):
        for lang, cases in CASES.items():
            messages = []
            attributes = []
            for question, aspect in cases:
                result = self.ask(question, lang)
                self.assert_answer(result, aspect, 'sopka' if lang == 'SK' else 'volcano')
                messages.append(result['message'])
                attributes.append(result['evidence'][0]['attribute'])
            self.assertEqual(len(set(messages)), 5)
            self.assertEqual(len(set(attributes)), 5)
            self.assertLess(len(messages[0]), 400)

    def test_followups_hold_entity_across_all_aspects(self):
        for lang, questions in {
            'SK': ['Čo je sopka?', 'Čo vytvára?', 'Prečo existuje?', 'Prečo vzniká?', 'Ako vzniká?'],
            'EN': ['What is a volcano?', 'What does it produce?', 'Why does it exist?', 'Why does it form?', 'How does it form?'],
        }.items():
            for question, aspect in zip(questions, ['definition', 'products', 'existence', 'formation', 'formation']):
                self.assert_answer(self.ask(question, lang), aspect, 'sopka' if lang == 'SK' else 'volcano')

    def test_overview_stays_separate_from_brief_definition(self):
        for lang, question in [('SK', 'Všeobecný prehľad o sopke?'), ('EN', 'Tell me about a volcano?')]:
            result = self.ask(question, lang)
            self.assert_answer(result, 'overview', 'sopka' if lang == 'SK' else 'volcano')
            brief = self.ask(CASES[lang][0][0], lang)
            self.assertNotEqual(brief['message'], result['message'])

    def test_ascii_plural_and_word_order(self):
        for lang, question, aspect in [
            ('SK', 'Co sa zo sopky vytvara?', 'products'),
            ('SK', 'Co sopka vytvara?', 'products'),
            ('SK', 'Preco sopky existuju?', 'existence'),
            ('SK', 'Preco sopky vznikaju?', 'formation'),
            ('EN', 'What do volcanoes produce?', 'products'),
            ('EN', 'Why do volcanoes exist?', 'existence'),
        ]:
            self.assert_answer(self.ask(question, lang), aspect, 'sopka' if lang == 'SK' else 'volcano')

    def test_unknown_aspect_keeps_topic_and_admits_gap(self):
        self.ask('Čo je magnet?')
        result = self.ask('Čo vytvára?')
        self.assertEqual(result['entity'], 'magnet')
        self.assertTrue(result['knowledge_gap'])
        self.assertEqual(result['evidence'], [])
        self.assertNotIn('láva', result['message'])
        later = self.ask('Prečo existuje?')
        self.assertEqual(later['entity'], 'magnet')
        self.assertTrue(later['knowledge_gap'])

    def test_language_and_new_session_do_not_leak_context(self):
        self.ask('Čo je sopka?')
        self.assertEqual(self.ask('What does it produce?', 'EN')['status'], 'NEEDS_CLARIFICATION')
        en = self.ask('What is a volcano?', 'EN')
        self.assertIn('A volcano', en['message'])
        self.assertNotIn('Sopka je', en['message'])
        sk = self.ask('Čo vytvára?')
        self.assertIn('Zo sopky', sk['message'])
        self.assertNotIn('A volcano', sk['message'])
        self.runtime.inspektor_general.reset_session(self.id())
        self.assertEqual(self.ask('Prečo existuje?')['status'], 'NEEDS_CLARIFICATION')

    def test_same_mechanism_works_on_another_graph_entity(self):
        graph = deepcopy(self.runtime.kg_en)
        graph.entities['acceptance plant'] = {'attributes': {
            'definition_brief': {'text': 'A test plant.', 'source_url': 'urn:acceptance:plant'},
            'products': {'text': 'Stored plant product.', 'source_url': 'urn:acceptance:plant'},
            'existence_causes': {'text': 'Stored plant evidence.', 'source_url': 'urn:acceptance:plant'},
        }}
        before = deepcopy(graph.entities)
        with patch.object(self.runtime, 'kg_en', graph):
            for q, aspect in [('What is acceptance plant?', 'definition'), ('What does it produce?', 'products'), ('Why does it exist?', 'existence')]:
                self.assert_answer(self.ask(q, 'EN'), aspect, 'acceptance plant')
        self.assertEqual(graph.entities, before)

    def test_new_question_cancels_pending_confirmation(self):
        self.ask('Čo je sirius-neexistujuci-testovaci-predmet?')
        self.assert_answer(self.ask('Čo vytvára sopka?'), 'products', 'sopka')
        self.assertEqual(self.ask('Áno')['inspektor']['intent'], 'NO_PENDING_REQUEST')

    def test_panel_formatter_preserves_specific_answers(self):
        tree = ast.parse((ROOT / 'sirius_orchestrator.py').read_text(encoding='utf-8'))
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'SiriusOrchestrator')
        method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == 'format_panel_output')
        namespace = {}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), '<actual panel formatter>', 'exec'), namespace)
        from types import SimpleNamespace
        panel = SimpleNamespace(_get_entity_metrics=lambda entity, language='SK': '[METRIKA] ' + entity + ':1:0')
        for language, cases in CASES.items():
            for question, _ in cases:
                result = self.ask(question, language)
                output = namespace['format_panel_output'](panel, result, language=language)
                self.assertEqual(output.split('\n---\n')[0], result['message'])
                self.assertNotIn('Evidence synthesis:', output)
                self.assertNotIn('Súhrn doložených faktov:', output)

    def test_explicit_process_does_not_append_legacy_formation_summary(self):
        for language, attr, question, entity in [
            ('SK', 'kg_sk', 'Ako vzniká sopka?', 'sopka'),
            ('EN', 'kg_en', 'How does a volcano form?', 'volcano'),
        ]:
            graph = deepcopy(getattr(self.runtime, attr))
            graph.entities.setdefault(entity, {'attributes': {}})['attributes']['formation'] = 'LEGACY BROAD REPORT WITHOUT SOURCE'
            with patch.object(self.runtime, attr, graph):
                result = self.ask(question, language)
            self.assert_answer(result, 'formation', entity)
            self.assertEqual(len(result['evidence']), 1)
            self.assertEqual(result['evidence'][0]['attribute'], 'formation_process')
            self.assertNotIn('LEGACY BROAD REPORT', result['message'])
            self.assertNotIn('[neznámy]', result['message'])
            self.assertNotIn('[unknown source]', result['message'])


class CliAcceptance(unittest.TestCase):
    def test_real_console_both_languages_all_aspects_and_reset(self):
        for lang, cases in CASES.items():
            env = dict(os.environ, PYTHONUTF8='1', SIRIUS_DATA_DIR=str(ROOT / 'private-data'))
            lines = '\n'.join(q for q, _ in cases) + '\n/new\n' + ('Čo vytvára?' if lang == 'SK' else 'What does it produce?') + '\n/exit\n'
            result = subprocess.run([sys.executable, '-B', '-X', 'utf8', 'start_inspektor.py', '--language', lang],
                                    cwd=ROOT, env=env, input=lines, encoding='utf-8', capture_output=True, timeout=40)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.count('SIRIUS:'), 6)
            self.assertNotIn('[ÁNO/NIE]', result.stdout)
            self.assertNotIn('[YES/NO]', result.stdout)
            self.assertIn('Zo sopky' if lang == 'SK' else 'A volcano can release', result.stdout)
            self.assertIn('Existencia sopiek' if lang == 'SK' else 'Volcanoes exist', result.stdout)
            self.assertIn('Spresni pojem' if lang == 'SK' else 'Please specify the topic', result.stdout)


if __name__ == '__main__':
    unittest.main()
