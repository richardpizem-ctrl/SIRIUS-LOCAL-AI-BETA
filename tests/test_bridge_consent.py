import copy
import importlib.util
import json
from pathlib import Path
import secrets
import sys
import unittest
import uuid

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from gama_bridge_protocol import BridgeService, ConsentClient, BridgeError, signature, canonical


class Time:
    value = 1000.0
    def __call__(self):
        return self.value


class ConsentTests(unittest.TestCase):
    def setUp(self):
        self.time = Time()
        self.device = str(uuid.uuid4())
        self.key = secrets.token_hex(32)
        self.credentials = {'device_id': self.device, 'key': self.key}
        self.policy = {self.device: {'key': self.key, 'profile': 'OWNER', 'restricted': False, 'permissions': ['kg.read.sk']}}
        self.lookups, self.audit, self.packets = [], [], []
        self.allowed = True
        def lookup(entity):
            self.lookups.append(entity)
            return 'Skúšobný výsledok: ' + entity
        self.service = BridgeService(lookup, lambda: self.policy, self.audit.append, self.time, self.time)
        def transport(packet):
            self.packets.append(copy.deepcopy(packet))
            return self.service.handle(packet)
        self.transport = transport
        self.client = ConsentClient(self.credentials, lambda: self.allowed, transport, self.time, self.time)

    def prepare(self, entity='testovací údaj'):
        return self.client.prepare(entity)['request_id']

    def ready(self):
        rid = self.prepare()
        self.client.approve_send(rid, True)
        return rid

    def raw(self, op, request, approved=True, receipt=None, device=None, key=None):
        m = {'version': 2, 'device_id': device or self.device, 'timestamp': self.time(),
             'nonce': str(uuid.uuid4()), 'boot_id': self.service.boot, 'op': op,
             'body': {'request': request, 'approved': approved, 'receipt': receipt}}
        return {'message': m, 'signature': signature(key or self.key, m)}

    def test_no_send_on_prepare(self):
        self.prepare(); self.assertEqual(self.packets, [])

    def test_first_denial_no_network(self):
        rid = self.prepare(); self.assertEqual(self.client.approve_send(rid, False)['status'], 'denied')
        self.assertFalse(self.packets); self.assertFalse(self.lookups)

    def test_two_approvals_required(self):
        rid = self.prepare()
        with self.assertRaises(BridgeError): self.client.approve_result(rid, True)
        ready = self.client.approve_send(rid, True)
        self.assertEqual(set(ready), {'status', 'request_id'})
        result = self.client.approve_result(rid, True)
        self.assertIn('Skúšobný', result['answer'])

    def test_ready_network_reply_has_no_result(self):
        self.ready()
        pending = self.client.active
        self.assertEqual(pending['stage'], 'ready')
        first_response = self.service.pending[pending['request']['request_id']]
        self.assertIn('result', first_response)  # server only, not returned to client before second consent
        self.assertNotIn('answer', pending)

    def test_second_denial_consumes_result(self):
        rid = self.ready(); self.assertEqual(self.client.approve_result(rid, False)['status'], 'denied')
        self.assertFalse(self.service.pending)
        with self.assertRaises(BridgeError): self.client.approve_result(rid, True)

    def test_second_approval_single_use(self):
        rid = self.ready(); self.client.approve_result(rid, True)
        with self.assertRaises(BridgeError): self.client.approve_result(rid, True)

    def test_local_permission_before_prepare(self):
        self.allowed = False
        with self.assertRaises(BridgeError): self.prepare()
        self.assertFalse(self.packets)

    def test_local_permission_revoked_before_send(self):
        rid = self.prepare(); self.allowed = False
        with self.assertRaises(BridgeError): self.client.approve_send(rid, True)
        self.assertFalse(self.packets)

    def test_local_permission_revoked_before_release(self):
        rid = self.ready(); count = len(self.packets); self.allowed = False
        with self.assertRaises(BridgeError): self.client.approve_result(rid, True)
        self.assertEqual(len(self.packets), count)

    def test_server_stranger_rejected(self):
        self.policy[self.device]['profile'] = 'STRANGER'
        with self.assertRaises(BridgeError): self.client.approve_send(self.prepare(), True)
        self.assertFalse(self.lookups)

    def test_server_restricted_rejected(self):
        self.policy[self.device]['restricted'] = True
        with self.assertRaises(BridgeError): self.client.approve_send(self.prepare(), True)
        self.assertFalse(self.lookups)

    def test_server_permission_absent_rejected(self):
        self.policy[self.device]['permissions'] = []
        with self.assertRaises(BridgeError): self.client.approve_send(self.prepare(), True)

    def test_server_permission_revoked_after_ready(self):
        rid = self.ready(); self.policy[self.device]['permissions'] = []
        with self.assertRaises(BridgeError): self.client.approve_result(rid, True)

    def test_first_consent_expiry(self):
        rid = self.prepare(); self.time.value += 60
        with self.assertRaises(BridgeError): self.client.approve_send(rid, True)
        self.assertFalse(self.packets)

    def test_second_consent_expiry(self):
        rid = self.ready(); self.time.value += 60
        with self.assertRaises(BridgeError): self.client.approve_result(rid, True)

    def test_server_expiry_independent_of_client(self):
        rid = self.ready(); active = copy.deepcopy(self.client.active); self.time.value += 61
        with self.assertRaises(BridgeError): self.service.handle(self.raw('result', active['request'], receipt=active['receipt']))

    def test_new_local_request_invalidates_old_approval(self):
        rid = self.prepare(); self.prepare('ďalšia téma')
        with self.assertRaises(BridgeError): self.client.approve_send(rid, True)

    def test_new_server_request_invalidates_old_receipt(self):
        rid = self.ready(); old = copy.deepcopy(self.client.active)
        next_id = self.prepare('ďalšia téma'); self.client.approve_send(next_id, True)
        with self.assertRaises(BridgeError): self.service.handle(self.raw('result', old['request'], receipt=old['receipt']))

    def test_session_binding(self):
        self.ready(); old = copy.deepcopy(self.client.active); old['request']['session_id'] = str(uuid.uuid4())
        with self.assertRaises(BridgeError): self.service.handle(self.raw('result', old['request'], receipt=old['receipt']))

    def test_entity_binding(self):
        self.ready(); old = copy.deepcopy(self.client.active); old['request']['entity'] = 'iný údaj'
        with self.assertRaises(BridgeError): self.service.handle(self.raw('result', old['request'], receipt=old['receipt']))

    def test_action_and_target_allowlist(self):
        self.prepare(); request = copy.deepcopy(self.client.active['request'])
        for field, value in [('action','file.write'),('target','OTHER_BETA')]:
            changed = dict(request); changed[field] = value
            with self.assertRaises(BridgeError): self.service.handle(self.raw('request', changed))
        self.assertFalse(self.lookups)

    def test_cross_device_receipt(self):
        self.ready(); old = copy.deepcopy(self.client.active); other = str(uuid.uuid4()); key = secrets.token_hex(32)
        self.policy[other] = {**self.policy[self.device], 'key': key}
        old['request']['device_id'] = other
        with self.assertRaises(BridgeError): self.service.handle(self.raw('result', old['request'], receipt=old['receipt'], device=other, key=key))

    def test_wrong_signature(self):
        self.ready(); packet = copy.deepcopy(self.packets[-1]); packet['signature'] = '0' * 64
        with self.assertRaises(BridgeError): self.service.handle(packet)

    def test_request_tampering(self):
        self.ready(); packet = copy.deepcopy(self.packets[-1]); packet['message']['body']['request']['entity'] = 'tampered'
        with self.assertRaises(BridgeError): self.service.handle(packet)

    def test_nonce_replay(self):
        self.ready()
        with self.assertRaises(BridgeError): self.service.handle(self.packets[-1])

    def test_request_id_replay_fresh_nonce(self):
        self.ready(); old = copy.deepcopy(self.client.active)
        with self.assertRaises(BridgeError): self.service.handle(self.raw('request', old['request']))

    def test_server_restart_invalidates_receipt(self):
        rid = self.ready(); self.service.boot = secrets.token_hex(24)
        with self.assertRaises(BridgeError): self.client.approve_result(rid, True)

    def test_old_second_approval_not_restored_after_client_restart(self):
        rid = self.ready(); new = ConsentClient(self.credentials, lambda: True, self.transport, self.time, self.time)
        with self.assertRaises(BridgeError): new.approve_result(rid, True)

    def test_wrong_receipt(self):
        self.ready(); old = copy.deepcopy(self.client.active)
        with self.assertRaises(BridgeError): self.service.handle(self.raw('result', old['request'], receipt='bad'))

    def test_raw_request_without_approval(self):
        self.prepare(); request = copy.deepcopy(self.client.active['request'])
        result = self.service.handle(self.raw('request', request, approved=False))['message']['result']
        self.assertEqual(result['status'], 'denied'); self.assertFalse(self.lookups)

    def test_invalid_consent_type(self):
        rid = self.prepare()
        with self.assertRaises(BridgeError): self.client.approve_send(rid, 'YES')
        self.assertFalse(self.packets)

    def test_audit_has_no_query_result_or_secret(self):
        rid = self.ready(); self.client.approve_result(rid, True)
        text = json.dumps(self.audit, ensure_ascii=False)
        for secret in [self.key, 'testovací údaj', 'Skúšobný výsledok']:
            self.assertNotIn(secret, text)
        self.assertEqual(self.audit[-1]['decision'], 'released')

    def test_client_verifies_response_signature(self):
        original = self.client.transport
        def fake(packet):
            response = original(packet); response['signature'] = '0' * 64; return response
        self.client.transport = fake
        with self.assertRaises(BridgeError): self.client.approve_send(self.prepare(), True)

    def test_response_from_another_request_rejected(self):
        captured = []
        original = self.client.transport
        def capture(packet):
            response = original(packet); captured.append(response); return response
        self.client.transport = capture; self.ready()
        self.client.transport = lambda packet: captured[0]
        with self.assertRaises(BridgeError): self.client.approve_result(self.client.active['request']['request_id'], True)

    def test_bounded_store(self):
        self.service.nonces = {(self.device, str(uuid.uuid4())): 2000 for _ in range(1024)}
        with self.assertRaises(BridgeError): self.client.approve_send(self.prepare(), True)


if __name__ == '__main__':
    unittest.main(verbosity=2)

