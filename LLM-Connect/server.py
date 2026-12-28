"""Loopback-only web UI for a local Ollama instance. No external packages needed."""
import json
import http.client
import mimetypes
import os
import socket
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from web_search import search as search_web
import local_models
import agent_tools

ROOT = Path(__file__).resolve().parent / 'static'
OLLAMA = 'http://127.0.0.1:11434'
PORT = 8765
BUILD = 'dam-workspace-4'

def agent_schema():
    fields = {
        'list_files': {'path': {'type': 'string'}},
        'read_file': {'path': {'type': 'string'}, 'start_line': {'type': 'integer'}},
        'edit_file': {'path': {'type': 'string'}, 'old_text': {'type': 'string'}, 'new_text': {'type': 'string'}},
        'write_file': {'path': {'type': 'string'}, 'content': {'type': 'string'}},
        'run_command': {'argv': {'type': 'array', 'items': {'type': 'string'}}},
        'web_search': {'query': {'type': 'string'}}, 'finish': {'answer': {'type': 'string'}}
    }
    return {'anyOf': [
        {'type': 'object', 'properties': {'action': {'type': 'string', 'enum': [name]}, **props},
         'required': ['action', *props], 'additionalProperties': False}
        for name, props in fields.items()
    ]}


AGENT_SCHEMA = agent_schema()


