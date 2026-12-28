"""Question routing regressions; fixture facts are not production knowledge."""
from copy import deepcopy
from types import SimpleNamespace
import socket
import unittest
from unittest.mock import patch

# Included here so the existing Windows CI job runs the claim checks.
from fact_check_cases import FactCheckTests, EnvoyClaimFollowupTests
from knowledge_index_cases import KnowledgeIndexTests
from unified_proof_cases import UnifiedProofTests
from unified_audit_cases import UnifiedAuditTests
from unified_envoy_cases import UnifiedEnvoyTests
from natural_intent_cases import NaturalIntentTests

from inspektor_general import InspectorGeneral
from inspektor_general.question_answering import parse_question, answer_question


def graph(english=False, wrapped=True):
    root, plural = ('volcano', 'volcanoes') if english else ('sopka', 'sopky')
    attrs = {'definition': 'DEFINITION_ONLY', 'formation_causes': 'CAUSE_FIXTURE',
             'formation_process': 'PROCESS_FIXTURE', 'source_url': 'https://example.org/fixture'}
    entities = {root: {'attributes': attrs} if wrapped else attrs,
                plural: {'attributes': {'type': 'alias'}}}
    return SimpleNamespace(entities=entities, relations=[{'source': plural, 'relation': 'alias', 'target': root}])


