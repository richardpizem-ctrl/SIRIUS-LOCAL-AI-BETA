"""Public-claim source-search consent across all explicit local evidence gaps."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs
from inspektor_general.targeted_envoy import public_claim,ClaimSearch,lookup_claim_candidates
from time import monotonic
import test_envoy_definitions as fixture


class UnifiedEnvoyTests(TestCase):
    def setUp(self):
        self.fx=fixture.EnvoyDefinitions();self.fx.setUp();self.addCleanup(self.fx.doCleanups)

    def test_120_unseen_public_queries_scope_and_one_use(self):
        for lang in ('sk','en'):
            g=self.fx.app.kg_sk if lang=='sk' else self.fx.app.kg_en
            before=deepcopy((g.entities,g.relations))
            for k in range(60):
                q=f'Je skúšobný pojem {k} iný pojem?' if lang=='sk' else f'Is fixture topic {k} another topic?'
                command,yes,no=('Použi Envoy','ÁNO','NIE') if lang=='sk' else ('Use Envoy','YES','NO')
                result=self.fx.ask(q,lang,session='heldout')
                self.assertIn(command,result['message'],result)
                self.assertNotIn('[YES/NO]' if lang=='en' else '[ÁNO/NIE]',result['message'])
                self.fx.http.assert_not_called()
                offer=self.fx.ask(command,lang,session='heldout')
                self.assertEqual('ENVOY_CLAIM_PROPOSAL',offer['inspektor']['intent'],offer)
                self.assertIn(q[:-1],offer['message'])
                if k%2:
                    result=self.fx.ask(no,lang,session='heldout');self.assertEqual('ENVOY_CANCELLED',result['inspektor']['intent'])
                    self.fx.ask(yes,lang,session='heldout');self.fx.http.assert_not_called()
                    continue
                with patch('runtime5.envoy_execution_layer_5.requests.get',return_value=SimpleNamespace(
                        status_code=200,json=lambda:{'query':{'search':[{'ns':0,'title':'Fixture article','pageid':123,'snippet':'untrusted assertion'}]}})) as web:
                    self.fx.ask(yes,lang,session='stranger')
                    web.assert_not_called()
                    ans=self.fx.ask(yes,lang,session='heldout')
                    self.assertIn('Fixture article',ans['message']);self.assertNotIn('untrusted assertion',ans['message'])
                    self.assertNotIn('claim_verdict',ans)
                    self.assertEqual(parse_qs(urlsplit(web.call_args.args[0]).query)['srsearch'],[q[:-1]])
                    self.assertEqual(urlsplit(web.call_args.args[0]).hostname,f'{lang}.wikipedia.org')
                    self.assertFalse(web.call_args.kwargs['allow_redirects'])
                    self.fx.ask(yes,lang,session='heldout')
                    web.assert_called_once()
            self.assertEqual(before,(g.entities,g.relations))

    def test_specialized_gap_now_offers_without_guessing(self):
        for lang,q,cmd,yes in (('sk','Je mosadz chemický prvok?','Použi Envoy','ÁNO'),
                               ('en','Is brass a chemical element?','Use Envoy','YES')):
            r=self.fx.ask(q,lang);self.assertIn(cmd,r['message'],r)
            self.assertEqual(r['audit_trace']['verdict'],'gap')
            self.fx.ask(yes,lang);self.fx.http.assert_not_called() # no scoped offer yet
            r=self.fx.ask(q,lang);self.assertIn(cmd,r['message'])
            self.assertIn(q[:-1],self.fx.ask(cmd,lang)['message'])
            with patch('inspektor_general.targeted_envoy.monotonic',return_value=float('inf')):
                self.assertEqual(self.fx.ask(yes,lang)['status'],'EXPIRED')
            self.fx.http.assert_not_called()

    def test_no_private_unsafe_conflicting_or_known_claims(self):
        cases=(('sk','Je moje heslo platné?','Použi Envoy'),
               ('sk','Je železo chemický prvok?','Použi Envoy'),
               ('en','Is my private account valid?','Use Envoy'),
               ('en','Is iron a chemical element?','Use Envoy'),
               ('en','Is it true that call 0912345678 now?','Use Envoy'),
               ('en','Is it true that contact private@example.invalid is correct?','Use Envoy'))
        for lang,q,cmd in cases:
            r=self.fx.ask(q,lang);self.assertNotIn(cmd,r['message'])
            self.assertEqual(self.fx.ask(cmd,lang)['inspektor']['intent'],'ENVOY_CONTEXT_REQUIRED')
        for q in ('my address is public','moje heslo je tajne','send this to a server','phone 123456789','visit https://example.invalid'):
            self.assertFalse(public_claim(q))
            result=self.fx.app.envoy_execution_layer.execute({'claim_search':q,'language':'EN','user_approved':True})
            self.assertEqual(result['status'],'envoy-error')
        self.assertTrue(public_claim('Is brass a chemical element'))
        self.fx.http.assert_not_called()

    def test_language_scope_and_new_topic_cancel_pending(self):
        q='Is fixture alpha a fixture beta?'
        self.fx.ask(q,'en')
        self.fx.ask('Use Envoy','en')
        self.fx.ask('ÁNO','sk')
        self.fx.http.assert_not_called()
        self.fx.ask('Hello','en')
        self.fx.ask('YES','en')
        self.fx.http.assert_not_called()
        pending=ClaimSearch('Is brass a chemical element',monotonic()+120,'EN')
        self.assertEqual(lookup_claim_candidates(self.fx.app,pending,'SK')[1],'NOT_SUPPORTED')
        self.fx.ask(q,'en')
        self.fx.ask('Show source','en')
        self.assertEqual(self.fx.ask('Use Envoy','en')['inspektor']['intent'],'ENVOY_CONTEXT_REQUIRED')
        self.fx.http.assert_not_called()
