from http.client import HTTPConnection
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import call, patch

from mtb import history
from mtb.__main__ import export_task, parser
from mtb.catalog import AMAZON, records, search
from mtb.export import scripts, zip_bytes
from mtb.samples import sample_index, sample_inputs
from mtb.server import MAX_BODY, Choice, create_server


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(task='购物车', apps=[AMAZON])
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=4)
        cls.server.server_close()

    def call(self, path, body=None, headers=None, expected=200, *, head=False, response_headers=None):
        con = HTTPConnection(*self.server.server_address, timeout=10)
        default = {'X-MTB': '1', 'Content-Type': 'application/json'}
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode('utf-8')
        try:
            con.request('HEAD' if head else ('GET' if body is None else 'POST'), path, body=body,
                        headers=headers if headers is not None else default)
            res = con.getresponse()
            content = res.read()
            self.assertEqual(res.status, expected, content[:120])
            self.assertEqual(res.getheader('Cache-Control'), 'no-store')
            self.assertIn("frame-ancestors 'none'", res.getheader('Content-Security-Policy'))
            self.assertIsNone(res.getheader('Access-Control-Allow-Origin'))
            for name, value in (response_headers or {}).items():
                self.assertEqual(res.getheader(name), value)
            if head:
                self.assertEqual(content, b'')
                return
            if path == '/api/setup' and expected == 200:
                self.assertEqual(res.getheader('Content-Disposition'), 'attachment; filename="setup.py"')
                self.assertEqual(res.getheader('Content-Type'), 'application/octet-stream')
                self.assertEqual(res.getheader('X-Content-Type-Options'), 'nosniff')
            return json.loads(content) if 'json' in res.getheader('Content-Type') else content
        finally:
            con.close()

    def test_demo_media(self):
        with TemporaryDirectory() as tmp, patch('mtb.server.ROOT', Path(tmp).resolve() / 'mtb'):
            demo = Path(tmp) / 'site' / 'demo'
            demo.mkdir(parents=True)
            url = '/about/demo/'
            self.call(url + 'zh.mp4', expected=404)
            for lang in ('en', 'zh'):
                for ext, mime in [('mp4', 'video/mp4'), ('jpg', 'image/jpeg')]:
                    filename = f'{lang}.{ext}'
                    data = filename.encode()
                    (demo / filename).write_bytes(data)
                    headers = {'Content-Type': mime, 'Content-Length': str(len(data)), 'Accept-Ranges': 'bytes'}
                    self.call(url + filename, head=True, response_headers=headers)
                    self.assertEqual(self.call(url + filename, response_headers=headers), data)
            (demo / 'other.mp4').write_bytes(b'private')
            for path in ('other.mp4', '../demo/en.mp4', 'en.mp4/'):
                self.call(url + path, expected=404)
            self.call(url + 'zh.mp4', headers={'Host': 'other.invalid'}, expected=403)
            self.call(url + 'en.jpg', head=True, headers={'Origin': 'https://other.invalid'}, expected=403)

    def test_demo_seek(self):
        with TemporaryDirectory() as tmp, patch('mtb.server.ROOT', Path(tmp).resolve() / 'mtb'):
            demo = Path(tmp) / 'site' / 'demo'
            demo.mkdir(parents=True)
            data = b'0123456789'
            (demo / 'en.mp4').write_bytes(data)
            url = '/about/demo/en.mp4'
            for span, first, last in [('0-1', 0, 1), ('3-', 3, 9), ('-2', 8, 9), ('7-100', 7, 9)]:
                headers = {'Content-Type': 'video/mp4', 'Content-Range': f'bytes {first}-{last}/10',
                           'Content-Length': str(last - first + 1), 'Accept-Ranges': 'bytes'}
                partial = self.call(url, headers={'Range': 'bytes=' + span}, expected=206, response_headers=headers)
                self.assertEqual(partial, data[first:last + 1])
            for span in ('10-', '7-1', '-0'):
                self.assertEqual(self.call(url, headers={'Range': 'bytes=' + span}, expected=416,
                                           response_headers={'Content-Range': 'bytes */10'}), b'')
            self.assertEqual(self.call(url, headers={'Range': 'bytes=1-3,7-8'}), data)

    def test_bundled_preview_serves_only_the_pinned_app(self):
        url = '/preview/sms-tables/'
        page = self.call(url)
        self.assertIn('行信'.encode(), page)
        self.assertIn(b'data:text/javascript;base64,', page)
        self.call(url + 'app.js', expected=404)
        self.call('/preview/parcel-desk/', expected=404)
        with patch('mtb.server.bundled_site', side_effect=ValueError('private')):
            self.assertNotIn('private', self.call(url, expected=409)['error'])

    def test_get(self):
        self.assertEqual(self.server.server_address[0], '127.0.0.1')
        for path in ['/', '/style.css', '/app.js', '/icons.js', '/search.js', '/labels.js', '/samples.js', '/logo.svg',
                     '/tasks.js', '/sources.js', '/history.js',
                     '/about/', '/about/index.html', '/about/style.css', '/about/scenes.js', '/about/scenes.css',
                     '/about/site.js', '/about/logo.svg']:
            self.assertGreater(len(self.call(path)), 50)
        self.assertEqual(self.call('/logo.svg'), self.call('/about/logo.svg'))
        catalog = self.call('/api/catalog')
        self.assertEqual(len(catalog['records']), len(records()))
        self.assertEqual(catalog['groups'], search())
        self.assertEqual(catalog['initial']['apps'], [AMAZON])
        for path in ['/../README.md', '/mtb/server.py', '/%2e%2e/.env', '/device', '/api/export', '/api/setup']:
            self.call(path, expected=404)

    def test_history_is_private_read_only_and_lazy(self):
        event = dict(at='2026-12-22T00:00:00Z', status='pending', action='propose', token='private',
                     changes=[dict(level='L4', app='local/parcel', problem='missing', design='List parcels',
                                   reuse=False, extra='private')])
        params = {'<sku>': '123', 'count': 0, 'checked': False, 'price': 2.5}
        events = [event, dict(action='policy', policy_source='file', allowed=['L1'], path='private'),
                  dict(action='instance', params=dict(params, nested={'token': 'private'})),
                  dict(action='batch', params=params, approved=['environment:notes', 'id@private'],
                       preauthorized=['inventory', {'token': 'private'}], tokens=['private']),
                  dict(action='rebuild', status='completed', files=['setup.py'], artifact='private')]
        item = dict(id='test', task='Private task', status='pending', extra='private',
                    attempts=[dict(id='attempt', status='pending', events=events)])
        with patch('mtb.history.list_tasks', return_value=[item]) as read_history:
            catalog = self.call('/api/catalog')
            self.assertTrue(catalog['history_available'])
            self.assertNotIn('tasks', catalog)
            self.call('/api/history', headers={}, expected=403)
            for field, value in [('Host', 'example.com'), ('Origin', 'https://example.com'),
                                 ('Sec-Fetch-Site', 'cross-site'), ('Sec-Fetch-Site', 'same-site')]:
                self.call('/api/history', headers={'X-MTB': '1', field: value}, expected=403)
            self.call('/api/history', {}, expected=404)
            for path in ('/api/history/restore', '/api/history/download', '/out/history/setup.py'):
                self.call(path, expected=404)
                self.call(path, {'path': 'setup.py'}, expected=404)
            with patch.object(self.server, 'review', Choice('Select', [AMAZON], [])):
                auth = {'X-MTB': '1', 'X-MTB-Review': self.server.review.token}
                self.call('/api/history', headers=auth, expected=404)
                self.assertNotIn('history_available', self.call('/api/catalog', headers=auth))
            read_history.assert_not_called()
            result = self.call('/api/history', headers={'X-MTB': '1', 'Sec-Fetch-Site': 'same-origin',
                                                        'Origin': 'http://127.0.0.1:' + str(self.server.server_port)})
            task, = result['tasks']
            self.assertEqual(task['task'], 'Private task')
            proposal, policy, instance, batch, rebuild = task['attempts'][0]['events']
            self.assertEqual(proposal['changes'][0]['design'], 'List parcels')
            self.assertEqual(policy, dict(action='policy', policy_source='file', allowed=['L1']))
            self.assertEqual(instance['params'], params)
            self.assertEqual(batch, dict(action='batch', params=params, approved=['environment:notes'],
                                         preauthorized=['inventory']))
            self.assertEqual(rebuild, dict(action='rebuild', status='completed', files=['setup.py']))
            self.assertNotIn('private', json.dumps(result))
            self.assertEqual(event['token'], 'private')
            read_history.return_value = []
            self.assertEqual(self.call('/api/history'), {'tasks': []})
            read_history.side_effect = ValueError('private file path')
            self.assertNotIn('private', self.call('/api/history', expected=500)['error'])

    def test_history_checks_each_export_without_exposing_archived_files(self):
        key = '0123456789abcdef'
        files = ['final/setup.py', 'final/evaluator.py']
        old = dict(action='export', files=files, digests={'setup.py': 'private'}, artifact='private')
        current = dict(old, action='batch', artifact='private-new')
        rebuild = dict(current, action='rebuild')
        attempts = [
            dict(id=key + '-1', events=[dict(action='start'), old]),
            dict(id=key + '-2', events=[dict(action='retry'), dict(action='instance'), current, rebuild])]
        checks = [
            dict(event=2, archive='verified', output='changed', manifest='private', contents='private'),
            dict(event=3, archive='verified', output='match', archive_path='private'),
            dict(event='private', archive='private', output={'script': 'private'})]
        with patch('mtb.history.list_tasks', return_value=[dict(id=key, attempts=attempts)]), \
                patch('mtb.artifacts.inspect_event', side_effect=checks) as inspect:
            result = self.call('/api/history?path=ignored&event=42')
        self.assertEqual(inspect.call_args_list, [
            call(key + '-1', 2, old), call(key + '-2', 3, current), call(key + '-2', 4, rebuild)])
        first, second = result['tasks'][0]['attempts']
        self.assertEqual(first['events'][1], dict(action='export', files=files,
                                                 artifact=dict(event=2, archive='verified', output='changed')))
        self.assertEqual(second['events'][2]['artifact'], dict(event=3, archive='verified', output='match'))
        self.assertEqual(second['events'][3]['artifact'], dict(event=4, archive='damaged', output='unknown'))
        self.assertNotIn('private', json.dumps(result))
        self.assertEqual(old['artifact'], 'private')

    def test_history_recognizes_reused_paths_without_reading_original_outputs(self):
        example = Path(__file__).resolve().parents[1] / 'examples' / 'mark-email-read'
        selection = example / 'selection.json'
        task = json.loads(selection.read_bytes())['task']
        with TemporaryDirectory() as tmp, patch.dict(os.environ, MTB_HISTORY_DIR=str(Path(tmp) / 'history')):
            out = Path(tmp) / 'mail'
            key = '0123456789abcdef'
            for extra in ([], ['--judge', str(example / 'judge.py')]):
                if out.exists():
                    out.rename(out.with_name('draft'))
                ref = history.start(task, key=key)['attempt']
                args = ['export', '--attempt', ref, '--selection', str(selection), '--out', str(out), *extra]
                with patch('mtb.__main__.print_json'):
                    self.assertEqual(export_task(parser().parse_args(args)), 0)
            original = history.read(key)
            with patch('mtb.artifacts._output') as read_outputs:
                task, = self.call('/api/history')['tasks']
                read_outputs.assert_not_called()
            self.assertEqual(history.read(key), original)
            for attempt in task['attempts']:
                event = attempt['events'][1]
                expected = dict(event=2, archive='verified', output='unknown', shared=True)
                if event['status'] == 'exported':
                    expected['shareable'] = True
                self.assertEqual(event['artifact'], expected)
                self.assertNotIn('output_dir', event)
                self.assertNotIn('digests', event)
            self.assertEqual(sum(bool(a['events'][1]['artifact'].get('shareable')) for a in task['attempts']), 1)
            digest = original['attempts'][0]['events'][1]['artifact']
            archive = history.directory() / 'artifacts' / (key + '-1') / digest
            (archive / 'setup.py').write_bytes(b'PRIVATE_SCRIPT_MARKER')
            task, = self.call('/api/history')['tasks']
            self.assertEqual([a['events'][1]['artifact']['archive'] for a in task['attempts']], ['damaged', 'verified'])
            self.assertNotIn('PRIVATE_SCRIPT_MARKER', json.dumps(task))
            self.assertNotIn(digest, json.dumps(task))

    def test_sources_cover_actual_catalog(self):
        catalog = self.call('/api/catalog')
        self.assertEqual(set(catalog['sources']), {row['source'] for row in catalog['records']})
        for source, info in catalog['sources'].items():
            with self.subTest(source=source):
                self.assertEqual(len(info['summary']), 2)
                self.assertTrue(all(s.strip() for s in info['summary']))
                for field in ('paper', 'code', 'home', 'data'):
                    if info[field] is not None:
                        self.assertTrue(info[field].startswith('https://'), field)

    def test_missing_source_references_do_not_break_app_catalog(self):
        with patch('mtb.server.read', side_effect=FileNotFoundError):
            catalog = self.call('/api/catalog')
        self.assertEqual(catalog['sources'], {})
        self.assertEqual(len(catalog['records']), len(records()))

    def test_pinned_community_download_and_private_share(self):
        index = self.call('/api/catalog')['community']
        task = next(row for row in index['tasks'] if row['id'] == 'sms')
        pin = {k: task[k] for k in ('id', 'version', 'revision')}
        path = '/api/community-zip'
        body = dict(pin, kind='task')
        self.assertTrue(self.call(path, body).startswith(b'PK'))
        self.call(path, dict(body, revision='stale'), expected=409)
        self.call(path, dict(body, path='private'), expected=409)
        self.call(path, body, headers={'Content-Type': 'application/json'}, expected=403)
        inspect = '/api/share-preview'
        request = dict(attempt='0123456789abcdef-1', event=2, lang='en')
        with patch('mtb.share.preview', return_value={'levels': ['L0']}) as preview:
            self.call(inspect, request, headers={'Content-Type': 'application/json'}, expected=403)
            self.call(inspect, dict(request, path='private'), expected=400)
            preview.assert_not_called()
            self.assertEqual(self.call(inspect, request), {'levels': ['L0']})
            preview.assert_called_once_with(**request)
        with patch('mtb.community.index', side_effect=ValueError('private')):
            self.assertTrue(self.call('/api/catalog')['community']['unavailable'])

    def test_setup_only_download(self):
        apps = [AMAZON, 'scalewob/taobao']
        raw = dict(apps=apps, task='购物车', focus=apps[1], observe={apps[1]: ['state:cart']},
                   fingerprints={key: records()[key]['fingerprint'] for key in apps})
        self.assertEqual(self.call('/api/setup', raw), scripts(raw)['setup.py'].encode('utf-8'))
        self.assertEqual(self.call('/api/export', raw), zip_bytes(raw))
        for invalid in [{'apps': []}, {'apps': ['trace2world/alipay']}, {'example': 'add-ball'},
                        {'apps': ['maigym/marlin_mail'], 'mai_task': 'T12_undo_archive'},
                        dict(raw, parameter=''), dict(raw, judge='def judge(): pass'), dict(raw, rule='task.py'),
                        dict(raw, fingerprints={}), dict(raw, observe={apps[1]: ['unknown']})]:
            with self.subTest(invalid=invalid):
                self.call('/api/setup', invalid, expected=400)
        self.call('/api/setup', raw, headers={'Content-Type': 'application/json'}, expected=403)
        self.call('/api/setup', raw, headers={'Content-Type': 'application/json', 'X-MTB': '1',
                                              'Origin': 'https://outside.example'}, expected=403)
        self.call('/api/setup', b'1' * (MAX_BODY + 1), expected=413)

    def test_private_review_excludes_setup_and_sources(self):
        review = Choice('Review Amazon', [AMAZON], [])
        with patch.object(self.server, 'review', review):
            headers = {'Content-Type': 'application/json', 'X-MTB': '1', 'X-MTB-Review': review.token}
            self.assertNotIn('sources', self.call('/api/catalog', headers=headers))
            self.assertNotIn('community', self.call('/api/catalog', headers=headers))
            self.call('/api/share-preview', {}, headers=headers, expected=404)
            self.call('/api/community-zip', {}, headers=headers, expected=404)
            self.call('/api/setup', {'apps': [AMAZON]}, expected=403)
            self.call('/api/setup', {'apps': [AMAZON]}, headers=headers, expected=404)
            self.assertFalse(review.done.is_set())

    def test_fixed_downloads_require_matching_inputs(self):
        listing = self.call('/api/catalog')['samples']
        self.assertEqual(listing, sample_index())
        item = listing[0]
        body = {'id': item['id'], 'fingerprint': item['fingerprint']}
        raw, rule = sample_inputs(item['id'])
        self.assertEqual(self.call('/api/sample', body), zip_bytes(raw, judge=rule))
        for invalid in [{'id': item['id']}, dict(body, fingerprint=None), dict(body, fingerprint='stale'),
                        dict(body, judge='def judge(): pass'), dict(body, apps=raw['apps']), dict(body, id=[]),
                        dict(body, task='change'), dict(body, id='../README.md'), dict(body, id='pickup-note/plus-two')]:
            with self.subTest(invalid=invalid):
                self.call('/api/sample', invalid, expected=400)
        self.call('/api/export', dict(raw, judge=rule), expected=400)
        self.call('/api/sample', body, headers={'Content-Type': 'application/json'}, expected=403)
        self.call('/examples/apply-theme/judge.py', expected=404)

    def test_app_type(self):
        response = self.call('/api/search', {'app_type': 'open_source', 'source': 'MobileWorld'})
        self.assertEqual(response['groups'], search(source='MobileWorld', app_type='open_source'))
        self.assertEqual(len(response['groups']), 3)
        self.call('/api/search', {'app_type': 'made_up'}, expected=400)

    def test_public_filter(self):
        groups = self.call('/api/search', {'level': 'public'})['groups']
        self.assertEqual(sum(len(g['ids']) for g in groups), 413)
        self.assertEqual(groups, self.call('/api/search', {'level': 'plan'})['groups'])
        result = self.call('/api/search', {'level': 'public', 'source': 'ScaleWoB', 'q': '文件传输助手'})
        self.assertEqual([g['ids'] for g in result['groups']], [['scalewob/wechat']])
        self.assertIn('price-note', result['suggestions'])
        hidden = self.call('/api/search', {'level': 'public', 'source': 'Trace2World', 'q': 'alipay'})
        self.assertEqual(hidden['groups'], [])

    def test_local_access(self):
        self.call('/', headers={'Host': 'other.example'}, expected=403)
        self.call('/', headers={'Origin': 'https://outside.example'}, expected=403)
        self.call('/api/search', {}, headers={'Content-Type': 'application/json'}, expected=403)
        self.call('/api/search', {}, headers={'Content-Type': 'text/plain', 'X-MTB': '1'}, expected=403)
        self.call('/api/search', b'1' * (MAX_BODY + 1), expected=413)
        for invalid in (b'not json', b'[]', b'{"q":"\\ud800"}', {'q': ['abc']}):
            self.call('/api/search', invalid, expected=400)

    def test_selection(self):
        result = self.call('/api/search', {'q': '文件传输助手', 'intent': True})
        self.assertEqual(result['groups'][0]['name'], '微信')
        self.call('/api/export', {'apps': [], 'judge': 'bad'}, expected=400)
        self.call('/api/export', {'apps': ['trace2world/alipay']}, expected=400)
        self.call('/api/export', {'example': 'add-ball', 'task': 'buy something else'}, expected=400)
        raw = {'example': 'music-handoff'}
        self.assertEqual(self.call('/api/export', raw), zip_bytes(raw))
        spec = self.call('/api/validate', raw)
        self.assertEqual(len(spec['apps']), 2)
        self.call('/api/init', raw, expected=404)

    def test_reopen(self):
        review = self.call('/api/review', {'example': 'bill-search', 'parameter': 'seattle'})
        self.assertEqual(review['parameter'], 'seattle')
        self.assertEqual(review['apps'], ['mobilegym-plusplus/alipay'])
        self.assertEqual(review, self.call('/api/review', review))
        self.assertEqual(self.call('/api/export', review), zip_bytes(review))
        self.call('/api/review', dict(review, fingerprints={}), expected=400)
        catalog = self.call('/api/review', {'apps': ['trace2world/alipay'], 'task': 'read'})
        self.assertEqual(catalog['task'], 'read')
        self.call('/api/export', catalog, expected=400)
        original = self.call('/api/review', {'apps': ['maigym/marlin_mail'], 'mai_task': 'T12_undo_archive'})
        self.assertEqual(original['mai_task'], 'T12_undo_archive')
        with create_server(selection=original) as server:
            self.assertEqual(server.initial, original)
        with self.assertRaises(ValueError):
            create_server(task='must not overwrite', selection=review)

    def test_prompt(self):
        raw = {'apps': [AMAZON], 'task': '查价格', 'locked': True, 'selection': {'apps': [AMAZON]}}
        output = self.call('/api/prompt', raw)
        self.assertIn('required', output['prompt'])
        self.assertIn('查价格', output['prompt'])
        self.assertEqual(output, self.call('/api/prompt', dict(raw, lang='zh')))
        english = self.call('/api/prompt', dict(raw, lang='en'))
        self.assertNotEqual(output, english)
        for prompt in (output['prompt'], english['prompt']):
            self.assertIn('@AGENTS.md', prompt)
            self.assertIn('@.agents/skills/mtb-build-task/SKILL.md', prompt)
            self.assertIn('@docs/authoring.md', prompt)
            self.assertIn('@docs/initial.md', prompt)
            self.assertIn('@docs/review.md', prompt)
            self.assertIn('@.agents/skills/mtb-review-evaluator/SKILL.md', prompt)
            self.assertIn('@docs/evaluator-review.md', prompt)
            self.assertIn('--ask --review ask', prompt)
            self.assertIn('python3 -m mtb extensions', prompt)
            self.assertNotIn('mtb choose', prompt.split('{', 1)[0])
            self.assertIn('python3 -m mtb show', prompt)
            self.assertIn('observe', prompt)
            self.assertIn('查价格', prompt)
        self.call('/api/prompt', dict(raw, selection={'apps': []}), expected=400)
        self.call('/api/prompt', dict(raw, lang='unknown'), expected=400)
        self.call('/api/prompt', dict(raw, locked='true'), expected=400)
        self.call('/api/prompt', dict(raw, task='   '), expected=400)
        self.call('/api/prompt', dict(raw, selection=dict(raw['selection'], task='Other')), expected=400)
        self.call('/api/prompt', dict(raw, apps=[], selection=None), expected=400)
        for fields in (dict(locked=False), dict(fingerprints={AMAZON: 'old'}), dict(fingerprints={})):
            self.call('/api/prompt', dict(raw, selection=dict(raw['selection'], **fields)), expected=400)
        self.assertIn('Keep every selected version', english['summary'])
        self.assertIn('仅作候选', self.call('/api/prompt', dict(raw, locked=False))['summary'])

    def test_prompt_settings_are_explicit_and_read_only(self):
        raw = dict(task='Add a category', lang='en')
        with patch('mtb.history.start') as start, patch('mtb.audit.execute') as review:
            doc = self.call('/api/prompt', dict(raw, changes={'L4': 'forbid', 'design': 'ask'}, review='enhanced'))
            self.assertIn('--forbid L4 --ask-design --review enhanced', doc['prompt'])
            self.assertIn(doc['summary'], doc['prompt'])
            self.assertIn('fresh', doc['summary'])
            self.assertEqual(self.call('/api/prompt', raw),
                             self.call('/api/prompt', dict(raw, source='web', allow=['L4'], allow_design=True)))
            for value in (None, [], 'allow', {'L4': True}, {'L1': []}, {'L5': 'allow'},
                          {'design': 'allow'}, {'L4': 'forbid', 'design': 'allow'}, {'L2': 'allow --allow L4'}):
                self.call('/api/prompt', dict(raw, changes=value), expected=400)
            for value in (True, [], {}, None, 'ask --allow L4'):
                self.call('/api/prompt', dict(raw, review=value), expected=400)
            self.call('/api/audit', raw, expected=404)
            start.assert_not_called()
            review.assert_not_called()

    def test_history_shows_review_separately_from_completion(self):
        attempt = dict(id='0123456789abcdef-1', status='completed',
                       events=[dict(action='start', review_mode='enhanced', design_mode='forbid')])
        task = dict(status='completed', attempts=[attempt])
        summary = dict(mode='enhanced', status='needs_fix', event=4, cases=8, mismatches=1)
        with patch('mtb.history.list_tasks', return_value=[task]), \
                patch('mtb.audit.summary', return_value=dict(summary, results='private')) as review:
            data, = self.call('/api/history')['tasks']
            review.assert_called_once_with(attempt)
        self.assertEqual(data['status'], 'completed')
        shown, = data['attempts']
        self.assertEqual(shown['status'], 'completed')
        self.assertEqual(shown['review'], summary)
        self.assertEqual(shown['events'][0]['design_mode'], 'forbid')
        self.assertEqual(shown['events'][0]['review_mode'], 'enhanced')
        self.assertNotIn('private', json.dumps(data))
