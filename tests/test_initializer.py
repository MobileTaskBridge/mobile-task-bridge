"""L1 author contract, export isolation and evidence checks. No device or network."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from mtb.batch import review_batch
from mtb.catalog import records
from mtb.compare import compare
from mtb.export import choose, scripts, write_pair
from mtb.runtime.initializer import SeedContext, run_initializer, verify_seed

APP = 'mobilegym-plusplus/spotify'
PIN = records()[APP]['fingerprint']
RAW = {'apps': [APP], 'task': 'Check the synthetic queue'}
HEAD = f"TARGETS = {{{APP!r}: {PIN!r}}}\ndef initialize(app_id, before, ctx):\n"
SOURCE = HEAD + "    return ctx.seed({'isPlaying': False})\n"
JUDGE = "def judge(before, after, answer, bridge, cache):\n    return {'right': answer == 'yes'}"
PLAN = choose(RAW, initializer=SOURCE)['apps'][0]


class TestInitializer(unittest.TestCase):
    def test_static_checks_and_pins(self):
        self.assertEqual(PLAN['initializer']['sha256'], sha256(SOURCE.encode()).hexdigest())
        self.assertNotIn('return ctx', repr(PLAN))
        self.assertTrue(PLAN['package'].endswith('.customseed'))
        for invalid in ('', SOURCE.replace(PIN, 'stale'), SOURCE.replace('ctx):', 'ctx=1):'),
                        SOURCE.replace('before,', 'data,'), SOURCE.replace(APP, 'not/selected'),
                        SOURCE + '\nprint(1)', SOURCE.replace('def ', '@print\ndef '),
                        SOURCE.replace('ctx):', 'ctx: print(1)):'), SOURCE.replace('TARGETS', 'targets'),
                        SOURCE.replace('}', f', {APP!r}: {PIN!r}}}', 1)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                choose(RAW, initializer=invalid)
        with self.assertRaises(ValueError):
            choose({'example': 'music-handoff'}, initializer=SOURCE)
        with self.assertRaises(ValueError):
            choose(dict(RAW, initializer=SOURCE))
        self.assertNotIn('SeedContext', scripts(RAW)['setup.py'])

    def test_portable_pair_never_executes_hook_during_export_describe_or_replay(self):
        with TemporaryDirectory() as root:
            root = Path(root)
            source = HEAD + "    raise RuntimeError('must run only at init')\n"
            write_pair(RAW, root, initializer=source, judge=JUDGE)
            description = json.loads(subprocess.check_output(
                [sys.executable, '-I', str(root/'setup.py'), 'describe']))
            self.assertEqual(description['apps'][0]['initializer']['sha256'], sha256(source.encode()).hexdigest())
            tag = (root/'setup.py').read_text(encoding='utf-8').splitlines()[1].split()[-1]
            seed = {'app': {'isPlaying': False}}
            proof = dict(sha256=sha256(source.encode()).hexdigest(), expected=seed)
            state = dict(seed, epoch='device', registered=['spotify'], installed=['spotify'], active='spotify')
            evidence = dict(id=tag, before={APP: dict(state, _mtb_seed=proof)}, after={APP: state})
            path = root/'state.json'
            for expected in ('pass', 'invalid', 'invalid'):
                path.write_text(json.dumps(evidence), encoding='utf-8')
                proc = subprocess.run([sys.executable, '-I', str(root/'evaluator.py'),
                                       '--answer', 'yes', '--replay', str(path)], capture_output=True)
                self.assertEqual(json.loads(proc.stdout)['status'], expected)
                if expected == 'pass':
                    self.assertTrue(compare(path)['same'])
                    evidence['before'][APP]['app'] = {'isPlaying': 0}
                else:
                    evidence['before'][APP] = state

    @patch('mtb.runtime.initializer.wait_for', return_value=True)
    def test_readback_and_noop_rejection(self, wait):
        first = dict(epoch='1', app={'isPlaying': True})
        with patch('mtb.runtime.initializer.snapshot', return_value=first), patch('mtb.runtime.initializer.time.sleep'):
            with self.assertRaisesRegex(ValueError, 'readback'):
                run_initializer(Mock(), PLAN, None, first, SOURCE)
            with self.assertRaisesRegex(ValueError, 'changed'):
                run_initializer(Mock(), PLAN, None, first, SOURCE + ' ')
        after = dict(epoch='1', app={'isPlaying': False, 'unrelated': 'value'})
        device = Mock()
        with patch('mtb.runtime.initializer.snapshot', return_value=after), patch('mtb.runtime.initializer.time.sleep'):
            actual = run_initializer(device, PLAN, None, first, SOURCE)
            verify_seed(PLAN, actual)
            self.assertTrue(first['app']['isPlaying'])
            self.assertIn('mtb_seed', device.shell.call_args.args)
            self.assertEqual(device.shell.call_count, 2)
            actual['app']['isPlaying'] = True
            with self.assertRaises(ValueError):
                verify_seed(PLAN, actual)

    def test_integral_float_in_store_and_rejected_seed(self):
        state = {'app': {'items': [{'price': 89}]}}
        state['_mtb_seed'] = dict(sha256=PLAN['initializer']['sha256'],
                                  expected={'app': {'items': [{'price': 89.0}]}})
        verify_seed(PLAN, state)
        device = Mock()
        with patch('mtb.runtime.initializer.secrets.token_hex', return_value='mock'):
            device.adb.return_value = b'{"request":"mock","value":null}'
            with self.assertRaisesRegex(ValueError, 'seed hook'):
                SeedContext(device, PLAN, None).seed({'price': 89.0})

    def test_payload_limits_and_driver(self):
        device = Mock()
        for bad in ({}, {'x': float('nan')}, {'nested': [{'__proto__': 1}]}, {'x': 'x'*200000}):
            with self.assertRaises(ValueError):
                SeedContext(device, PLAN, None).seed(bad)
        with self.assertRaises(ValueError):
            SeedContext(device, dict(PLAN, driver='native'), None).seed({'app': 1})
        device.shell.assert_not_called()

    def test_one_initializer_can_target_a_subset(self):
        notes = 'mobilegym-plusplus/notes'
        raw = dict(RAW, apps=[APP, notes])
        selected, original = choose(raw, initializer=SOURCE)['apps']
        self.assertIn('initializer', selected)
        self.assertNotIn('initializer', original)
        self.assertNotIn('customseed', original['package'])
        with self.assertRaisesRegex(ValueError, 'one initialization'):
            mail = 'digiworld/email'
            choose({'apps': [mail], 'restore': {mail: True}},
                   initializer=SOURCE.replace(APP, mail).replace(PIN, records()[mail]['fingerprint']))

    @patch('mtb.runtime.initializer.time.sleep')
    def test_provider_payload_restricted_to_the_matching_store(self, sleep):
        device = Mock()
        for driver, store in (('local_web', 'provider'), ('mobilegym', 'os'), ('mobilegym', 'other')):
            with self.assertRaisesRegex(ValueError, 'provider'):
                SeedContext(device, dict(PLAN, driver=driver), None).seed({'key': 1}, store=store)
        device.shell.assert_not_called()
        with patch('mtb.runtime.initializer.secrets.token_hex', return_value='mock'):
            device.adb.return_value = b'{"request":"mock","value":true}'
            ctx = SeedContext(device, PLAN, None)
            expected = ctx.seed({'items': ['示例']}, store='provider')
            self.assertEqual(expected, {'provider': {'items': ['示例']}})
            wire = device.shell.call_args_list[0].args[-1].split()[2]
            self.assertEqual(json.loads(b64decode(wire)), expected)
            with self.assertRaisesRegex(ValueError, 'one MobileGym'):
                ctx.seed({'field': 1})
        baseline = dict(expected, _mtb_seed=dict(sha256=PLAN['initializer']['sha256'], expected=expected))
        verify_seed(PLAN, baseline)
        with self.assertRaisesRegex(ValueError, 'provider'):
            verify_seed(PLAN, dict(app=expected['provider'], _mtb_seed=baseline['_mtb_seed']))

    def test_batch_trusted_file_binding(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root/'batch.json'
            row = dict(id='radio', selection=RAW, task=RAW['task'], initializer='custom.py', judge='judge.py')
            path.write_text(json.dumps(dict(tasks=[row])), encoding='utf-8')
            (root/'custom.py').write_text(SOURCE, encoding='utf-8')
            (root/'judge.py').write_text(JUDGE, encoding='utf-8')
            for status in ('exported', 'unchanged'):
                self.assertEqual(review_batch(path, allow=('L1',), out=root/'out')['counts'], {status: 1})
            (root/'custom.py').write_text(SOURCE.replace('False', 'True'), encoding='utf-8')
            self.assertEqual(review_batch(path, allow=('L1',), out=root/'out')['counts'], {'invalid': 1})
            row['initializer'] = '../custom.py'
            path.write_text(json.dumps(dict(tasks=[row])), encoding='utf-8')
            self.assertEqual(review_batch(path, allow=('L1',))['counts'], {'invalid': 1})
