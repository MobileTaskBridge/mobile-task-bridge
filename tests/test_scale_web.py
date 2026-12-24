"""Portable tests for independent web packages. Fixtures contain no upstream assets."""
import hashlib
import ssl
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from mtb.runtime.scale_freeze import freeze_scale, frozen_photos, scale_connection

from mtb.catalog import DRIVERS, read, records
from mtb.export import choose, scripts
from mtb.runtime.probes import check_scale_web_snapshot, web_read
from mtb.runtime.scale_web import scale_inputs, scale_site
from tools import scale_web


def fixture(root):
    page = root / 'csdn'
    (page / 'js').mkdir(parents=True)
    scripts = []
    for name in ('store', 'router', 'main'):
        (page / 'js' / (name + '.js')).write_bytes(b'// example')
        scripts.append(f'<script src="js/{name}.js"></script>')
    scripts.extend([
        '<script src="https://niumascript.com/scalewob-env/scalewob-bridge.js"></script>',
        '<script>window.scalewobBridge = new ScaleWoBBridge();</script>',
        '<script src="https://niumascript.com/scalewob-env/event-recorder.js"></script>',
    ])
    (page / 'index.html').write_text('\n'.join(scripts), encoding='utf-8')
    for name in ['env.json', 'debug.html', 'README.md', 'last_raw_response.txt']:
        (page / name).write_bytes(b'private fixture')
    return page


