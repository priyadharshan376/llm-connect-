import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_tools as tools


class AgentToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'project'
        self.root.mkdir()
        (self.root / 'Example.java').write_text('class Example {}\n', encoding='utf-8')

    def tearDown(self):
        self.temp.cleanup()

    def request(self, action, **kw):
        return tools.tool({'root': str(self.root), 'action': action, **kw})

    def test_list_and_read(self):
        self.assertEqual(self.request('list_files', path='.')['entries'][0]['name'], 'Example.java')
        self.assertIn('class Example', self.request('read_file', path='Example.java')['content'])

    def test_reject_escape_and_secrets(self):
        for path in ('../outside', str(self.root.parent), '.git/config', '.env', 'private.pem'):
            with self.assertRaises(ValueError):
                self.request('read_file', path=path)

    def test_write_requires_one_use_approval(self):
        proposal = self.request('edit_file', path='Example.java', old_text='Example', new_text='Demo')
        self.assertTrue(proposal['approval_required'])
        self.assertIn('Example', (self.root / 'Example.java').read_text())
        tools.approve(proposal['token'])
        self.assertIn('Demo', (self.root / 'Example.java').read_text())
        with self.assertRaises(ValueError):
            tools.approve(proposal['token'])

    def test_stale_preview_rejected(self):
        proposal = self.request('write_file', path='Example.java', content='new')
        (self.root / 'Example.java').write_text('changed', encoding='utf-8')
        with self.assertRaises(ValueError):
            tools.approve(proposal['token'])
        self.assertEqual((self.root / 'Example.java').read_text(), 'changed')

    def test_new_file_and_unique_edit(self):
        proposal = self.request('write_file', path='src/New.java', content='class New {}')
        self.assertFalse((self.root / 'src').exists())
        tools.approve(proposal['token'])
        self.assertTrue((self.root / 'src/New.java').is_file())
        with self.assertRaises(ValueError):
            self.request('edit_file', path='Example.java', old_text='z', new_text='a')

    def test_command_requires_approval(self):
        proposal = self.request('run_command', argv=[sys.executable, '-c', 'print(42)'])
        self.assertTrue(proposal['approval_required'])
        result = tools.approve(proposal['token'])
        self.assertEqual(result['exit_code'], 0)
        self.assertIn('42', result['output'])

    def test_web_requires_approval(self):
        with patch.object(tools, 'search', return_value=[{'title': 'result'}]) as search:
            proposal = self.request('web_search', query='Java documentation')
            search.assert_not_called()
            self.assertEqual(tools.approve(proposal['token'])['results'][0]['title'], 'result')
            search.assert_called_once_with('Java documentation')

    def test_sample_creates_separate_practice_projects(self):
        with patch.object(Path, 'home', return_value=Path(self.temp.name)):
            first = tools.create_sample()
            second = tools.create_sample()
        self.assertNotEqual(first['root'], second['root'])
        self.assertIn('count += 2', (Path(first['root']) / 'Counter.java').read_text())
        self.assertTrue((Path(second['root']) / 'CounterTest.java').is_file())

    def test_automatic_projects_are_unique_and_scoped(self):
        with patch.object(Path, 'home', return_value=Path(self.temp.name)):
            first = Path(tools.create_project('../../Build a Web App')['root'])
            second = Path(tools.create_project('../../Build a Web App')['root'])
            self.assertNotEqual(first, second)
            self.assertEqual(first.parent, Path(self.temp.name) / 'DAM-Projects')
            self.assertEqual(tools.project(str(first)), first)
            self.assertEqual(tools.tool({'root': str(first), 'action': 'list_files'})['entries'], [])
            with self.assertRaises(ValueError):
                tools.tool({'root': str(first), 'action': 'read_file', 'path': '../outside'})


if __name__ == '__main__':
    unittest.main()
