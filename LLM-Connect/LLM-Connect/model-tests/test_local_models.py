"""Exercise the OpenAI-compatible adapter against a local mock server."""
import http.client
import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_models
import server


class MockModel(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == '/v1/models' else 404)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"test-model"}]}')

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(200 if self.path == '/v1/chat/completions' and data['model'] == 'test-model' else 400)
        self.end_headers()
        self.wfile.write(b'data: {"choices":[{"delta":{"content":"Hello"},"finish_reason":null}]}\n\n'
                         b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n')

    def log_message(self, *args):
        pass


class AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = ThreadingHTTPServer(('127.0.0.1', 0), MockModel)
        cls.dam = ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        cls.old_port = server.PORT
        server.PORT = cls.dam.server_port
        cls.threads = []
        for service in (cls.model, cls.dam):
            thread = threading.Thread(target=service.serve_forever, daemon=True)
            thread.start()
            cls.threads.append(thread)
        cls.base = f'http://127.0.0.1:{cls.model.server_port}/v1'

    @classmethod
    def tearDownClass(cls):
        for service in (cls.model, cls.dam):
            service.shutdown()
            service.server_close()
        for thread in cls.threads:
            thread.join()
        server.PORT = cls.old_port

    def post(self, path, body):
        conn = http.client.HTTPConnection('127.0.0.1', server.PORT, timeout=5)
        conn.request('POST', path, json.dumps(body), {'Content-Type': 'application/json'})
        response = conn.getresponse()
        status, data = response.status, response.read()
        conn.close()
        return status, data

    def test_reject_nonlocal_addresses(self):
        for url in ('https://example.com/v1', 'http://192.168.1.1/v1', 'http://localhost.evil/v1',
                    'http://user@localhost/v1', 'http://localhost:0/v1'):
            with self.assertRaises(ValueError):
                local_models.address(url)

    def test_connect(self):
        status, data = self.post('/api/connect', {'provider': 'openai', 'base_url': self.base})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)['models'], [{'name': 'test-model'}])

    def test_chat_stream(self):
        status, data = self.post('/api/chat', {'provider': 'openai', 'base_url': self.base,
            'model': 'test-model', 'messages': [{'role': 'user', 'content': 'Hi'}]})
        events = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(status, 200)
        self.assertEqual(events[0]['message']['content'], 'Hello')
        self.assertTrue(events[-1]['done'])


if __name__ == '__main__':
    unittest.main()