class ScaleWebTest(unittest.TestCase):
    def test_independent_official_locks(self):
        plans = {}
        scale_web.add_plans(plans, read('catalog.json'))
        self.assertEqual(plans, {k: v for k, v in DRIVERS.items() if k.startswith('scalewob/')})
        self.assertEqual(len(plans), 93)
        self.assertEqual(len({v['package'] for v in plans.values()}), 93)
        self.assertEqual(sum(len(v['queries']) for v in plans.values()), 2258)
        self.assertEqual(sum(v['queries'][0].startswith('local:') for v in plans.values()), 28)
        catalog = records()
        self.assertTrue(all(not catalog[k]['requires_local'] for k in plans))
        self.assertTrue(all(p['driver'] == 'scale_web' and 'apk' not in p['files'] for p in plans.values()))

    @patch('mtb.runtime.scale_freeze.scale_download')
    def test_locked_download_and_offline_cache(self, download):
        data = b'page'
        download.return_value = data
        entry = [len(data), hashlib.sha256(data).hexdigest()]
        inventory = {'ref': 'demo', 'files': {'index.html': entry, 'js/demo.js': entry}}

        def plan():
            digest = hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
            return dict(ref='demo', source_lock=dict(sha256=digest))

        with TemporaryDirectory() as directory:
            cache = Path(directory)
            with self.assertRaises(FileNotFoundError):
                freeze_scale(plan(), inventory, cache, offline=True)
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                freeze_scale(plan(), inventory, cache, pin='bad')
            download.assert_not_called()
            root = freeze_scale(plan(), inventory, cache)
            self.assertEqual(download.call_count, 2)
            self.assertEqual(freeze_scale(plan(), inventory, cache, offline=True), root)
            (root / 'demo/js/demo.js').write_bytes(b'fake')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                freeze_scale(plan(), inventory, cache)
            self.assertEqual(download.call_count, 2)
            inventory['files']['../bad.js'] = entry
            with self.assertRaisesRegex(ValueError, 'resource path'):
                freeze_scale(plan(), inventory, cache)
            del inventory['files']['../bad.js']
            inventory['files']['index.html'] = [len(data), '0' * 64]
            with self.assertRaisesRegex(ValueError, 'inventory'):
                freeze_scale({'ref': 'demo', 'source_lock': {'sha256': ''}}, inventory, cache)
            with self.assertRaisesRegex(ValueError, 'changed'):
                freeze_scale(plan(), inventory, cache)

    @patch('mtb.runtime.scale_freeze.http.client.HTTPSConnection')
    def test_only_expiry_with_a_matching_explicit_pin(self, connect):
        error = ssl.SSLCertVerificationError()
        error.verify_message = 'fixture'
        error.verify_code = 10
        failed, retry = Mock(), Mock()
        failed.connect.side_effect = error
        retry.sock.getpeercert.return_value = b'leaf'
        connect.side_effect = [failed, failed, retry, failed, retry, failed]
        with self.assertRaisesRegex(ValueError, 'TLS verification'):
            scale_connection(None)
        with self.assertRaisesRegex(ValueError, 'differs'):
            scale_connection('0' * 64)
        retry.request.assert_not_called()
        pin = hashlib.sha256(b'leaf').hexdigest()
        self.assertIs(scale_connection(pin), retry)
        self.assertFalse(retry.auto_open)
        error.verify_code = 20
        with self.assertRaisesRegex(ValueError, 'TLS verification'):
            scale_connection(pin)
        self.assertEqual(connect.call_count, 6)

    def test_photo_selection_stays_stable_when_cache_grows(self):
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            blobs = cache / 'blobs'
            blobs.mkdir()
            keys = ['photo-1-abc', 'photo-2-def']
            media = {k: [len(k), hashlib.sha256(k.encode()).hexdigest()] for k in keys}
            for k in keys:
                (blobs / media[k][1]).write_bytes(k.encode())
                photos = frozen_photos(cache, media, True, None, cache / 'site')
                self.assertEqual(photos, {'photos/photo-1-abc.jpg': keys[0].encode()})
            (blobs / media[keys[0]][1]).unlink()
            with self.assertRaises(FileNotFoundError):
                frozen_photos(cache, media, True, None, cache / 'site')

    def test_local_source_hash_allowlist_and_excluded_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            page = fixture(root)
            lock, libs, site = scale_inputs(root, 'csdn')
            self.assertEqual(libs, [])
            self.assertEqual(set(site), {'index.html', 'js/main.js', 'js/store.js', 'js/router.js'})
            self.assertNotIn(b'ScaleWoBBridge', site['index.html'])
            self.assertNotIn(b'niumascript', site['index.html'])
            plan = dict(page_lock=lock, ref='csdn', files={})
            self.assertEqual(site, scale_site(plan, root, {}))
            (page / 'env.json').write_bytes(b'not included')
            self.assertEqual(site, scale_site(plan, root, {}))
            (page / 'js/main.js').write_bytes(b'// changed')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                scale_site(plan, root, {})
            for ref in ('../csdn', 'a/b', 'A..B'):
                with self.assertRaisesRegex(ValueError, 'identifier'):
                    scale_inputs(root, ref)
            with self.assertRaisesRegex(ValueError, 'scalewob-dir'):
                scale_inputs(None, 'csdn')
            entry = page / 'index.html'
            initial = entry.read_bytes()
            for path in (b'../test.js', b'/tmp/test.js', b'https://example.org/main.js'):
                entry.write_bytes(initial.replace(b'js/main.js', path))
                with self.assertRaises(ValueError):
                    scale_inputs(root, 'csdn')

    def test_links_are_rejected(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            page = fixture(root)
            file = page / 'js/main.js'
            file.unlink()
            try:
                file.symlink_to(page / 'js/store.js')
            except (NotImplementedError, OSError):
                self.skipTest('Symlinks are not available in this environment')
            with self.assertRaisesRegex(ValueError, 'Linked'):
                scale_inputs(root, 'csdn')

    def test_projection_and_private_export(self):
        key = 'scalewob/amap'
        raw = {'apps': [key, 'scalewob/wechat'], 'observe': {key: ['state:favorites']}}
        plan, wechat = choose(raw)['apps']
        self.assertNotEqual(plan['package'], wechat['package'])
        self.assertNotIn('start_url', plan)
        pair = scripts(raw)
        self.assertIn('--scalewob-dir', pair['setup.py'])
        self.assertIn('--scalewob-cert-sha256', pair['setup.py'])
        self.assertNotIn('huggingface.co', pair['setup.py'])
        self.assertNotIn('gmail_clone_db', pair['setup.py'])
        for value in ['__proto__', 'state:constructor', 'state:user.name', 'local:other', 'eval("x")']:
            with self.assertRaisesRegex(ValueError, 'Unsupported observation'):
                choose(dict(raw, observe={key: [value]}))
        device = Mock()
        state = dict(ref='amap', app={'state:favorites': []}, pageStart=200)
        def answer(*args, **kwargs):
            sent = device.shell.call_args.args
            self.assertEqual(sent[-2:], ('fields', '[' + str(plan['queries'].index('state:favorites')) + ']'))
            nonce = sent[sent.index('request') + 1]
            return json.dumps(dict(value=state, request=nonce, epoch='episode')).encode()
        device.adb.side_effect = answer
        data = web_read(device, plan)
        self.assertEqual(data['app'], state['app'])
        for change in [dict(ref='other'), dict(app={}), dict(app={'state:other': []}), dict(pageStart=None),
                       dict(epoch=''), dict(pageStart=True), dict(pageStart=0)]:
            with self.assertRaises(ValueError):
                check_scale_web_snapshot(plan, dict(data, **change))
        with self.assertRaisesRegex(ValueError, 'seed'):
            web_read(device, plan, {'seed': 0})
