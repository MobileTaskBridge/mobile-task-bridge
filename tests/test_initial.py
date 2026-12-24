"""The four MobileGym++ stores belong to examples using the public initializer contract."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from mtb.batch import review_batch
from mtb.catalog import ROOT, sha
from mtb.export import choose, scripts
from mtb.initializer import read_initializer

HERE = ROOT.parent / 'examples' / 'initial-state'
MAIL, SMS, NOTES, CAL = ['mobilegym-plusplus/' + k for k in ('mail', 'sms', 'notes', 'calendar')]
RECEIPT = read_initializer(HERE / 'initializer.py')
CLASSES = read_initializer(HERE / 'classes-initializer.py')


def fixture(app, source=RECEIPT, provider=None):
    scope = {}
    exec(source, scope)
    snapshot = dict(provider=provider if provider is not None else dict(conversations=[], messagesByConversationId={}))
    ctx = SimpleNamespace(seed=lambda fields, store='app': {store: fields})
    return scope['initialize'](app, snapshot, ctx)


class InitialTests(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads((HERE / 'selection.json').read_bytes())

    def test_retired_entry_points_are_not_abbreviations(self):
        cmd = [sys.executable, '-B', '-m', 'mtb']
        record = json.loads(subprocess.check_output([*cmd, 'show', MAIL], cwd=ROOT.parent))
        self.assertNotIn('initial_collections', record)
        for sub in ('plan', 'export'):
            args = [*cmd, sub, '--selection', HERE / 'selection.json', '--initial', HERE / 'initializer.py']
            with TemporaryDirectory() as tmp:
                if sub == 'export':
                    args += ['--out', tmp]
                result = subprocess.run(args, cwd=ROOT.parent, capture_output=True,
                                        env=dict(os.environ, MTB_HISTORY_DIR=tmp))
                self.assertEqual(result.returncode, 2)
                self.assertIn(b'--initial ', result.stderr)
                self.assertFalse((Path(tmp)/'setup.py').exists())
        with self.assertRaises(ValueError):
            choose(dict(self.raw, initial={}))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'batch.json'
            path.write_text(json.dumps(dict(tasks=[dict(id='old', task='Test', initial='data.json')])))
            with self.assertRaises(ValueError):
                review_batch(path)

    def test_migrated_data_matches_reviewed_fixtures(self):
        # SHA256 of each expanded store from 9edeffc, before appending any stock SMS threads.
        stores = {
            MAIL: '3bc627d6d067cc5ac038cb40ffc780a7304631c0ffb9df165f2b6998c528e65c',
            SMS: 'f5f6168ef05f122418785d64ba9c39f878d80105862975aa8150c748c17122ac',
            NOTES: '0273eb8a535d570504866024694708eadfeac627c0992bb0ea50c678376c4ff9',
            CAL: '1e36b9b27c7987f10a012190670225cd7a509f4cc8e1a0858903e2ae717ab86b',
        }
        for app, digest in stores.items():
            data = fixture(app, CLASSES if app == CAL else RECEIPT)
            self.assertEqual(sha(data['provider' if app == SMS else 'app']), digest)
        self.assertEqual(fixture(NOTES, CLASSES), fixture(NOTES))
        self.assertFalse(fixture(NOTES)['app']['todos'][0]['completed'])

    def test_prepend_sms_and_reject_ambiguous_threads(self):
        thread = dict(id='base', sender='Example', phoneNumber='100')
        provider = dict(conversations=[thread], messagesByConversationId={'base': [dict(content='first')]})
        original = deepcopy(provider)
        result = fixture(SMS, provider=provider)['provider']
        self.assertEqual(provider, original)
        self.assertEqual(result['conversations'][2:], provider['conversations'])
        self.assertEqual(result['messagesByConversationId']['base'], [dict(content='first')])
        for field, value in [('sender', 'Demo Bank'), ('id', 'l1-charge'), ('phoneNumber', '12025550162')]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'Conflicting'):
                fixture(SMS, provider=dict(provider, conversations=[dict(thread, **{field: value})]))
        provider['messagesByConversationId']['l1-where'] = []
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            fixture(SMS, provider=provider)

    def test_reject_stale_fingerprints_and_wrong_selection(self):
        pin = choose(self.raw, initializer=RECEIPT)['apps'][0]['initializer']['fingerprint']
        with self.assertRaisesRegex(ValueError, 'Stale'):
            choose(self.raw, initializer=RECEIPT.replace(pin, 'stale'))
        with self.assertRaisesRegex(ValueError, 'selected targets'):
            choose(self.raw, initializer=CLASSES)

    def test_example_input_checks(self):
        for app, old, new in [(MAIL, 'notices@bank.example.org', 'someone@real.site'),
                              (SMS, '08:31', '25:30'), (SMS, '12025550161', '12025550162'),
                              (SMS, 'Jordan', 'Demo Bank'), (SMS, 'where', 'charge'),
                              (NOTES, 'soup', 'meal'), (NOTES, 'Water plants', ''),
                              (CAL, '15:00', '14:00'), (CAL, "'art'", "'lab'")]:
            source = CLASSES if app == CAL else RECEIPT
            self.assertIn(old, source)
            with self.subTest(app=app, field=old), self.assertRaises(ValueError):
                fixture(app, source.replace(old, new))

    def test_offsets_reject_overflow_and_preserve_the_same_instant(self):
        def received_at(when):
            src = RECEIPT.replace('2026-12-18T08:30+08:00', when)
            return fixture(MAIL, src)['app']['mails'][0]['receivedAt']

        self.assertEqual(received_at('2026-12-18T08:30+08:00'), received_at('2026-12-17T19:30-05:00'))
        for offset in ('+08:77', '-00:60', '+24:00', '+09:99', ''):
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'UTC offset'):
                received_at('2026-12-18T08:30' + offset)

    def test_plain_scripts_and_change_of_input(self):
        plain = scripts(self.raw)
        self.assertNotIn('mtb_seed', plain['setup.py'])
        self.assertNotIn('verify_seed', plain['evaluator.py'])
        a = scripts(self.raw, initializer=RECEIPT)
        b = scripts(self.raw, initializer=RECEIPT.replace('Willow Cafe', '合成 "a" & </script>'))
        self.assertTrue(all(a[f] != b[f] for f in a))

    def test_portable_batch_matches_cli(self):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            links = HERE / 'batch.json'
            for outcome in ('exported', 'unchanged'):
                self.assertEqual(review_batch(links, out=tmp, allow=('L1',))['counts'], {outcome: 2})
            for task, select, source, rule in [
                    ('receipt', 'selection.json', 'initializer.py', 'judge.py'),
                    ('c05', 'classes-selection.json', 'classes-initializer.py', 'classes.py')]:
                folder = tmp / ('cli-' + task)
                subprocess.run([sys.executable, '-B', '-m', 'mtb', 'export', '--selection', HERE / select,
                                '--initializer', HERE / source, '--judge', HERE / rule,
                                '--allow', 'L1', '--out', folder], check=True, capture_output=True,
                               cwd=ROOT.parent, env=dict(os.environ, MTB_HISTORY_DIR=str(tmp/'history')))
                for name in ['setup.py', 'evaluator.py']:
                    self.assertEqual((folder / name).read_bytes(), (tmp / task / name).read_bytes())
                info = json.loads(subprocess.check_output([sys.executable, '-I', 'setup.py', 'describe'], cwd=folder))
                self.assertTrue(all(app['initializer']['sha256'] for app in info['apps']))

    def test_batch_disallows_traversal(self):
        with TemporaryDirectory() as tmp:
            batch = Path(tmp) / 'batch.json'
            for invalid in ('../initializer.py', str(HERE / 'initializer.py'), 1):
                batch.write_text(json.dumps(dict(tasks=[dict(id='a', selection=self.raw, task=self.raw['task'],
                                                               initializer=invalid)])), encoding='utf-8')
                self.assertEqual(review_batch(batch, allow=('L1',))['counts'], {'invalid': 1})