class GroundedQuestionsTests(unittest.TestCase):
    def setUp(self):
        def legacy(data):
            self.legacy_calls.append(data)
            return {'status': 'OK', 'entity': 'volcano' if data['language'] == 'EN' else 'sopka',
                    'message': 'DEFINITION_ONLY'}
        supplement = patch("inspektor_general.question_answering.knowledge_view", side_effect=lambda g, language: g.entities)
        supplement.start()
        self.addCleanup(supplement.stop)
        self.legacy_calls = []
        self.runtime = SimpleNamespace(kg_sk=graph(), kg_en=graph(True), _process_legacy=legacy)
        self.inspector = InspectorGeneral(self.runtime)
        self.network = patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden'))
        self.network.start()
        self.addCleanup(self.network.stop)

    def ask(self, text, language='SK', session='test', channel='chat'):
        return self.inspector.process({'input': text, 'language': language,
                                       'session_id': session, 'channel': channel})

    def test_singular_plural_accent_and_english(self):
        for lang, text in [('SK', 'Prečo vznikajú sopky?'), ('SK', 'Preco vznika sopka?'),
                           ('EN', 'Why do volcanoes form?'), ('EN', 'Why does a volcano form?')]:
            with self.subTest(text=text):
                result = self.ask(text, lang)
                self.assertIn('CAUSE_FIXTURE', result['message'])
                self.assertNotIn('DEFINITION_ONLY', result['message'])
                self.assertNotIn('alias:', result['message'])
                self.assertIn('https://example.org/fixture', result['message'])
        self.assertEqual(self.legacy_calls, [])

    def test_definition_process_cause_are_distinct(self):
        for lang, questions in [('SK', ['Čo je sopka?', 'Ako vznikajú sopky?', 'Prečo vznikajú sopky?']),
                                ('EN', ['What is a volcano?', 'How do volcanoes form?', 'Why do volcanoes form?'])]:
            for question, expected in zip(questions, ['DEFINITION_ONLY', 'PROCESS_FIXTURE', 'CAUSE_FIXTURE']):
                result = self.ask(question, lang)
                self.assertIn(expected, result['message'])
                for other in {'DEFINITION_ONLY', 'PROCESS_FIXTURE', 'CAUSE_FIXTURE'} - {expected}:
                    self.assertNotIn(other, result['message'])

    def test_missing_cause_does_not_repeat_definition_or_mechanism(self):
        del self.runtime.kg_sk.entities['sopka']['attributes']['formation_causes']
        self.ask('Čo je sopka?')
        result = self.ask('Prečo vznikajú sopky?')
        self.assertTrue(result['knowledge_gap'])
        self.assertEqual(result['evidence'], [])
        self.assertNotIn('DEFINITION_ONLY', result['message'])
        self.assertNotIn('PROCESS_FIXTURE', result['message'])
        self.assertFalse(self.runtime._awaiting_envoy_confirmation)

    def test_followup_preserves_aspect_and_does_not_replay_answer(self):
        self.ask('Ako vznikajú sopky?')
        self.assertIn('CAUSE_FIXTURE', self.ask('A prečo?')['message'])
        self.ask('Čo je sopka?')
        self.assertTrue(self.ask('A prečo?')['knowledge_gap'])
        self.assertNotIn('DEFINITION_ONLY', self.ask('Daj príklad')['message'])

    def test_session_channel_and_language_isolation(self):
        self.ask('Ako vznikajú sopky?')
        for kwargs in [{'session': 'other'}, {'channel': 'terminal'}, {'language': 'EN'}]:
            result = self.ask('why' if kwargs.get('language') else 'A prečo?', **kwargs)
            self.assertNotIn('CAUSE_FIXTURE', result['message'])
        self.runtime.kg_en.entities['volcano']['attributes']['formation_causes'] = 'EN_ONLY'
        self.assertIn('EN_ONLY', self.ask('Why do volcanoes form?', 'EN')['message'])
        self.assertNotIn('EN_ONLY', self.ask('Prečo vznikajú sopky?')['message'])

    def test_ambiguity_cycles_unknown_and_graph_unchanged(self):
        g = self.runtime.kg_sk
        g.entities['hora'] = {'attributes': {'formation_causes': 'OTHER'}}
        g.relations.append({'source': 'sopky', 'relation': 'alias', 'target': 'hora'})
        before = deepcopy(g.__dict__)
        result = self.ask('Prečo vznikajú sopky?')
        self.assertEqual(result['status'], 'AMBIGUOUS')
        self.assertEqual(g.__dict__, before)
        g.relations = [{'source': 'sopky', 'relation': 'alias', 'target': 'sopky'}]
        self.assertEqual(self.ask('Prečo vznikajú sopky?')['status'], 'NEEDS_CLARIFICATION')
        self.assertEqual(self.ask('Prečo vznikajú neznáme veci?')['status'], 'NEEDS_CLARIFICATION')

    def test_flat_attributes_multiword_topics_and_relations(self):
        for lang, q, name in [('SK', 'Prečo vzniká horská rieka?', 'horská rieka'),
                              ('EN', 'Why do ice crystals form?', 'ice crystals')]:
            g = SimpleNamespace(entities={name: {'source_url': 'fixture'}}, relations=[
                {'source': name, 'relation': 'is formed because of' if lang == 'EN' else 'vzniká v dôsledku',
                 'target': 'CAUSAL_EVIDENCE', 'source_url': 'https://example.invalid/edge-source'},
                {'source': name, 'relation': 'súvisí s', 'target': 'ASSOCIATION_ONLY'}])
            before = deepcopy(g.__dict__)
            result = answer_question(g, parse_question(q, lang), lang)
            self.assertIn('CAUSAL_EVIDENCE', result['message'])
            self.assertIn('edge-source', result['message'])
            self.assertNotIn('ASSOCIATION_ONLY', result['message'])
            self.assertEqual(g.__dict__, before)
        self.assertIn('CAUSE_FIXTURE', answer_question(graph(wrapped=False),
                      parse_question('Čo spôsobuje vznik sopky?', 'SK'), 'SK')['message'])

    def test_other_predicate_is_not_confused_with_formation(self):
        for q in ['Prečo sopky vybuchujú?', 'Prečo sú sopky nebezpečné?']:
            self.assertEqual(self.ask(q)['status'], 'NEEDS_CLARIFICATION')
            self.assertEqual(self.legacy_calls, [])

    def test_real_runtime_in_disposable_source_copy(self):
        import json
        import os
        from pathlib import Path
        import shutil
        import subprocess
        import sys
        import tempfile

        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / 'MANIFEST-SHA256.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory(prefix='sirius-question-test-') as tmp:
            app = Path(tmp)
            for name in manifest:
                dest = app / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / name, dest)
            script = r"""
import contextlib, io, json, socket
from unittest.mock import patch
from runtime5.runtime_core_5 import RuntimeCore
from runtime5.kg_core import KnowledgeGraph
with patch.object(socket.socket, 'connect', side_effect=AssertionError('No network')), contextlib.redirect_stdout(io.StringIO()):
    runtime = RuntimeCore()
    runtime.kg_sk = KnowledgeGraph()
    runtime.kg_en = KnowledgeGraph()
    for graph, name, alias in [(runtime.kg_sk, 'sopka', 'sopky'), (runtime.kg_en, 'volcano', 'volcanoes')]:
        graph.add_entity(name, {'definition_brief': 'DEFINITION_ONLY_TEST_FIXTURE', 'formation_causes': 'CAUSE_FIXTURE', 'formation_process': 'PROCESS_FIXTURE', 'source_url': 'fixture'})
        graph.add_entity(alias, {'type': 'alias'})
        graph.add_relation(alias, 'alias', name)
    for name in ('sparrow fixture', 'bird fixture', 'animal fixture'):
        runtime.kg_en.add_entity(name, {})
    runtime.kg_en.add_relation('sparrow fixture', 'is a type of', 'bird fixture')
    runtime.kg_en.relations[-1]['source_url'] = 'https://example.invalid/bird'
    runtime.kg_en.add_relation('bird fixture', 'is a type of', 'animal fixture')
    runtime.kg_en.relations[-1]['source_url'] = 'https://example.invalid/animal'
    runtime.kg = runtime.kg_sk
    before = json.dumps([runtime.kg_sk.entities, runtime.kg_sk.relations, runtime.kg_en.entities, runtime.kg_en.relations], sort_keys=True)
    baseline = runtime._process_legacy({'input': 'Prečo vznikajú sopky?', 'language': 'SK'})
    results = []
    for lang, questions in [('SK', ['Čo je sopka?', 'Ako vznikajú sopky?', 'Prečo vznikajú sopky?', 'A prečo?']), ('EN', ['What is a volcano?', 'How do volcanoes form?', 'Why do volcanoes form?', 'why'])]:
        for question, expected in zip(questions, ['DEFINITION_ONLY', 'PROCESS_FIXTURE', 'CAUSE_FIXTURE', 'CAUSE_FIXTURE']):
            result = runtime.process({'input': question, 'language': lang, 'session_id': 'integration'})
            assert expected in result['message'], (question, result)
            results.append(result['message'])
    for lang, questions, source in [
        ('SK', ['Čo je fotosyntéza?', 'A ako to funguje?', 'A prečo?'], 'monash.edu'),
        ('EN', ['What is a centrifugal pump?', 'How does it work?', 'Why?'], 'energy.gov'),
    ]:
        for question, attribute in zip(questions, ['definition_brief', 'operation_mechanism', 'operation_causes']):
            result = runtime.process({'input': question, 'language': lang, 'session_id': 'operation-integration'})
            assert [item['attribute'] for item in result['evidence']] == [attribute], (question, result)
            assert source in result['message'], (question, result)
            results.append(result['message'])
    for text, lang, name, aspect in [
        ('„A preoč?', 'SK', 'fotosyntéza', 'operation_causes'),
        ('Hwo does it work?', 'EN', 'centrifugal pump', 'operation_mechanism'),
        ('What is a centrifugal pmp?', 'EN', 'centrifugal pump', 'definition_brief'),
    ]:
        result = runtime.process({'input': text, 'language': lang, 'session_id': 'operation-integration'})
        assert result['entity'] == name and result['evidence'][0]['attribute'] == aspect, (text, result)
        assert not runtime._awaiting_envoy_confirmation, (text, result)
        results.append(result['message'])
    for lang, q, source in [('SK', 'Prečo takto?', 'monash.edu'),
                            ('EN', 'Why this answer?', 'energy.gov')]:
        result = runtime.process({'input': q, 'language': lang, 'session_id': 'operation-integration'})
        assert result['inspektor']['intent'] == 'PROVENANCE' and source in result['message'], result
        assert result['audit_trace']['verdict'] == 'audited', result
        results.append(result['message'])
    result = runtime.process({'input': 'What category does a sparrow fixture belong to?',
                              'language': 'EN', 'session_id': 'taxonomy-integration'})
    trace = result['audit_trace']
    assert trace['verdict'] == 'audited' and 'taxonomy_two_steps' in trace['rules_applied'], result
    assert 'animal fixture' in result['message'], result
    results.append(result['message'])
    after = json.dumps([runtime.kg_sk.entities, runtime.kg_sk.relations, runtime.kg_en.entities, runtime.kg_en.relations], sort_keys=True)
    assert before == after, 'Question mutated graph'
print(json.dumps({'baseline': baseline, 'answers': results}, ensure_ascii=False))
"""
            result = subprocess.run([sys.executable, '-B', '-c', script], cwd=app,
                                    env=dict(os.environ, PYTHONUTF8='1', SIRIUS_DATA_DIR=str(app / 'private-data')),
                                    capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr[-4000:])
            output = json.loads(result.stdout)
            self.assertEqual(len(output['answers']), 20)
            print('REAL_RUNTIME_BASELINE:', output['baseline'].get('message'))

    def test_new_question_clears_old_approval(self):
        self.ask('Čo je sopka?')
        session = self.inspector.sessions[('test', 'chat', 'SK')]
        session.state['_awaiting_envoy_confirmation'] = True
        session.state['last_queried_entity'] = 'old-topic'
        self.ask('Prečo vznikajú sopky?')
        self.assertFalse(self.runtime._awaiting_envoy_confirmation)
        self.assertEqual(self.ask('Áno')['inspektor']['intent'], 'NO_PENDING_REQUEST')


if __name__ == '__main__':
    unittest.main()
