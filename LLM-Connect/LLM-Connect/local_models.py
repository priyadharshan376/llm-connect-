"""Connect to an OpenAI-compatible server on this computer only."""
import http.client
import json
from urllib.parse import urlsplit


def address(value):
    parts = urlsplit(value or 'http://127.0.0.1:1234/v1')
    if (parts.scheme != 'http' or parts.hostname not in ('localhost', '127.0.0.1', '::1')
            or parts.username or parts.password or parts.query or parts.fragment
            or parts.path.rstrip('/') not in ('', '/v1')):
        raise ValueError('Use a local HTTP address such as http://127.0.0.1:1234/v1.')
    port = parts.port if parts.port is not None else 1234
    if not 1 <= port <= 65535:
        raise ValueError('Invalid port.')
    return ('::1' if parts.hostname == '::1' else '127.0.0.1'), port


def request(base, path, token='', payload=None, timeout=30):
    host, port = address(base)
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    headers = {'Accept': 'application/json'}
    if token:
        if not isinstance(token, str) or '\n' in token or '\r' in token:
            raise ValueError('Invalid API key.')
        headers['Authorization'] = 'Bearer ' + token
    body = None
    if payload is not None:
        body = json.dumps(payload).encode()
        headers['Content-Type'] = 'application/json'
    try:
        conn.request('POST' if body is not None else 'GET', '/v1/' + path, body, headers)
        response = conn.getresponse()
        if response.status != 200:
            response.close()
            raise ValueError(f'Local model server returned HTTP {response.status}.')
        return conn, response
    except BaseException:
        conn.close()
        raise


def models(base, token=''):
    conn, response = request(base, 'models', token)
    try:
        data = json.loads(response.read(1_000_000))
        return [{'name': item['id']} for item in data.get('data', [])
                if isinstance(item, dict) and isinstance(item.get('id'), str) and item['id']]
    finally:
        conn.close()


def chat(base, token, model, messages, temperature):
    return request(base, 'chat/completions', token, {'model': model, 'messages': messages,
                   'temperature': temperature, 'stream': True}, timeout=600)


def events(conn, response):
    """Translate SSE chat chunks to DAM's Ollama-style NDJSON."""
    finished = False
    try:
        for line in response:
            line = line.decode('utf-8', errors='replace').strip()
            if not line.startswith('data:'):
                continue
            data = line[5:].strip()
            if data == '[DONE]':
                finished = True
                break
            item = json.loads(data)
            if item.get('error'):
                yield json.dumps({'error': 'Local model server reported an error.'}).encode() + b'\n'
                return
            for choice in item.get('choices', [])[:1]:
                delta = choice.get('delta') or {}
                yield json.dumps({'message': {'content': delta.get('content') or '',
                    'thinking': delta.get('reasoning_content') or ''}, 'done': False}).encode() + b'\n'
                if choice.get('finish_reason'):
                    finished = True
        if finished:
            yield b'{"done":true}\n'
        else:
            yield b'{"error":"Local model stream ended early."}\n'
    finally:
        conn.close()
