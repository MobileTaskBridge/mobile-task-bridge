"""Check the starter guides offline. Never run shell commands from a README."""
from copy import deepcopy
import json
from pathlib import Path
import re
from runpy import run_path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from mtb import community


def commands(item):
    blocks = re.findall(r'^```sh\n(.*?)^```$', item.files['README.md'].decode(), re.MULTILINE | re.DOTALL)
    return [shlex.split(line) for block in blocks for line in block.splitlines() if line.strip()]


class CommunityInstructionsTest(TestCase):
    def test_first_install_then_save_replay_and_explicit_reset(self):
        collection = community.Collection()
        for key in ('classes', 'diary', 'prices', 'sms'):
            with self.subTest(task=key):
                item = collection.get(key + '@1', task=True)
                lines = commands(item)
                self.assertIn(['python3', '-m', 'mtb', 'emulator'], lines)
                self.assertIn(['python3', '-m', 'mtb', 'community', 'export', item.key, '--out', 'out/' + key], lines)
                self.assertIn(['cd', 'out/' + key], lines)
                prep = ['python3', 'setup.py', 'prepare'] + (['--offline'] if key == 'sms' else [])
                first, reset = [cmd for cmd in lines if cmd[:3] == ['python3', 'setup.py', 'init']]
                self.assertEqual(first[3:], ['--offline', '--serial', 'SERIAL'])
                self.assertEqual(reset, first + ['--reset'])
                save, replay = [cmd for cmd in lines if cmd[:2] == ['python3', 'evaluator.py']]
                self.assertEqual(save[2:5], ['--serial', 'SERIAL', '--save'])
                self.assertTrue(save[5].endswith('.json'))
                self.assertEqual(replay[2:], ['--replay', save[5], *save[6:]])
                self.assertEqual('--answer' in save, key == 'prices')
                steps = [prep, first, save, replay, reset]
                self.assertEqual(steps, sorted(steps, key=lines.index))
                for app in item.meta['apps'][1:]:
                    self.assertIn(['python3', 'setup.py', 'open', app, '--serial', 'SERIAL'], lines)

    def test_prices_reply_with_and_without_matching_checkout_evidence(self):
        collection = community.Collection()
        item = collection.get('prices@1', task=True)
        replay, = [cmd for cmd in commands(item) if '--replay' in cmd]
        answer = replay[replay.index('--answer') + 1]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            community.write_scripts(collection.build(item), folder)
            setup = run_path(str(folder / 'setup.py'))
            initialize = run_path(str(community.EXAMPLES / 'cases/prices/initializer.py'))['initialize']
            before = {}
            for plan in setup['SPEC']['apps']:
                key, ref = plan['id'], plan['ref']
                app = dict(shops=[dict(id='s_lanjing'), dict(id='shop_self')], items=[], user={},
                           orders=[], footprints=[], checkout=None, taskAudit={})
                expected = initialize(key, dict(app=app), SimpleNamespace(seed=lambda fields: dict(app=fields)))
                app.update(expected['app'])
                proof = dict(sha256=plan['initializer']['sha256'], expected=expected)
                before[key] = dict(app=app, active=ref, registered=[ref], installed=[ref], epoch='test', _mtb_seed=proof)
            after = deepcopy(before)

            def check(status, reply):
                data = dict(id=setup['EXPORT_ID'], before=before, after=after)
                (folder / 'state.json').write_text(json.dumps(data), encoding='utf-8')
                cmd = [sys.executable, '-I', '-B', 'evaluator.py', '--replay', 'state.json']
                if reply is not None:
                    cmd.extend(['--answer', reply])
                result = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=20)
                verdict = json.loads(result.stdout)
                self.assertEqual(verdict['status'], status, verdict)
                self.assertEqual(result.returncode, {'pass': 0, 'fail': 1, 'invalid': 2}[status])

            check('fail', answer)
            tb, jd = [after[k]['app'] for k in item.meta['apps']]

            def line(app, sku):
                phone = next(i for i in app['items'] if '256GB 黑色' in i['title'])
                return dict(itemId=phone['id'], skuDesc=sku, qty=1, price=phone['price'], title=phone['title'])

            tb['checkout'] = dict(shopId='s_lanjing', lines=[line(tb, '颜色:黑色;容量:256GB')])
            jd['taskAudit']['checkoutPreview'] = dict(lines=[line(jd, '黑色 256GB')], couponId='c_digital',
                                                      couponOff=200, total=5599)
            check('pass', answer)
            check('fail', None)
            del jd['taskAudit']
            check('invalid', answer)
