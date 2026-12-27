"""Exercise DAM's chat API with the same Java task on each installed model."""
import argparse
import json
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from compare import PROMPT, HARNESS

MODELS = ('qwen3.5:4b', 'qwen2.5-coder:7b')
ROOT = Path(__file__).resolve().parent / 'dam-integration-results'


def request(base, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    return urllib.request.urlopen(urllib.request.Request(base + path, data=data,
        headers={'Content-Type': 'application/json'}), timeout=900)


def generate(base, model):
    folder = ROOT / model.replace(':', '-')
    folder.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    first = None
    content = []
    final = None
    with request(base, '/api/chat', {'model': model, 'messages': [
        {'role': 'system', 'content': 'You are a helpful coding assistant.'},
        {'role': 'user', 'content': PROMPT}], 'context': 4096,
        'temperature': 0.2, 'fast_mode': True}) as response:
        for line in response:
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get('error'):
                raise RuntimeError(event['error'])
            token = event.get('message', {}).get('content', '')
            if token:
                first = first or time.monotonic() - start
                content.append(token)
            if event.get('done'):
                final = event
    if final is None:
        raise RuntimeError('Stream ended before the completion marker')
    response_text = ''.join(content)
    fenced = re.search(r'```(?:java)?\s*\n(.*?)```', response_text, re.S)
    code = fenced.group(1) if fenced else response_text.strip()
    (folder / 'response.txt').write_text(response_text, encoding='utf-8')
    (folder / 'Library.java').write_text(code, encoding='utf-8')
    (folder / 'Check.java').write_text(HARNESS, encoding='utf-8')
    result = {'model': model, 'seconds': round(time.monotonic() - start, 2),
              'first_content_seconds': round(first, 2) if first else None,
              'tokens': final.get('eval_count'), 'eval_duration_ns': final.get('eval_duration'),
              'finish': final.get('done_reason')}
    (folder / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result), flush=True)


def evaluate(model):
    folder = ROOT / model.replace(':', '-')
    result = json.loads((folder / 'result.json').read_text(encoding='utf-8'))
    compiled = subprocess.run(['javac', '-proc:none', 'Library.java', 'Check.java'], cwd=folder,
                              capture_output=True, text=True, timeout=30)
    result['compile_exit'] = compiled.returncode
    if compiled.returncode:
        result['compiler'] = compiled.stderr[:2500]
    else:
        test = subprocess.run(['java', '-cp', '.', 'Check'], cwd=folder,
                              capture_output=True, text=True, timeout=30)
        result.update(test_exit=test.returncode, passes=test.stdout.count('PASS '),
                      output=(test.stdout + test.stderr)[-2500:])
    (folder / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', default='http://127.0.0.1:8765')
    parser.add_argument('--evaluate', action='store_true')
    args = parser.parse_args()
    for model in MODELS:
        if args.evaluate:
            evaluate(model)
        else:
            generate(args.base, model)
