"""Contract, independent audit, fail-closed routing, and live runtime integration."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from inspektor_general import InspectorGeneral
from inspektor_general import analyst, auditor, general
from inspektor_general.explanation_contract import ATTRIBUTE, CLASSIFICATION, RELATION, TAXONOMY, Claim, Draft, Evidence, Request


def element(eid, subject, predicate, value, *, lang="EN", kind="relation", negative=False):
    return Evidence(eid, lang, subject, kind, predicate, value,
                    (('source_url', f'https://example.invalid/{eid}'),), negative)


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.path = self.directory / 'anti_graph.json'
        self.request = Request('EN', 'fixture pump', ('how', 'operation'))
        self.direct = element('E1', 'fixture pump', 'operation_mechanism', 'stored mechanism', kind='attribute')
        self.pair = (element('E1', 'sparrow', 'is a type of', 'bird'),
                     element('E2', 'bird', 'is a type of', 'animal'))
        self.classification = Request('EN', 'sparrow', CLASSIFICATION)

    def verify(self, evidence, claims, request=None):
        request = request or self.request
        return auditor.inspect(request, evidence, Draft(request, claims), frozenset(),
                               attribute_keys={'operation_mechanism'}, relation_keys={'works by'})

    def run_general(self, evidence, request=None):
        return general.run(request or self.request, evidence, attribute_keys={'operation_mechanism'},
                           relation_keys={'works by'}, anti_graph_path=self.path)

    def test_exact_attribute_survives_with_original_source(self):
        lines, trace = self.run_general((self.direct,))
        self.assertEqual(lines, ['stored mechanism [https://example.invalid/E1]'])
        self.assertEqual(trace['verdict'], 'audited')
        self.assertEqual(trace['retries'], 0)
        self.assertEqual(trace['claims'][0]['evidence_ids'], ['E1'])
        self.assertEqual(trace['rules_applied'], [ATTRIBUTE])

    def test_empty_evidence_no_retry(self):
        with patch.object(analyst, 'propose', wraps=analyst.propose) as propose:
            lines, trace = self.run_general(())
        self.assertEqual(lines, [])
        self.assertEqual(trace['verdict'], 'gap')
        self.assertEqual(propose.call_count, 1)
        self.assertEqual(trace['evidence'], [])

    def test_auditor_rejects_replaced_text_despite_valid_reference(self):
        forged = Claim(ATTRIBUTE, self.direct.subject, self.direct.predicate, 'INVENTED', ('E1',))
        self.assertEqual(self.verify((self.direct,), (forged,)).reasons, ('claim_differs_from_evidence',))

    def test_auditor_rejects_wrong_premise_topic_language_and_rule(self):
        original = Claim(ATTRIBUTE, self.direct.subject, self.direct.predicate, self.direct.value, ('E1',))
        cases = [
            (self.direct, replace(original, evidence_ids=('E9',)), 'missing_premise'),
            (self.direct, replace(original, subject='other pump'), 'wrong_topic_or_language'),
            (replace(self.direct, language='SK'), original, 'wrong_topic_or_language'),
            (self.direct, replace(original, rule='anything_goes'), 'unsupported_rule'),
            (self.direct, replace(original, rule=RELATION), 'claim_differs_from_evidence'),
        ]
        for item, claim, reason in cases:
            with self.subTest(reason=reason):
                self.assertEqual(self.verify((item,), (claim,)).reasons, (reason,))

    def test_policy_rejects_attribution_from_wrong_aspect(self):
        item = replace(self.direct, predicate='definition')
        claim = Claim(ATTRIBUTE, item.subject, item.predicate, item.value, ('E1',))
        self.assertEqual(self.verify((item,), (claim,)).reasons, ('wrong_question_aspect',))

    def test_conditional_reason_must_match_requested_predicate_and_exact_evidence(self):
        request = Request("EN", "fixture", ("why", "condition"), condition="matte")
        record = element("E1", "fixture", "glossy", "A different explanation.", kind="attribute")
        wrong = Claim(ATTRIBUTE, "fixture", "glossy", record.value, ("E1",))
        self.assertEqual(self.verify((record,), (wrong,), request).reasons, ("wrong_question_condition",))
        counterfeit = replace(wrong, predicate="matte")
        self.assertEqual(self.verify((record,), (counterfeit,), request).reasons, ("claim_differs_from_evidence",))
        right = replace(record, predicate="matte")
        self.assertEqual(self.verify((right,), (counterfeit,), request).status, "audited")

    def test_cause_inflection_preserves_evidence_and_respects_blocks(self):
        request = Request("EN", "fixture", ("why", "condition"),
                          condition="rotate clockwise", condition_auxiliary="does")
        prem = element("E1", "fixture", "rotates clockwise", "Stored reason.", kind="attribute")
        good = Claim(ATTRIBUTE, prem.subject, prem.predicate, prem.value, ("E1",))
        self.assertEqual(self.verify((prem,), (good,), request).status, "audited")
        forged = replace(good, predicate="rotate clockwise")
        self.assertEqual(self.verify((prem,), (forged,), request).reasons, ("claim_differs_from_evidence",))
        for changed in (replace(request, condition_auxiliary=None),
                        replace(request, condition="not rotate clockwise"),
                        replace(request, condition="rotate clockwise always"),
                        replace(request, language="SK")):
            item = replace(prem, language=changed.language)
            self.assertEqual(self.verify((item,), (good,), changed).reasons, ("wrong_question_condition",))
        neg = replace(prem, id="E2", predicate="rotate clockwise", negative=True)
        self.assertEqual(self.verify((prem, neg), (good,), request).reasons, ("contradictory_evidence",))
        denied = frozenset({("EN", "fixture", "rotate clockwise", "stored reason.")})
        self.assertEqual(auditor.inspect(request, (prem,), Draft(request, (good,)), denied).reasons,
                         ("denied_by_anti_graph",))

    def test_duplicate_evidence_identifiers_rejected(self):
        claim = Claim(ATTRIBUTE, self.direct.subject, self.direct.predicate, self.direct.value, ('E1',))
        other = replace(self.direct, value='another fact')
        self.assertEqual(self.verify((self.direct, other), (claim,)).reasons, ('invalid_evidence_snapshot',))

    def test_rejects_draft_for_another_scope(self):
        other = replace(self.request, language='SK')
        self.assertEqual(auditor.inspect(self.request, (), Draft(other, ()), frozenset()).reasons,
                         ('invalid_contract',))

    def test_audited_two_step_taxonomy_contains_both_premises(self):
        lines, trace = self.run_general(self.pair, self.classification)
        derived = next(c for c in trace['claims'] if c['rule_id'] == TAXONOMY)
        self.assertEqual(derived['value'], 'animal')
        self.assertEqual(derived['evidence_ids'], ['E1', 'E2'])
        self.assertIn('sparrow — is a type of → animal. [https://example.invalid/E1, https://example.invalid/E2]', lines)

    def test_type_two_step_audit_rechecks_direction_and_join(self):
        claim = Claim(TAXONOMY, 'sparrow', 'taxonomy', 'animal', ('E1', 'E2'))
        variants = [
            (self.pair, replace(claim, evidence_ids=('E2', 'E1'))),
            ((self.pair[0], replace(self.pair[1], subject='bat')), claim),
            ((self.pair[0], replace(self.pair[1], predicate='belongs to')), claim),
            ((self.pair[0], replace(self.pair[1], value='sparrow')), replace(claim, value='sparrow')),
            (self.pair, replace(claim, value='mammal')),
            (self.pair, replace(claim, evidence_ids=('E1',))),
        ]
        for evidence, invalid in variants:
            with self.subTest(invalid=invalid):
                self.assertEqual(self.verify(evidence, (invalid,), self.classification).status, 'rejected')

    def test_never_treats_belongs_to_as_subclass(self):
        first = replace(self.pair[0], predicate='belongs to')
        lines, trace = self.run_general((first, self.pair[1]), self.classification)
        self.assertEqual(trace['verdict'], 'gap')
        self.assertEqual(lines, [])

    def test_no_taxonomy_chain_with_negated_premise(self):
        second = replace(self.pair[1], negative=True)
        lines, trace = self.run_general((self.pair[0], second), self.classification)
        self.assertEqual(trace['verdict'], 'audited')
        self.assertEqual(len(lines), 1)
        self.assertNotIn(TAXONOMY, trace['rules_applied'])

    def test_negative_duplicate_blocks_instead_of_selecting_positive(self):
        negation = replace(self.direct, id='E2', negative=True)
        lines, trace = self.run_general((self.direct, negation))
        self.assertEqual(trace['verdict'], 'rejected')
        self.assertEqual(trace['retries'], 1)
        self.assertEqual(trace['gaps'], ['contradictory_evidence'])
        self.assertEqual(lines, [])

    def write_denial(self, language, subject, predicate, value):
        self.path.write_text(json.dumps({'schema':'sirius.answer-denials.v1', 'denied':[
            {'language':language, 'subject':subject, 'predicate':predicate, 'value':value}]}), encoding='utf-8')

    def test_denial_registry_blocks_specific_claim_without_mutating_registry(self):
        self.write_denial('EN', self.direct.subject, self.direct.predicate, self.direct.value)
        before = self.path.read_bytes()
        lines, trace = self.run_general((self.direct,))
        self.assertEqual(trace['verdict'], 'rejected')
        self.assertEqual(trace['gaps'], ['denied_by_anti_graph'])
        self.assertEqual(trace['claims'], [])
        self.assertEqual(lines, [])
        self.assertEqual(self.path.read_bytes(), before)

    def test_denial_registry_does_not_cross_languages(self):
        self.write_denial('SK', self.direct.subject, self.direct.predicate, self.direct.value)
        lines, trace = self.run_general((self.direct,))
        self.assertEqual(trace['verdict'], 'audited')
        self.assertEqual(len(lines), 1)

    def test_deny_derived_claim_retry_retains_approved_direct_fact(self):
        self.write_denial('EN', 'sparrow', 'is a type of', 'animal')
        lines, trace = self.run_general(self.pair, self.classification)
        self.assertEqual(trace['verdict'], 'audited')
        self.assertEqual(trace['retries'], 1)
        self.assertEqual(trace['rules_applied'], [RELATION])
        self.assertEqual(trace['gaps'], ['denied_by_anti_graph'])
        self.assertNotIn('animal', '\n'.join(lines))
        self.assertIn('bird', '\n'.join(lines))

    def test_malformed_registry_fails_closed(self):
        for raw in ('{}', '{"schema":"sirius.answer-denials.v1","denied":[{}]}',
                    '{"schema":"sirius.answer-denials.v1","denied":[],"denied":[]}'):
            with self.subTest(raw=raw):
                self.path.write_text(raw, encoding='utf-8')
                lines, trace = self.run_general((self.direct,))
                self.assertEqual(lines, [])
                self.assertEqual(trace['gaps'], ['anti_graph_unavailable'])

    def test_too_large_registry_fails_closed(self):
        self.path.write_bytes(b' '* (auditor.ANTI_GRAPH_LIMIT+1))
        lines, trace = self.run_general((self.direct,))
        self.assertEqual(lines, [])
        self.assertEqual(trace['gaps'], ['anti_graph_unavailable'])

    def test_corrupted_analyst_stops_after_two_chances_and_no_render(self):
        forged = Claim(ATTRIBUTE, self.direct.subject, self.direct.predicate, 'INVENTED', ('E1',))
        with patch.object(analyst, 'propose', return_value=Draft(self.request, (forged,))) as propose:
            lines, trace = self.run_general((self.direct,))
        self.assertEqual(propose.call_count, 2)
        self.assertEqual(lines, [])
        self.assertEqual(trace['claims'], [])
        self.assertEqual(trace['retries'], 1)

    def test_exception_fails_closed_when_auditor_unavailable(self):
        with patch.object(auditor, 'inspect', side_effect=RuntimeError('SENSITIVE_INTERNAL_DATA')):
            lines, trace = self.run_general((self.direct,))
        self.assertEqual(lines, [])
        self.assertEqual(trace['verdict'], 'rejected')
        self.assertNotIn('SENSITIVE', str(trace))

    def test_evidence_limit_fails_closed_rather_than_hiding_negatives(self):
        overloaded = tuple(replace(self.direct,id=f'E{i}') for i in range(65))
        lines, trace = self.run_general(overloaded)
        self.assertEqual(lines, [])
        self.assertEqual(trace['gaps'], ['evidence_limit'])


class InspectorAuditTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        patch_paths = patch('sirius_paths.DATA_ROOT', self.root)
        patch_paths.start()
        self.addCleanup(patch_paths.stop)
        self.legacy = []
        def legacy(payload):
            self.legacy.append(payload['input'])
            return {'status':'OK', 'entity':'unverified', 'message':'LEGACY'}
        self.runtime = SimpleNamespace(kg_sk=SimpleNamespace(entities={}, relations=[]),
                                       kg_en=SimpleNamespace(entities={}, relations=[]),
                                       _process_legacy=legacy)
        self.inspector = InspectorGeneral(self.runtime)
        network = patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden'))
        network.start()
        self.addCleanup(network.stop)

    def ask(self, query, lang='SK', session='test', channel='chat'):
        return self.inspector.process({'input':query, 'language':lang, 'session_id':session, 'channel':channel})

    def test_source_trace_is_the_approved_snapshot_in_both_languages(self):
        for lang, query, follow, source in [('SK','Ako funguje fotosyntéza?', 'Prečo takto?', 'monash.edu'),
                                             ('EN','How does a centrifugal pump work?', 'Why this answer?', 'energy.gov')]:
            with self.subTest(lang=lang):
                answer = self.ask(query,lang)
                self.assertEqual(answer['audit_trace']['verdict'], 'audited')
                proof = self.ask(follow,lang)
                self.assertEqual(proof['audit_trace'], answer['audit_trace'])
                self.assertIn(source, proof['message'])
                self.assertIn('E1', proof['message'])
                self.assertEqual(proof['inspektor']['intent'], 'PROVENANCE')
        self.assertEqual(self.legacy, [])

    def test_natural_source_questions_reuse_the_delivered_snapshot(self):
        for lang, query, phrases, source in (
            ("SK", "Ako funguje fotosyntéza?", ("Odkiaľ to máš?", "Aký je zdroj?", "Z čoho si vychádzal?"), "monash.edu"),
            ("EN", "How does a centrifugal pump work?", ("Where did you get that?", "What's the source?", "Show source"), "energy.gov"),
        ):
            answer = self.ask(query, lang)
            self.assertIn(source, answer["source_details"])
            for phrase in phrases:
                with self.subTest(phrase=phrase):
                    proof = self.ask(phrase, lang)
                    self.assertEqual("PROVENANCE", proof["inspektor"]["intent"])
                    self.assertEqual(answer["source_details"], proof["source_details"])
        self.assertEqual([], self.legacy)

    def test_uncited_and_nonknowledge_responses_do_not_borrow_older_sources(self):
        self.ask("Ako funguje fotosyntéza?")
        self.runtime.kg_sk.entities["kontrolný pojem"] = {"definition": "Samostatný text."}
        uncited = self.ask("Čo je kontrolný pojem?")
        self.assertIn("nemám pri nich uvedený zdroj", uncited["source_details"])
        self.assertNotIn("monash.edu", uncited["source_details"])
        self.ask("Ahoj")
        last = self.ask("Odkiaľ to máš?")
        self.assertIn("Pri tejto odpovedi nemám uvedený zdroj", last["message"])
        self.assertNotIn("audit_trace", last)

    def test_loaded_envoy_marker_shows_acquisition_without_inventing_article(self):
        self.runtime.kg_sk.entities["solárny test"] = {
            "zhrnutie": "Uložená definícia.", "stav": "obohatené_cez_envoy",
        }
        answer = self.ask("Čo je solárny test?")
        self.assertIn("Uložené cez Envoy", answer["source_details"])
        self.assertIn("článok nezaznamenaný", answer["source_details"])
        self.assertNotIn("https://", answer["source_details"])
        self.assertEqual(answer["source_details"], self.ask("Ukáž zdroj")["source_details"])

    def test_trace_isolated_by_session_language_and_channel(self):
        self.ask('Ako funguje fotosyntéza?')
        for q, kwargs in [('Prečo takto?', {'session':'other'}), ('Prečo takto?', {'channel':'terminal'}),
                          ('Why this answer?', {'lang':'EN'})]:
            with self.subTest(kwargs=kwargs):
                proof = self.ask(q,**kwargs)
                self.assertNotIn('audit_trace', proof)
                self.assertNotIn('monash.edu', proof['message'])

    def test_does_not_recompute_trace_after_storage_changes(self):
        self.ask('Ako funguje fotosyntéza?')
        self.runtime.kg_sk.entities['fotosyntéza'] = {'operation_mechanism':'NEW_UNAPPROVED'}
        proof = self.ask('Prečo takto?')
        self.assertIn('monash.edu', proof['message'])
        self.assertNotIn('NEW_UNAPPROVED', proof['message'])

    def test_legacy_provenance_never_claims_an_audit(self):
        self.runtime.kg_en.entities['unverified'] = {}
        self.ask('Where is unverified?', 'EN')
        proof = self.ask('Why this answer?', 'EN')
        self.assertIn('not available', proof['message'])
        self.assertNotIn('audit_trace', proof)

    def test_stored_example_also_requires_audit(self):
        self.runtime.kg_sk.entities['fotosyntéza'] = {'examples':'example text'}
        self.ask('Ako funguje fotosyntéza?')
        example = self.ask('Daj príklad')
        self.assertEqual(example['audit_trace']['verdict'], 'audited')
        self.assertEqual(example['audit_trace']['aspect'], ['what','examples'])
        self.assertIn('example text', example['message'])

    def test_conflict_never_enters_legacy_or_sets_envoy_approval(self):
        (self.root / 'anti_graph.json').write_text('{}', encoding='utf-8')
        answer = self.ask('Ako funguje fotosyntéza?')
        self.assertEqual(answer['status'], 'NEEDS_CLARIFICATION')
        self.assertEqual(answer['evidence'], [])
        self.assertEqual(self.legacy, [])
        self.assertFalse(self.runtime._awaiting_envoy_confirmation)
        proof = self.ask('Prečo takto?')
        self.assertIn('zamietnutí', proof['message'])

    def test_real_graph_edge_polarity_causes_audit_rejection(self):
        g = self.runtime.kg_en
        g.entities.update({'fixture pump':{}, 'fixture mechanism':{}})
        edge = {'source':'fixture pump','relation':'works by','target':'fixture mechanism','source_url':'https://example.invalid/mechanism'}
        g.relations.extend([edge, dict(edge, negated=True)])
        before = deepcopy(g.__dict__)
        result = self.ask('How does a fixture pump work?', 'EN')
        self.assertEqual(result['audit_trace']['gaps'], ['contradictory_evidence'])
        self.assertEqual(result['evidence'], [])
        self.assertEqual(g.__dict__, before)

    def test_pending_record_is_not_valid_evidence(self):
        g = self.runtime.kg_en
        g.entities['fixture pump'] = {'operation_mechanism':{'text':'DRAFT_ONLY','status':'proposed'}}
        r = self.ask('How does a fixture pump work?', 'EN')
        self.assertTrue(r['knowledge_gap'])
        self.assertNotIn('DRAFT_ONLY', r['message'])

    def test_classification_through_inspector_is_read_only(self):
        g = self.runtime.kg_en
        g.entities.update({'sparrow':{},'bird':{},'animal':{}})
        g.relations = [
            {'source':'sparrow','relation':'is a type of','target':'bird','source_url':'https://example.invalid/bird'},
            {'source':'bird','relation':'is a type of','target':'animal','source_url':'https://example.invalid/animal'},
        ]
        before = deepcopy(g.__dict__)
        result = self.ask('What category does a sparrow belong to?', 'EN')
        self.assertIn(TAXONOMY, result['audit_trace']['rules_applied'])
        self.assertIn('animal', result['message'])
        proof = self.ask('Why this answer?', 'EN')
        self.assertIn('two explicit type-of links', proof['message'])
        self.assertIn('E1', proof['message'])
        self.assertIn('E2', proof['message'])
        self.assertEqual(g.__dict__, before)


    def test_invalid_knowledge_pack_does_not_fall_through_to_envoy(self):
        with patch("inspektor_general.question_answering.knowledge_view", side_effect=ValueError("broken pack")):
            r = self.ask('Čo je fotosyntéza?')
        self.assertEqual(r["status"], "NEEDS_CLARIFICATION")
        self.assertEqual(r["evidence"], [])
        self.assertEqual(self.legacy, [])
        self.assertFalse(self.runtime._awaiting_envoy_confirmation)