class LocalServer(ThreadingHTTPServer):
    # Windows otherwise permits two processes to listen on the same port.
    allow_reuse_address = os.name != 'nt'

    def server_bind(self):
        if os.name == 'nt' and hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def send_bytes(self, status, data, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def json_response(self, status, obj):
        self.send_bytes(status, json.dumps(obj).encode(), 'application/json; charset=utf-8')

    def stream_response(self, upstream):
        self.send_response(200)
        self.send_header('Content-Type', 'application/x-ndjson; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Connection', 'close')
        self.end_headers()
        try:
            for line in upstream:
                self.wfile.write(line)
                self.wfile.flush()
        except (OSError, ValueError, http.client.HTTPException):
            try:
                self.wfile.write(b'{"error":"Model stream was interrupted. Please retry."}\n')
                self.wfile.flush()
            except OSError:
                pass
        finally:
            self.close_connection = True
            if hasattr(upstream, 'close'):
                upstream.close()

    def allowed(self):
        host = self.headers.get('Host', '')
        origin = self.headers.get('Origin')
        return host in (f'127.0.0.1:{PORT}', f'localhost:{PORT}') and (
            not origin or origin in (f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}'))

    def do_GET(self):
        if not self.allowed():
            self.json_response(403, {'error': 'Local access only.'})
            return
        if self.path == '/api/health':
            self.json_response(200, {'app': 'DAM', 'build': BUILD, 'port': PORT})
            return
        if self.path == '/api/models':
            try:
                with urllib.request.urlopen(OLLAMA + '/api/tags', timeout=5) as res:
                    self.json_response(200, json.load(res))
            except (OSError, ValueError) as exc:
                self.json_response(503, {'error': 'Ollama is unavailable. Start Ollama and retry.'})
            return
        name = {'/': 'index.html', '/app.js': 'app.js', '/agent.js': 'agent.js', '/style.css': 'style.css', '/logo.png': 'logo.png'}.get(self.path)
        if not name:
            self.json_response(404, {'error': 'Not found'})
            return
        self.send_bytes(200, (ROOT / name).read_bytes(), (mimetypes.guess_type(name)[0] or 'text/plain') + '; charset=utf-8')

    def do_POST(self):
        if not self.allowed() or self.path not in ('/api/chat', '/api/search', '/api/connect',
                                                   '/api/agent/project', '/api/agent/tool', '/api/agent/approve',
                                                   '/api/agent/sample', '/api/agent/create-project'):
            self.json_response(403, {'error': 'Local access only.'})
            return
        if self.path.startswith('/api/agent/'):
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 1_000_000:
                    raise ValueError('Invalid agent request size.')
                body = json.loads(self.rfile.read(length))
                if self.path == '/api/agent/sample':
                    result = agent_tools.create_sample()
                elif self.path == '/api/agent/create-project':
                    result = agent_tools.create_project(body.get('title', ''))
                elif self.path == '/api/agent/project':
                    result = {'root': str(agent_tools.project(body.get('root')))}
                elif self.path == '/api/agent/tool':
                    result = agent_tools.tool(body)
                else:
                    result = agent_tools.approve(body.get('token'))
                self.json_response(200, result)
            except (ValueError, TypeError, AttributeError, OSError, UnicodeError, OverflowError) as exc:
                self.json_response(400, {'error': str(exc)})
            return
        if self.path == '/api/connect':
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 8192:
                    raise ValueError('Invalid connection settings.')
                body = json.loads(self.rfile.read(length))
                provider = body.get('provider', 'ollama')
                if provider == 'ollama':
                    with urllib.request.urlopen(OLLAMA + '/api/tags', timeout=5) as res:
                        result = json.load(res)
                elif provider == 'openai':
                    result = {'models': local_models.models(body.get('base_url'), body.get('token', ''))}
                else:
                    raise ValueError('Unknown provider.')
                self.json_response(200, result)
            except (ValueError, TypeError, AttributeError) as exc:
                self.json_response(400, {'error': str(exc)})
            except (OSError, http.client.HTTPException):
                self.json_response(503, {'error': 'Cannot connect to the local model server.'})
            return
        if self.path == '/api/search':
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 2048:
                    raise ValueError('Invalid search request.')
                body = json.loads(self.rfile.read(length))
                query = body.get('query')
                if not isinstance(query, str):
                    raise ValueError('Enter a search query.')
                self.json_response(200, {'results': search_web(query)})
            except (ValueError, TypeError, AttributeError) as exc:
                self.json_response(400, {'error': str(exc)})
            except (OSError, ET.ParseError):
                self.json_response(503, {'error': 'Web search is unavailable. Check your internet connection and retry.'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 2_000_000:
                raise ValueError('Request is empty or too large.')
            body = json.loads(self.rfile.read(length))
            model = body.get('model')
            messages = body.get('messages')
            if not isinstance(model, str) or not model or not isinstance(messages, list) or not messages:
                raise ValueError('A model and messages are required.')
            if any(not isinstance(m, dict) or m.get('role') not in ('system', 'user', 'assistant') or not isinstance(m.get('content'), str) for m in messages):
                raise ValueError('Invalid messages.')
            context = max(1024, min(16384, int(body.get('context', 4096))))
            temperature = max(0, min(2, float(body.get('temperature', 0.6))))
            provider = body.get('provider', 'ollama')
            if provider not in ('ollama', 'openai'):
                raise ValueError('Unknown provider.')
            request_body = {'model': model, 'messages': messages, 'stream': True,
                            'options': {'num_ctx': context, 'temperature': temperature}}
            if body.get('agent_format') is True:
                request_body['format'] = AGENT_SCHEMA
            # Omit think in Thinking mode so each model can use its default.
            if body.get('fast_mode') is True:
                request_body['think'] = False
            payload = json.dumps(request_body).encode()
        except (ValueError, TypeError, AttributeError) as exc:
            self.json_response(400, {'error': str(exc)})
            return
        if provider == 'openai':
            try:
                conn, response = local_models.chat(body.get('base_url'), body.get('token', ''), model, messages, temperature)
            except (ValueError, TypeError) as exc:
                self.json_response(400, {'error': str(exc)})
                return
            except (OSError, http.client.HTTPException):
                self.json_response(503, {'error': 'Cannot connect to the local model server.'})
                return
            self.stream_response(local_models.events(conn, response))
            return
        req = urllib.request.Request(OLLAMA + '/api/chat', data=payload, headers={'Content-Type': 'application/json'})
        try:
            upstream = urllib.request.urlopen(req, timeout=600)
        except urllib.error.HTTPError as exc:
            self.json_response(exc.code, {'error': exc.read().decode(errors='replace')})
            return
        except OSError:
            self.json_response(503, {'error': 'Cannot reach Ollama. Start it and retry.'})
            return
        with upstream:
            self.stream_response(upstream)

    def log_message(self, format, *args):
        pass


def current_build(port):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
    try:
        conn.request('GET', '/api/health')
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(4096)).get('build') == BUILD
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def main():
    global PORT
    first_port = PORT
    server = None
    for candidate in range(first_port, first_port + 10):
        try:
            server = LocalServer(('127.0.0.1', candidate), Handler)
            PORT = candidate
            break
        except OSError:
            if current_build(candidate):
                print(f'This DAM build is already running at http://127.0.0.1:{candidate}')
                if '--no-browser' not in sys.argv:
                    webbrowser.open(f'http://127.0.0.1:{candidate}')
                return
    if server is None:
        print('No available DAM port in the range 8765–8774.')
        return
    if PORT != first_port:
        print(f'Port {first_port} is occupied by another or older instance. Using {PORT}.')
        print('Browser history is stored separately for each port.')
    print(f'DAM is running at http://127.0.0.1:{PORT}')
    print('Keep this window open. Press Ctrl+C to stop.')
    if '--no-browser' not in sys.argv:
        threading.Timer(0.7, lambda: webbrowser.open(f'http://127.0.0.1:{PORT}')).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
