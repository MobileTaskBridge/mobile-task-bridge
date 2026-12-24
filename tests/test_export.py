from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from mtb.catalog import ALIPAY, AMAZON, EXAMPLES, MUSIC, SONORA, WECHAT, records
from mtb.export import checked_rule, choose, review_selection, scripts, write_pair, zip_bytes


class ExportTest(unittest.TestCase):
    def test_instruction_languages_preserve_rule_and_options(self):
        for key, recipe in EXAMPLES.items():
            base = choose({'example': key})
            for lang, suffix in (('en', '_en'), ('zh', '')):
                raw = {'example': key, 'instruction_lang': lang}
                self.assertEqual(review_selection(raw)['instruction_lang'], lang)
                translated = choose(review_selection(raw))
                self.assertEqual(translated['task'], recipe['task' + suffix].format(value=base['parameter']))
                self.assertEqual(dict(translated, task=base['task']), base)
                self.assertTrue(recipe['title' + suffix] and recipe['criterion' + suffix])
        for raw in ({'instruction_lang': 'fr', 'example': 'add-ball'},
                    {'instruction_lang': 'en', 'apps': [WECHAT]}, {'example': 'like-current',
                    'task': EXAMPLES['like-current']['task'], 'instruction_lang': 'en'}):
            with self.assertRaises(ValueError):
                choose(raw)

    def test_valid_selection(self):
        custom = {'apps': [WECHAT, AMAZON], 'task': '发给文件传输助手', 'focus': AMAZON,
                  'observe': {WECHAT: ['state:contacts', 'state:chats'], AMAZON: ['files/cart_data.json']}}
        spec = choose(custom)
        self.assertEqual(spec['focus'], AMAZON)
        self.assertIsNone(spec['example'])
        wechat = spec['apps'][0]
        self.assertEqual(wechat['observe'], ['state:contacts', 'state:chats'])
        self.assertNotIn('wechat_fixture', wechat)
        preset = choose({'example': 'price-note'})
        app = next(r for r in preset['apps'] if r['id'] == WECHAT)
        self.assertTrue(app['wechat_fixture'])
        self.assertCountEqual(app['observe'], ['state:currentUser', 'state:contacts', 'state:chats', 'state:isLoggedIn'])
        self.assertEqual(spec['apps'][1]['observe'], ['files/cart_data.json'])
        self.assertEqual(choose({'apps': [AMAZON]})['apps'][0]['observe'], [])
        pair = choose({'apps': [WECHAT, 'scalewob/alipay']})['apps']
        self.assertEqual(len({a['package'] for a in pair}), 2)
        self.assertEqual(len({a['source_lock']['sha256'] for a in pair}), 2)
        self.assertTrue(all(a['driver'] == 'scale_web' for a in pair))

    def test_unseeded_digi_snapshot(self):
        raw = {'apps': [MUSIC], 'observe': {MUSIC: ['rows:playlists:id']}, 'restore': {MUSIC: False}}
        app = choose(raw)['apps'][0]
        self.assertFalse(app['restore'])
        self.assertEqual(app['observe'], ['rows:playlists:id'])

    def test_strict_input(self):
        invalid = [
            [], {}, {'schema': 2, 'example': 'like-current'}, {'schema': True, 'example': 'like-current'},
            {'example': 'like-current', 'locked': 0}, {'apps': ['nonesuch/app']},
            {'apps': [MUSIC, MUSIC]}, {'example': 'like-current', 'apps': [WECHAT]},
            {'apps': [MUSIC], 'focus': WECHAT}, {'apps': ['trace2world/alipay']},
            {'apps': [MUSIC], 'apk': 'file:///tmp/test.apk'}, {'apps': [MUSIC], 'task': '\x00'},
            {'apps': [AMAZON], 'restore': {AMAZON: True}}, {'apps': [MUSIC], 'restore': {MUSIC: 'false'}},
            {'apps': [MUSIC], 'login': {MUSIC: 'logged_in'}},
            {'example': 'price-note', 'login': {WECHAT: 'logged_out'}},
            {'example': 'music-handoff', 'restore': {MUSIC: False}},
            {'apps': [AMAZON], 'observe': {AMAZON: ['files/../../other.json']}},
            {'apps': [AMAZON], 'observe': {AMAZON: ['files/a;ls.json']}},
            {'apps': [WECHAT], 'observe': {WECHAT: ['state:cart']}},
            {'apps': [MUSIC], 'observe': {MUSIC: ['rows:users:id,coalesce(name)']}},
            {'apps': [AMAZON], 'observe': {MUSIC: []}}, {'apps': [SONORA], 'mai_task': 'no-such-task'},
            {'apps': [SONORA], 'mai_task': 'T03_like_current', 'task': 'Other'},
            {'example': 'like-current', 'mai_task': 'T03_like_current'},
            {'example': 'bill-search', 'task': 'send money'}, {'example': 'add-ball', 'parameter': 'name'},
            {'apps': [WECHAT], 'parameter': 'test'}, {'apps': [WECHAT], 'fingerprints': {}},
            {'apps': [MUSIC], 'task': 'a' * 4001}, {'apps': [MUSIC], 'example': False},
        ]
        for body in invalid:
            with self.subTest(body=body), self.assertRaises(ValueError):
                choose(body)

    def test_fingerprints(self):
        raw = {'apps': [ALIPAY], 'fingerprints': {ALIPAY: records()[ALIPAY]['fingerprint']}}
        choose(raw)
        raw['fingerprints'][ALIPAY] = 'old'
        with self.assertRaisesRegex(ValueError, 'Stale'):
            choose(raw)

    def test_custom_never_silently_inherits_grader(self):
        example = EXAMPLES['add-ball']
        output = scripts({'apps': [AMAZON], 'task': example['task']})
        self.assertIn('No evaluator configured', output['evaluator.py'])

    def test_all_examples_reproducible(self):
        for key in EXAMPLES:
            with self.subTest(key=key):
                selected = {'example': key}
                files = scripts(selected)
                blob = zip_bytes(selected)
                self.assertEqual(blob, zip_bytes(selected))
                with ZipFile(BytesIO(blob)) as archive:
                    self.assertEqual(sorted(archive.namelist()), ['evaluator.py', 'setup.py'])
                    for name, source in files.items():
                        self.assertEqual(archive.read(name), source.encode('utf-8'))
                        self.assertNotIn('from mtb', source)
                        self.assertNotIn('from .', source)
                        self.assertNotIn('No evaluator configured', source)
                        compile(source, name, 'exec')

    def test_local_judge(self):
        rule = "def judge(before, after, answer, bridge, cache):\n    return {'ok': True}"
        self.assertIn("return {'ok': True}", scripts({'apps': [AMAZON]}, judge=rule)['evaluator.py'])
        for bad in ['print(1)', 'def judge(): pass', 'import sys\n' + rule, '@test\n' + rule, 'bad(']:
            with self.assertRaises(ValueError):
                checked_rule(bad)
        with self.assertRaises(ValueError):
            scripts({'example': 'price-note'}, judge=rule)

    def test_parameter_and_task_preserved_as_data(self):
        task = '""" \nraise SystemExit(7)\n # </script>\n☁️ {who}\\name'
        raw = {'apps': [AMAZON], 'task': task}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_pair(raw, root)
            result = subprocess.check_output([sys.executable, '-I', '-B', 'setup.py', 'describe'], cwd=root)
            self.assertEqual(json.loads(result)['task'], task)
            with self.assertRaises(FileExistsError):
                write_pair({'example': 'add-ball'}, root)
            self.assertEqual((root / 'setup.py').read_text(encoding='utf-8'), scripts(raw)['setup.py'])
        spec = choose({'example': 'bill-search', 'parameter': '  电影  '})
        self.assertEqual(spec['parameter'], '电影')

    def test_mismatch_and_capture_contract(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_pair({'apps': [AMAZON]}, root)

            def run(*args):
                proc = subprocess.run([sys.executable, '-I', '-B', 'evaluator.py', *args], cwd=root,
                                      stdout=subprocess.PIPE, timeout=20)
                self.assertEqual(proc.returncode, 2)
                out = json.loads(proc.stdout)
                self.assertIsNone(out['score'])
                return out['error']

            self.assertIn('--save', run('--capture-only'))
            (root / 'evaluator.py').write_text(scripts({'example': 'add-ball'})['evaluator.py'], encoding='utf-8')
            self.assertIn('Wrong setup.py', run())

    def test_music_replay_missing_upstream_cache_is_invalid(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = {'example': 'music-handoff', 'instruction_lang': 'en'}
            write_pair(raw, root)
            source = (root / 'setup.py').read_text(encoding='utf-8')
            stamp = source.split('EXPORT_ID = ', 1)[1].splitlines()[0].strip("'")
            mai = next(app for app in choose(raw)['apps'] if app.get('mai_task'))
            states = {SONORA: {'epoch': 'test'}, MUSIC: {}}
            evidence = {'id': stamp, 'before': states, 'after': states}
            (root / 'record.json').write_text(json.dumps(evidence), encoding='utf-8')
            proc = subprocess.run([sys.executable, '-IB', 'evaluator.py', '--cache', 'empty',
                                   '--replay', 'record.json'], cwd=root, stdout=subprocess.PIPE, timeout=20)
            report = json.loads(proc.stdout)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(report['status'], 'invalid')
            self.assertIsNone(report['score'])
            self.assertIn(mai['files']['tasks']['sha256'], report['error'])
            self.assertFalse((root / 'empty' / 'blobs').exists())

    def test_replay_standalone(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = {'example': 'add-ball'}
            write_pair(raw, root)
            source = (root / 'setup.py').read_text(encoding='utf-8')
            stamp = source.split('EXPORT_ID = ', 1)[1].splitlines()[0].strip("'")
            cart = 'files/cart_data.json'
            items = [{'productId': 'p', 'quantity': 1}]
            snapshot = {'id': stamp, 'before': {AMAZON: {cart: items}},
                        'after': {AMAZON: {cart: items + [{'productId': 'prod_012', 'quantity': 1}]}}}

            def run(verdict):
                (root / 'test.json').write_text(json.dumps(snapshot), encoding='utf-8')
                proc = subprocess.run([sys.executable, '-I', '-B', 'evaluator.py', '--replay', 'test.json'],
                                      cwd=root, stdout=subprocess.PIPE, timeout=20)
                self.assertEqual(json.loads(proc.stdout)['status'], verdict)
                self.assertEqual(proc.returncode, {'pass': 0, 'fail': 1, 'invalid': 2}[verdict])

            run('pass')
            snapshot['after'][AMAZON][cart][-1]['quantity'] = 2
            run('fail')
            snapshot['id'] = 'wrong'
            run('invalid')
