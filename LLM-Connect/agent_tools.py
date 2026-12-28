"""Project-scoped tools with explicit, one-use approval for side effects."""
import difflib
import hashlib
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from web_search import search

_pending = {}
_lock = threading.Lock()
_MAX_FILE = 200_000
_SKIP = {'.git', '.venv', 'node_modules', '__pycache__', '.ssh', '.aws', '.npmrc',
         '.pypirc', 'id_rsa', 'id_ed25519', 'credentials.json'}


def create_project(title=''):
    """Create an isolated folder for a new agent conversation."""
    if not isinstance(title, str):
        raise ValueError('Invalid project title.')
    slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:40].strip('-') or 'project'
    base = Path.home() / 'DAM-Projects'
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=slug + '-', dir=base))
    return {'root': str(folder.resolve())}


def create_sample():
    """Create a fresh copy only when the user requests the sample."""
    source = Path(__file__).resolve().parent / 'examples' / 'java-counter'
    base = Path.home() / 'DAM-Samples'
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='java-counter-', dir=base))
    for name in ('Counter.java', 'CounterTest.java', 'README.md'):
        shutil.copyfile(source / name, folder / name)
    return {'root': str(folder), 'prompt': 'Inspect this Java project, fix the failing counter test, and propose commands to compile and run the test.'}


def project(value):
    if not isinstance(value, str) or not value:
        raise ValueError('Select an absolute project folder first.')
    root = Path(value).expanduser()
    if not root.is_absolute():
        raise ValueError('Use an absolute project folder path.')
    root = root.resolve(strict=True)
    if not root.is_dir() or root == root.parent or root == Path.home().resolve():
        raise ValueError('Choose a project subfolder, not a drive or home directory.')
    return root


def target(root, value, allow_root=False):
    if not isinstance(value, str) or not value or Path(value).is_absolute() or '..' in Path(value).parts:
        raise ValueError('Use a relative path inside the project.')
    path = (root / value).resolve()
    if not path.is_relative_to(root) or (path == root and not allow_root):
        raise ValueError('Path is outside the project or refers to the project root.')
    parts = path.relative_to(root).parts
    if any(p.lower() in _SKIP or p.lower().startswith('.env') or
           p.lower().endswith(('.pem', '.key', '.p12', '.pfx')) for p in parts):
        raise ValueError('This path is excluded from agent file access.')
    return path


def digest(path):
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > _MAX_FILE:
        raise ValueError('File is too large or is not a regular file.')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_text(path):
    digest(path)
    if not path.is_file():
        raise ValueError('File not found.')
    text = path.read_bytes().decode('utf-8')
    if '\0' in text:
        raise ValueError('Binary files are not supported.')
    return text


def tool(body):
    root = project(body.get('root'))
    action = body.get('action')
    if action == 'list_files':
        folder = target(root, body.get('path') or '.', allow_root=True)
        if not folder.is_dir():
            raise ValueError('Folder not found.')
        entries = []
        for entry in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            try:
                target(root, str(entry.relative_to(root)), allow_root=True)
            except ValueError:
                continue
            entries.append({'name': entry.name, 'directory': entry.is_dir()})
            if len(entries) >= 200:
                break
        return {'entries': entries, 'limit': 200}
    if action == 'read_file':
        path = target(root, body.get('path'))
        lines = read_text(path).splitlines(keepends=True)
        start = max(1, int(body.get('start_line', 1)))
        end = start + 199
        return {'path': str(path.relative_to(root)), 'start_line': start, 'total_lines': len(lines),
                'content': ''.join(lines[start-1:end])[:24000]}
    if action in ('write_file', 'edit_file'):
        path = target(root, body.get('path'))
        before = read_text(path) if path.exists() else ''
        if action == 'edit_file':
            old, new = body.get('old_text'), body.get('new_text')
            if not isinstance(old, str) or not old or not isinstance(new, str):
                raise ValueError('Provide old_text and new_text.')
            if before.count(old) != 1:
                raise ValueError('old_text must match exactly once in the file.')
            content = before.replace(old, new, 1)
        else:
            content = body.get('content')
        if not isinstance(content, str) or len(content.encode('utf-8')) > _MAX_FILE or '\0' in content:
            raise ValueError('Provide UTF-8 text under 200 KB.')
        old_hash = digest(path)
        diff = ''.join(difflib.unified_diff(before.splitlines(keepends=True),
                       content.splitlines(keepends=True), fromfile='a/' + str(path.relative_to(root)),
                       tofile='b/' + str(path.relative_to(root))))
        return propose(root, 'write_file', {'path': str(path.relative_to(root)), 'content': content, 'hash': old_hash},
                       diff or '(No text changes)')
    if action == 'run_command':
        argv = body.get('argv')
        if (not isinstance(argv, list) or not 1 <= len(argv) <= 40 or
                any(not isinstance(a, str) or not a or '\0' in a or len(a) > 4000 for a in argv)):
            raise ValueError('Provide a nonempty argument list.')
        return propose(root, action, {'argv': argv}, 'Arguments: ' + repr(argv) + '\nWorking directory: ' + str(root))
    if action == 'web_search':
        query = body.get('query')
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 300:
            raise ValueError('Search query must be 1–300 characters.')
        return propose(root, action, {'query': query.strip()}, 'Send this query to web search providers:\n' + query.strip())
    raise ValueError('Unknown agent action.')


def propose(root, action, data, preview):
    token = secrets.token_urlsafe(24)
    with _lock:
        now = time.monotonic()
        for key in list(_pending):
            if _pending[key][0] < now:
                del _pending[key]
        if len(_pending) >= 100:
            raise ValueError('Too many pending approvals. Try again later.')
        _pending[token] = (now + 300, root, action, data)
    return {'approval_required': True, 'token': token, 'action': action, 'preview': preview}


def approve(token):
    if not isinstance(token, str):
        raise ValueError('Invalid approval.')
    with _lock:
        pending = _pending.pop(token, None)
    if not pending or pending[0] < time.monotonic():
        raise ValueError('Approval expired or was already used.')
    _, root, action, data = pending
    root = project(str(root))
    if action == 'write_file':
        path = target(root, data['path'])
        if digest(path) != data['hash']:
            raise ValueError('File changed since preview. Request a new edit.')
        path.parent.mkdir(parents=True, exist_ok=True)
        # Replace the file rather than following a hard link.
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            temp = Path(tmp.name)
            tmp.write(data['content'].encode('utf-8'))
        try:
            if path.exists():
                os.chmod(temp, path.stat().st_mode)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        return {'written': data['path']}
    if action == 'run_command':
        with tempfile.TemporaryFile() as output:
            try:
                result = subprocess.run(data['argv'], cwd=root, stdin=subprocess.DEVNULL,
                                        stdout=output, stderr=subprocess.STDOUT, timeout=120, shell=False)
                code, timed_out = result.returncode, False
            except subprocess.TimeoutExpired:
                code, timed_out = None, True
            output.seek(0)
            text = output.read(24000).decode('utf-8', errors='replace')
        return {'exit_code': code, 'timed_out': timed_out, 'output': text}
    if action == 'web_search':
        return {'results': search(data['query'])}
    raise ValueError('Unknown approval action.')
