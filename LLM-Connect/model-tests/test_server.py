"""Local server regression tests. No Ollama or internet connection required."""
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


class BrokenStream(io.BytesIO):
    def __iter__(self):
        yield b'{"message":{"content":"partial"},"done":false}\n'
        raise OSError('connection lost')


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        cls.old_port = server.PORT
        server.PORT = cls.httpd.server_port
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        server.PORT = cls.old_port

    def post(self, path, body, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', server.PORT, timeout=5)
        conn.request('POST', path, json.dumps(body), {'Content-Type': 'application/json', **(headers or {})})
        response = conn.getresponse()
        status, data = response.status, response.read()
        conn.close()
        return status, data

    def test_invalid_chat(self):
        self.assertEqual(self.post('/api/chat', {})[0], 400)

    def test_foreign_origin(self):
        self.assertEqual(self.post('/api/chat', {}, {'Origin': 'https://example.com'})[0], 403)

    def test_invalid_search(self):
        self.assertEqual(self.post('/api/search', {'query': ''})[0], 400)

    def test_agent_project_and_approval(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'project'
            root.mkdir()
            status, data = self.post('/api/agent/project', {'root': str(root)})
            self.assertEqual(status, 200)
            status, data = self.post('/api/agent/tool', {'root': str(root), 'action': 'write_file',
                                                        'path': 'hello.txt', 'content': 'hello'})
            self.assertEqual(status, 200)
            proposal = json.loads(data)
            self.assertFalse((root / 'hello.txt').exists())
            self.assertEqual(self.post('/api/agent/approve', {'token': proposal['token']})[0], 200)
            self.assertEqual((root / 'hello.txt').read_text(), 'hello')

    def test_successful_stream(self):
        stream = io.BytesIO(b'{"message":{"content":"ok"},"done":true}\n')
        with patch.object(server.urllib.request, 'urlopen', return_value=stream):
            status, data = self.post('/api/chat', {'model': 'test', 'messages': [{'role': 'user', 'content': 'hi'}]})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(data)['done'])

    def test_agent_requests_structured_output(self):
        stream = io.BytesIO(b'{"message":{"content":"ok"},"done":true}\n')
        with patch.object(server.urllib.request, 'urlopen', return_value=stream) as upstream:
            status, _ = self.post('/api/chat', {'model': 'test', 'agent_format': True,
                'messages': [{'role': 'user', 'content': 'Create a file'}]})
        self.assertEqual(status, 200)
        payload = json.loads(upstream.call_args.args[0].data)
        self.assertEqual(payload['format'], server.AGENT_SCHEMA)
        variants = payload['format']['anyOf']
        write = next(v for v in variants if v['properties']['action']['enum'] == ['write_file'])
        self.assertIn('content', write['required'])

    def test_interrupted_stream_reports_error(self):
        with patch.object(server.urllib.request, 'urlopen', return_value=BrokenStream()):
            status, data = self.post('/api/chat', {'model': 'test', 'messages': [{'role': 'user', 'content': 'hi'}]})
        events = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(status, 200)
        self.assertEqual(events[0]['message']['content'], 'partial')
        self.assertIn('error', events[-1])


if __name__ == '__main__':
    unittest.main()
