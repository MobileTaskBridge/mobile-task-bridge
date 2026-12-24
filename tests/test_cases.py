"""The public case gallery only serves pinned, self-contained script pairs."""
import ast
from http.client import HTTPConnection
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from mtb import cases, extensions
from mtb.catalog import AMAZON, EXAMPLES, ROOT, read, records, sha
from mtb.samples import sample_index
from mtb.server import Choice, create_server


REPORT_ONLY = {'spotify', 'alarm', 'voicemail', 'contacts', 'mute', 'clean-sms', 'classes-weekly'}
RECHECKED = {'music-mirror', 'bill-search', 'add-ball', 'create-playlist', 'like-current',
              'pickup-one', 'refund', 'playlist', 'theme', 'email', 'expense', 'reorder'}
LOCAL_APPS = {'sms': 'local/sms-tables', 'parcel': 'local/parcel-desk', 'voicemail': 'local/voicemail'}


def script_fields(text, *names):
    """Read the exported constants without running the scripts or connecting to a device."""
    return {node.targets[0].id: ast.literal_eval(node.value) for node in ast.parse(text).body
            if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', None) in names}


class PublishedCasesTest(unittest.TestCase):
    def test_index_and_evidence(self):
        rows = cases.case_index()
        self.assertEqual(len(rows), 34)
        self.assertEqual(len({row['id'] for row in rows}), len(rows))
        self.assertEqual({row['id'] for row in rows if not row['revision']}, REPORT_ONLY)
        pins = {row['id']: row['revision'] for row in rows if row['revision']}
        self.assertEqual(len(pins), 27)
        self.assertEqual(pins, read('case-lock.json'))
        self.assertLessEqual(RECHECKED, set(pins))
        self.assertEqual({row['id'] for row in rows if row.get('rechecked')}, RECHECKED)
        self.assertEqual(sum(row.get('rechecked', 0) for row in rows), 60)
        self.assertCountEqual(((row['id'], app) for row in rows for app in row['apps'] if app.startswith('local/')),
                              LOCAL_APPS.items())
        self.assertEqual({level for row in rows for level in row['levels']}, {'L0', 'L1', 'L2', 'L3', 'L4'})
        for row in rows:
            with self.subTest(case=row['id']):
                self.assertFalse(row.get('historical'))
                self.assertTrue(row['apps'])
                self.assertLessEqual(set(row['apps']), set(records()) | set(LOCAL_APPS.values()))
                self.assertEqual(row['levels'], [change['level'] for change in row['changes']])
                labels = [row[key] for key in ('title', 'task', 'summary', 'scope', 'grading', 'method')]
                labels.extend(change['text'] for change in row['changes'])
                labels.extend(check['label'] for check in row['checks'])
                for label in labels:
                    self.assertEqual(len(label), 2)
                    self.assertTrue(all(isinstance(text, str) and text.strip() for text in label))
                verdicts = {(check['kind'], check['result']) for check in row['checks']}
                self.assertLessEqual({('device', 'pass'), ('device', 'fail')}, verdicts)
                for kind, result in verdicts:
                    self.assertIn(kind, ('device', 'offline'))
                    self.assertIn(result, ('pass', 'fail', 'invalid'))

    def test_a_retest_never_carries_over_to_changed_scripts(self):
        pins = dict(read('case-lock.json'), reorder='0' * 64)
        with patch.object(cases, 'read', side_effect=lambda key: pins if key == 'case-lock.json' else read(key)):
            row = next(r for r in cases.case_index() if r['id'] == 'reorder')
            self.assertTrue(row['historical'])
            self.assertNotIn('rechecked', row)

    def test_each_l0_configuration_group_has_one_case(self):
        # Three templates share a card with fixed configurations. The listening diary
        # is a separate L0 task with an archived judge and no configuration picker.
        shared = {'day-brief': 'brief', 'refund-log': 'refund', 'pickup-log': 'pickup-one'}
        samples = sample_index()
        self.assertEqual(sum(bool(s.get('adapter')) for s in samples), 7)
        fixed = [s for s in samples if not s.get('adapter')]
        self.assertEqual(len(fixed), 23)
        fixed_groups = {sample['group'] for sample in fixed}
        self.assertEqual(len(fixed_groups), 11)
        self.assertEqual(len(EXAMPLES), 10)
        groups = fixed_groups | {shared.get(key, key) for key in EXAMPLES}
        self.assertEqual(len(groups), 18)
        rows = cases.case_index()
        configurable = [row for row in rows if 'sample' in row or 'example' in row]
        self.assertCountEqual([row['id'] for row in configurable], groups)
        self.assertCountEqual([row['example'] for row in configurable if 'example' in row],
                              set(EXAMPLES) - {'refund-log', 'pickup-log'})
        self.assertCountEqual([row['id'] for row in configurable if 'sample' in row], fixed_groups - {'brief'})
        self.assertEqual({row['id'] for row in rows if row['levels'] == ['L0']}, groups | {'diary'})
        for row in configurable:
            with self.subTest(case=row['id']):
                self.assertTrue(row['revision'])
                self.assertNotEqual('sample' in row, 'example' in row)
                if 'sample' in row:
                    default = next(sample for sample in fixed if sample['group'] == row['id'])
                    self.assertEqual(row['sample'], default['id'])
                    self.assertEqual(row['apps'], default['apps'])
                    self.assertEqual(row['instruction'], default['task'])
                else:
                    key = row['example']
                    self.assertEqual(row['id'], shared.get(key, key))
                    template = EXAMPLES[key]
                    task = template['task_en' if row['lang'] == 'en' else 'task']
                    self.assertEqual(row['apps'], template['apps'])
                    value = template.get('parameter', {}).get('default', '')
                    self.assertEqual(row['instruction'], task.format(value=value))

    def test_pins_and_selected_apps_ignore_live_registry(self):
        with TemporaryDirectory() as tmp, extensions.archived_registry(Path(tmp)):
            for row in cases.case_index():
                if not row['revision']:
                    continue
                with self.subTest(case=row['id']):
                    pair = cases.reviewed_pair(dict(id=row['id'], revision=row['revision']))
                    self.assertEqual(set(pair), {'setup.py', 'evaluator.py'})
                    self.assertEqual(sha(pair), row['revision'])
                    setup = script_fields(pair['setup.py'], 'SPEC', 'EXPORT_ID')
                    evaluator = script_fields(pair['evaluator.py'], 'TASK', 'EXPORT_ID')
                    self.assertEqual(setup['EXPORT_ID'], evaluator['EXPORT_ID'])
                    self.assertEqual(evaluator['TASK'], row['instruction'])
                    spec = setup['SPEC']
                    self.assertEqual([app['id'] for app in spec['apps']], row['apps'])
                    self.assertEqual(spec['task'], row['instruction'])
                    self.assertEqual(extensions.registry(), Path(tmp))

    def test_cli_rebuilds_without_overwriting(self):
        with TemporaryDirectory() as tmp:
            command = [sys.executable, '-B', '-m', 'mtb.cases', 'sms', '--out', tmp]
            result = subprocess.run(command, cwd=ROOT.parent, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            pair = {file.name: file.read_bytes().decode('utf-8') for file in Path(tmp).iterdir()}
            self.assertEqual(sha(pair), read('case-lock.json')['sms'])
            protected = Path(tmp) / 'evaluator.py'
            protected.write_bytes(b'local edits')
            result = subprocess.run(command, cwd=ROOT.parent, capture_output=True, timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(protected.read_bytes(), b'local edits')


class CaseEndpointsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server()
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.request = dict(id='diary', revision=read('case-lock.json')['diary'])

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=4)
        cls.server.server_close()

    def call(self, path, body=None, expected=200, **headers):
        conn = HTTPConnection(*self.server.server_address, timeout=10)
        try:
            conn.request('GET' if body is None else 'POST', path, None if body is None else json.dumps(body),
                         {'X-MTB': '1', 'Content-Type': 'application/json', **headers})
            response = conn.getresponse()
            content = response.read()
            self.assertEqual(response.status, expected, content[:120])
            self.assertEqual(response.getheader('Cache-Control'), 'no-store')
            if response.getheader('Content-Type') == 'application/zip':
                self.assertEqual(response.getheader('Content-Disposition'), 'attachment; filename="mtb-diary.zip"')
                return content
            return json.loads(content)
        finally:
            conn.close()

    def test_preview_matches_download_without_reading_history(self):
        with patch('mtb.history.list_tasks') as history:
            self.assertEqual(self.call('/api/catalog')['cases'], cases.case_index())
            preview = self.call('/api/case-files', self.request)
            self.assertEqual(sha(preview), self.request['revision'])
            with ZipFile(io.BytesIO(self.call('/api/case', self.request))) as archive:
                self.assertCountEqual(archive.namelist(), ['setup.py', 'evaluator.py'])
                for name, text in preview.items():
                    self.assertEqual(archive.read(name), text.encode('utf-8'))
            history.assert_not_called()

    def test_only_reviewed_revisions(self):
        for path in ('/api/case', '/api/case-files'):
            self.call(path, self.request, 403, Origin='https://example.com')
            self.call(path, expected=404)
            for case in REPORT_ONLY:
                with self.subTest(path=path, case=case):
                    self.call(path, {**self.request, 'id': case}, 400)
            for extra in [dict(id='../diary'), dict(id=[]),
                          dict(revision=None), dict(revision='stale'), dict(judge='local.py'), dict(path='setup.py')]:
                with self.subTest(path=path, extra=extra):
                    self.call(path, {**self.request, **extra}, 400)
            with patch('mtb.cases.render_case', return_value={'setup.py': 'edited', 'evaluator.py': 'private'}):
                result = self.call(path, self.request, 400)
                self.assertNotIn('private', result['error'])

    def test_private_choice_sessions_do_not_expose_cases(self):
        with patch.object(self.server, 'review', Choice('Test selection', [AMAZON], [])):
            auth = {'X-MTB-Review': self.server.review.token}
            self.assertNotIn('cases', self.call('/api/catalog', **auth))
            for path in ('/api/case', '/api/case-files'):
                self.call(path, self.request, 404, **auth)
