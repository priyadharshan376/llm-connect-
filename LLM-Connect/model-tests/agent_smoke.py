"""Optional local Ollama smoke test. Only edits a temporary test project."""
import argparse
import json
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import agent_tools


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', default='qwen3.5:4b')
    args = parser.parse_args()
    script = (ROOT / 'static/agent.js').read_text(encoding='utf-8')
    protocol = re.search(r'const agentProtocol = `(.*?)`;', script, re.S).group(1)
    with tempfile.TemporaryDirectory() as temp:
        project = Path(temp) / 'project'
        project.mkdir()
        file = project / 'hello.txt'
        file.write_text('Hello world\n', encoding='utf-8')
        messages = [{'role': 'system', 'content': protocol}, {'role': 'user',
                     'content': 'Read hello.txt, change world to Java, then finish.'}]
        for step in range(10):
            payload = json.dumps({'model': args.model, 'messages': messages, 'stream': False,
                                  'think': False, 'options': {'temperature': 0.2, 'num_ctx': 4096,
                                                              'num_predict': 1024}}).encode()
            req = urllib.request.Request('http://127.0.0.1:11434/api/chat', data=payload,
                                         headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=600) as response:
                text = json.load(response)['message']['content'].strip()
            clean = re.sub(r'^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$', '', text)
            try:
                action = json.loads(clean)
            except ValueError:
                print('Invalid JSON at step', step + 1)
                return 1
            print('Step', step + 1, action.get('action'), flush=True)
            if action.get('action') == 'finish':
                ok = file.read_text(encoding='utf-8').strip() == 'Hello Java'
                print('Expected file change:', ok)
                return 0 if ok else 1
            # Never execute commands or searches proposed by a model in this test.
            if action.get('action') not in ('list_files', 'read_file', 'edit_file', 'write_file'):
                result = {'error': 'Action denied in smoke test.'}
            else:
                try:
                    result = agent_tools.tool({**action, 'root': str(project)})
                    if result.get('approval_required'):
                        result = agent_tools.approve(result['token'])
                except (ValueError, OSError) as exc:
                    result = {'error': str(exc)}
            messages.extend([{'role': 'assistant', 'content': text},
                             {'role': 'user', 'content': 'Action result: ' + json.dumps(result)}])
        print('Step limit reached.')
        return 1


if __name__ == '__main__':
    sys.exit(main())
