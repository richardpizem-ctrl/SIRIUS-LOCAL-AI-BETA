"""Authenticated, two-consent protocol for the same-PC GAMA/BETA preview.

Pairing proves possession of a local secret, not the identity of a human.
Never bind this HTTP preview to a LAN interface.
"""
import hashlib
import hmac
import json
import math
import secrets
import threading
import time
import uuid

VERSION = 2
ACTION = 'kg.read.sk'
TARGET = 'BETA_LOCAL_KG'
TTL = 60
LIMIT = 1024


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def valid_key(key):
    return isinstance(key, str) and len(key) == 64 and all(c in '0123456789abcdef' for c in key)


def signature(key, value):
    return hmac.new(bytes.fromhex(key), canonical(value), hashlib.sha256).hexdigest()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def identifier(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


class BridgeError(ValueError):
    pass


class BridgeService:
    def __init__(self, lookup, devices, audit=None, wall=time.time, clock=time.monotonic):
        self.lookup = lookup
        self.devices = devices  # callable: fresh policy on every operation
        self.audit = audit or (lambda event: None)
        self.wall, self.clock = wall, clock
        self.boot = secrets.token_hex(24)
        self.lock = threading.RLock()
        self.nonces, self.seen, self.pending, self.current = {}, {}, {}, {}

    def _policy(self, device):
        config = self.devices().get(device)
        if not isinstance(config, dict) or not valid_key(config.get('key')):
            raise BridgeError('unauthorized_device')
        return config

    @staticmethod
    def _allowed(policy):
        return (policy.get('profile') in ('OWNER', 'FAMILY')
                and policy.get('restricted') is False
                and ACTION in policy.get('permissions', []))

    def _purge(self):
        now = self.clock()
        for cache in (self.nonces, self.seen):
            for key, deadline in list(cache.items()):
                if deadline <= now:
                    del cache[key]
        for key, value in list(self.pending.items()):
            if value['deadline'] <= now:
                del self.pending[key]
        for key, rid in list(self.current.items()):
            if rid not in self.pending:
                del self.current[key]

    def _audit(self, device, rid, decision):
        # No entity names, query text, answer, keys, signatures or receipts.
        self.audit({'device_id': device, 'request_id': rid, 'decision': decision})

    def handle(self, packet):
        with self.lock:
            self._purge()
            if not isinstance(packet, dict) or set(packet) != {'message', 'signature'}:
                raise BridgeError('invalid_envelope')
            m = packet['message']
            if not isinstance(m, dict) or set(m) != {'version', 'device_id', 'nonce', 'timestamp', 'boot_id', 'op', 'body'}:
                raise BridgeError('invalid_message')
            policy = self._policy(m['device_id'])
            key = policy['key']
            if not isinstance(packet['signature'], str) or not hmac.compare_digest(packet['signature'], signature(key, m)):
                raise BridgeError('bad_signature')
            if type(m['version']) is not int or m['version'] != VERSION:
                raise BridgeError('unsupported_version')
            if not number(m['timestamp']) or abs(self.wall() - m['timestamp']) > 30 or not identifier(m['nonce']):
                raise BridgeError('stale_message')
            nonce = (m['device_id'], m['nonce'])
            if nonce in self.nonces:
                raise BridgeError('replayed_message')
            if len(self.nonces) >= LIMIT:
                raise BridgeError('busy')
            self.nonces[nonce] = self.clock() + 61
            if not self._allowed(policy):
                self._audit(m['device_id'], None, 'permission_denied')
                raise BridgeError('permission_denied')
            if m['op'] == 'hello' and m['body'] == {} and m['boot_id'] is None:
                result = {'status': 'hello', 'boot_id': self.boot}
            else:
                if m['boot_id'] != self.boot:
                    raise BridgeError('server_restarted')
                result = self._operation(m)
            response = {'version': VERSION, 'reply_to': digest(m), 'result': result}
            return {'message': response, 'signature': signature(key, response)}

    def _request(self, value, device):
        expected = {'request_id', 'session_id', 'device_id', 'action', 'target', 'entity', 'created_at', 'expires_at'}
        if not isinstance(value, dict) or set(value) != expected:
            raise BridgeError('invalid_request')
        if not identifier(value['request_id']) or not identifier(value['session_id']) or value['device_id'] != device:
            raise BridgeError('invalid_binding')
        if value['action'] != ACTION or value['target'] != TARGET:
            raise BridgeError('unsupported_action')
        if not isinstance(value['entity'], str) or not value['entity'].strip() or len(value['entity']) > 120:
            raise BridgeError('invalid_entity')
        start, end = value['created_at'], value['expires_at']
        if not number(start) or not number(end) or not 0 < end - start <= TTL or start > self.wall() + 1 or self.wall() >= end:
            raise BridgeError('consent_expired')

    def _operation(self, m):
        body = m['body']
        if not isinstance(body, dict) or set(body) != {'request', 'approved', 'receipt'} or type(body['approved']) is not bool:
            raise BridgeError('invalid_consent')
        request = body['request']
        self._request(request, m['device_id'])
        rid = request['request_id']
        scope = (m['device_id'], request['session_id'])
        if m['op'] == 'request':
            if body['receipt'] is not None:
                raise BridgeError('invalid_receipt')
            if rid in self.seen:
                raise BridgeError('replayed_request')
            if len(self.seen) >= LIMIT or len(self.pending) >= LIMIT:
                raise BridgeError('busy')
            self.seen[rid] = self.clock() + TTL + 31
            previous = self.current.pop(scope, None)
            if previous:
                self.pending.pop(previous, None)
            if not body['approved']:
                self._audit(m['device_id'], rid, 'first_denied')
                return {'status': 'denied', 'request_id': rid}
            answer = self.lookup(request['entity'])
            if self.wall() >= request['expires_at']:
                raise BridgeError('consent_expired')
            result = {'status': 'ok' if answer else 'not_found', 'answer': answer,
                      'source': 'BETA local KG', 'language': 'SK', 'request_id': rid}
            receipt = secrets.token_hex(32)
            self.pending[rid] = {'scope': scope, 'binding': digest(request), 'receipt': receipt,
                                 'deadline': self.clock() + min(TTL, request['expires_at'] - self.wall()), 'result': result}
            self.current[scope] = rid
            self._audit(m['device_id'], rid, 'result_ready')
            return {'status': 'result_ready', 'request_id': rid, 'receipt': receipt}
        if m['op'] == 'result':
            pending = self.pending.get(rid)
            if not pending or self.current.get(scope) != rid or pending['scope'] != scope or pending['binding'] != digest(request):
                raise BridgeError('unknown_or_expired_request')
            if not isinstance(body['receipt'], str) or not hmac.compare_digest(pending['receipt'], body['receipt']):
                raise BridgeError('invalid_receipt')
            del self.pending[rid]
            self.current.pop(scope, None)
            if not body['approved']:
                self._audit(m['device_id'], rid, 'second_denied')
                return {'status': 'denied', 'request_id': rid}
            self._audit(m['device_id'], rid, 'released')
            return pending['result']
        raise BridgeError('unsupported_operation')


class ConsentClient:
    def __init__(self, credentials, allowed, transport, wall=time.time, clock=time.monotonic):
        if not isinstance(credentials, dict) or not valid_key(credentials.get('key')) or not identifier(credentials.get('device_id')):
            raise BridgeError('invalid_pairing')
        self.credentials = dict(credentials)
        self.allowed, self.transport = allowed, transport
        self.wall, self.clock = wall, clock
        self.session = str(uuid.uuid4())
        self.active = None
        self.boot = None

    def cancel_local(self):
        self.active = None

    def prepare(self, entity):
        self.cancel_local()
        if not self.allowed():
            raise BridgeError('permission_denied')
        if not isinstance(entity, str) or not entity.strip() or len(entity.strip()) > 120:
            raise BridgeError('invalid_entity')
        now = self.wall()
        request = {'request_id': str(uuid.uuid4()), 'session_id': self.session,
                   'device_id': self.credentials['device_id'], 'action': ACTION, 'target': TARGET,
                   'entity': entity.strip(), 'created_at': now, 'expires_at': now + TTL}
        self.active = {'request': request, 'deadline': self.clock() + TTL, 'stage': 'prepared', 'receipt': None}
        return dict(request)

    def _active(self, request_id, stage):
        if not self.allowed():
            self.cancel_local()
            raise BridgeError('permission_denied')
        active = self.active
        if not active or active['request']['request_id'] != request_id or active['stage'] != stage:
            raise BridgeError('stale_confirmation')
        if self.clock() >= active['deadline'] or self.wall() >= active['request']['expires_at']:
            self.cancel_local()
            raise BridgeError('consent_expired')
        return active

    def _exchange(self, op, body):
        m = {'version': VERSION, 'device_id': self.credentials['device_id'], 'nonce': str(uuid.uuid4()),
             'timestamp': self.wall(), 'boot_id': None if op == 'hello' else self.boot, 'op': op, 'body': body}
        packet = {'message': m, 'signature': signature(self.credentials['key'], m)}
        response = self.transport(packet)
        if not isinstance(response, dict) or set(response) != {'message', 'signature'}:
            raise BridgeError('invalid_response')
        message = response['message']
        if (not isinstance(message, dict) or set(message) != {'version', 'reply_to', 'result'}
                or type(message['version']) is not int or message['version'] != VERSION
                or message['reply_to'] != digest(m)
                or not isinstance(response['signature'], str)
                or not hmac.compare_digest(response['signature'], signature(self.credentials['key'], message))):
            raise BridgeError('untrusted_response')
        if not isinstance(message['result'], dict):
            raise BridgeError('invalid_response')
        return message['result']

    def approve_send(self, request_id, approved):
        active = self._active(request_id, 'prepared')
        if type(approved) is not bool:
            raise BridgeError('invalid_consent')
        if not approved:
            self.cancel_local()
            return {'status': 'denied', 'request_id': request_id}
        active['stage'] = 'sending'  # a failed or uncertain send cannot be retried with the same approval
        try:
            hello = self._exchange('hello', {})
            if hello.get('status') != 'hello' or not isinstance(hello.get('boot_id'), str):
                raise BridgeError('invalid_response')
            self.boot = hello['boot_id']
            if self.clock() >= active['deadline']:
                raise BridgeError('consent_expired')
            result = self._exchange('request', {'request': active['request'], 'approved': True, 'receipt': None})
            if (set(result) != {'status', 'request_id', 'receipt'} or result['status'] != 'result_ready'
                    or result['request_id'] != request_id or not isinstance(result['receipt'], str)):
                raise BridgeError('invalid_response')
            active['receipt'] = result['receipt']
            active['stage'] = 'ready'
            return {'status': 'result_ready', 'request_id': request_id}
        except Exception:
            self.cancel_local()
            raise

    def approve_result(self, request_id, approved):
        active = self._active(request_id, 'ready')
        if type(approved) is not bool:
            raise BridgeError('invalid_consent')
        self.cancel_local()  # second approval is single use, including transport failure
        result = self._exchange('result', {'request': active['request'], 'approved': approved, 'receipt': active['receipt']})
        if result.get('request_id') != request_id or result.get('status') not in ('ok', 'not_found', 'denied'):
            raise BridgeError('invalid_response')
        if approved and result['status'] != 'denied':
            if (set(result) != {'status', 'answer', 'source', 'language', 'request_id'}
                    or result['source'] != 'BETA local KG' or result['language'] != 'SK'
                    or (result['status'] == 'ok' and not isinstance(result['answer'], str))
                    or (result['status'] == 'not_found' and result['answer'] is not None)):
                raise BridgeError('invalid_response')
        if not approved and result.get('status') != 'denied':
            raise BridgeError('invalid_response')
        return result
