"""Loopback-only web UI for a local Ollama instance. No external packages needed."""
import json
import http.client
import mimetypes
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

ROOT = Path(__file__).resolve().parent / 'static'
OLLAMA = 'http://127.0.0.1:11434'
PORT = 8765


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
        if self.path == '/api/models':
            try:
                with urllib.request.urlopen(OLLAMA + '/api/tags', timeout=5) as res:
                    self.json_response(200, json.load(res))
            except (OSError, ValueError) as exc:
                self.json_response(503, {'error': 'Ollama is unavailable. Start Ollama and retry.'})
            return
        name = {'/': 'index.html', '/app.js': 'app.js', '/style.css': 'style.css', '/logo.png': 'logo.png'}.get(self.path)
        if not name:
            self.json_response(404, {'error': 'Not found'})
            return
        self.send_bytes(200, (ROOT / name).read_bytes(), (mimetypes.guess_type(name)[0] or 'text/plain') + '; charset=utf-8')

    def do_POST(self):
        if not self.allowed() or self.path not in ('/api/chat', '/api/search', '/api/connect'):
            self.json_response(403, {'error': 'Local access only.'})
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


def main():
    try:
        server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    except OSError as exc:
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/', timeout=2) as existing:
                page = existing.read()
                if b'<title>DAM</title>' in page or b'<title>Ultron</title>' in page or b'<title>LocalCodeChat</title>' in page:
                    print('DAM is already running. Opening it in your browser.')
                    webbrowser.open(f'http://127.0.0.1:{PORT}')
                    return
        except OSError:
            pass
        print(f'Cannot start on port {PORT}: {exc}')
        return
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
