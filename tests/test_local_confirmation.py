"""Local UI candidate acceptance must not consume any other approval."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from inspektor_general import InspectorGeneral


class LocalConfirmationTests(unittest.TestCase):
    def setUp(self):
        root=TemporaryDirectory();self.addCleanup(root.cleanup)
        context=patch('sirius_paths.DATA_ROOT',Path(root.name));context.start();self.addCleanup(context.stop)
        net=patch('socket.socket.connect',side_effect=AssertionError('offline'));net.start();self.addCleanup(net.stop)
        self.graph=SimpleNamespace(entities={},relations=[])
        self.calls=[]
        def legacy(payload):
            self.calls.append(payload);return {'status':'NOT_FOUND','message':'legacy'}
        self.app=InspectorGeneral(SimpleNamespace(kg_sk=self.graph,kg_en=self.graph,_process_legacy=legacy))
    def ask(self,lang,text,session='test',confirmation=None):
        d={'input':text,'language':lang,'session_id':session}
        if confirmation is not None:d['logical_confirmation']=confirmation
        return self.app.process(d)
    def offer(self,lang,session='test'):
        q='Koľko nôh má živočích, ktorý spriada siete?' if lang=='SK' else 'How many legs does the animal that spins webs have?'
        r=self.ask(lang,q,session);self.assertEqual('NEEDS_CLARIFICATION',r['status'],r)
        offer=r['logical_confirmation'];self.assertEqual('local_candidate',offer['kind']);self.assertTrue(offer['allow_yes']);return offer['id']
    def stale(self,result):
        self.assertEqual('LOGICAL_DESCRIPTION_STALE',result['inspektor']['intent'],result)
        self.assertNotEqual('OK',result['status']);self.assertNotIn('ENVOY_PROPOSAL',str(result.get('status')))
    def test_typed_confirmation_cancel_and_replay_both_languages(self):
        for lang,yes,no in [('SK','ÁNO','NIE'),('EN','YES','NO')]:
            offer=self.offer(lang);choice={'id':offer,'choice':'yes'}
            r=self.ask(lang,yes,confirmation=choice);self.assertEqual('OK',r['status'],r);self.assertIn('8',r['message']);self.assertNotIn('logical_confirmation',r)
            self.stale(self.ask(lang,yes,confirmation=choice))
            next_offer=self.offer(lang);self.assertNotEqual(offer,next_offer)
            r=self.ask(lang,no,confirmation={'id':next_offer,'choice':'no'});self.assertEqual('CANCELLED',r['status'],r)
        self.assertFalse(self.calls)
    def test_wrong_session_language_and_stale_after_new_question(self):
        offer=self.offer('SK','A');choice={'id':offer,'choice':'yes'}
        self.stale(self.ask('SK','ÁNO','B',choice));self.stale(self.ask('EN','YES','A',choice))
        self.assertEqual('OK',self.ask('SK','ÁNO','A',choice)['status'])
        offer=self.offer('SK');choice={'id':offer,'choice':'yes'}
        self.ask('SK','Čo je voda?')
        self.stale(self.ask('SK','ÁNO',confirmation=choice));self.assertFalse(self.calls)
    def test_expired_forged_and_direct_text_input(self):
        offer=self.offer('EN');sess=self.app.sessions[('test','chat','EN')];sess.pending_logic_offer=(offer,0)
        self.stale(self.ask('EN','YES',confirmation={'id':offer,'choice':'yes'}))
        offer=self.offer('SK');self.stale(self.ask('SK','ÁNO',confirmation={'id':'0'*32,'choice':'yes'}))
        self.offer('SK');r=self.ask('SK','ÁNO');self.assertEqual('OK',r['status'],r)
        self.assertFalse(self.calls)
    def test_wrong_choice_does_not_fall_through(self):
        offer=self.offer('EN');self.stale(self.ask('EN','Open calculator',confirmation={'id':offer,'choice':'launch'}))
        self.stale(self.ask('EN','YES',confirmation={'id':offer,'choice':'yes','extra':1}));self.assertFalse(self.calls)
if __name__=='__main__':unittest.main()
