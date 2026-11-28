"""Opt-in authenticated loopback bridge; no old unauthenticated endpoint."""
import json
import os
from pathlib import Path
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from gama_bridge_protocol import BridgeError, BridgeService, canonical


def create_server(runtime, config_file, port=8766, audit_file=None):
    config_file = Path(config_file)

    def devices():
        if config_file.stat().st_size > 65536:
            raise BridgeError('invalid_pairing')
        data = json.loads(config_file.read_text(encoding='utf-8-sig'))
        if not isinstance(data, dict) or data.get('enabled') is not True or not isinstance(data.get('devices'), dict):
            raise BridgeError('bridge_disabled')
        return data['devices']

    devices()

    def lookup(entity):
        with runtime.inspektor_general.lock:
            previous = runtime.kg
            try:
                runtime.kg = runtime.kg_sk
                answer = runtime._lookup_local_entity_facts(entity, is_en=False)
            finally:
                runtime.kg = previous
        if answer is not None and (not isinstance(answer, str) or len(answer.encode('utf-8')) > 20000):
            raise BridgeError('result_too_large')
        return answer

    def audit(event):
        if audit_file is not None:
            path = Path(audit_file)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(event, ensure_ascii=False) + '\n')

    service = BridgeService(lookup, devices, audit)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.0'

        def setup(self):
            super().setup()
            self.connection.settimeout(2)

        def log_message(self, *args):
            pass

        def reply(self, code, payload):
            raw = canonical(payload)
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Connection', 'close')
            self.end_headers()
            self.wfile.write(raw)
            self.close_connection = True

        def do_GET(self):
            self.reply(405, {'status': 'rejected'})

        def do_POST(self):
            expected = f'127.0.0.1:{self.server.server_port}'
            if (self.path != '/v2/gama' or self.headers.get_all('Host') != [expected]
                    or self.headers.get('Origin') is not None
                    or self.headers.get('Transfer-Encoding') is not None
                    or self.headers.get('Content-Type') != 'application/json'
                    or len(self.headers.get_all('Content-Length', [])) != 1):
                self.reply(400, {'status': 'rejected'})
                return
            try:
                length = int(self.headers['Content-Length'])
                if not 0 < length <= 16384:
                    raise BridgeError('invalid_length')
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise BridgeError('incomplete_body')
                response = service.handle(json.loads(raw))
                self.reply(200, response)
            except (BridgeError, OSError, ValueError, TypeError, KeyError):
                self.reply(403, {'status': 'rejected'})
            except Exception:
                self.reply(500, {'status': 'unavailable'})

    server = HTTPServer(('127.0.0.1', port), Handler)
    server.service = service
    return server


def start_configured_bridge(runtime):
    root = Path(__file__).resolve().parent
    config = Path(os.environ.get('SIRIUS_BETA_PAIRING_FILE', str(root / 'private-data' / 'gama-bridge.json')))
    if not config.is_file():
        return None
    server = create_server(runtime, config, audit_file=root / 'private-data' / 'gama-bridge-audit.jsonl')
    threading.Thread(target=server.serve_forever, name='SiriusGamaBridge', daemon=True).start()
    return server
