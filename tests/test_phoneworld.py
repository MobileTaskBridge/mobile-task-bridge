from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree

from mtb.catalog import DRIVERS, ROOT, read, records
from mtb.export import assets_for, choose, write_pair
from mtb.runtime.phoneworld import build_phoneworld, phone_sources, phone_open_helper
from mtb.runtime.phoneworld import PHONE_NOTICES, PHONE_REVISION, phone_source_cache
from mtb.runtime.probes import phone_export

APP = 'phoneworld/mjd'


class SourceBuildTest(unittest.TestCase):
    def test_revision_and_observation_metadata(self):
        inventory = read('phoneworld-files.json')
        self.assertEqual(inventory['revision'], PHONE_REVISION)
        plans = {k: d for k, d in DRIVERS.items() if d['driver'] == 'phoneworld'}
        self.assertEqual({key.split('/')[1] for key in plans}, set(inventory['apps']))
        for key, spec in inventory['apps'].items():
            self.assertEqual(plans['phoneworld/' + key]['package'], spec['package'])
            self.assertEqual(plans['phoneworld/' + key]['database'], spec['database'])
        self.assertEqual(len(plans), 34)
        self.assertEqual(sum(bool(p.get('open_at_launch')) for p in plans.values()), 12)
        self.assertEqual(sum(bool(p.get('omit_animation_labels')) for p in plans.values()), 3)
        self.assertEqual(sum(len(v['files']) for v in inventory['apps'].values()), 2560)
        for key, plan in plans.items():
            r = records()[key]
            self.assertFalse(r['requires_local'])
            self.assertEqual(r['license'], 'PhoneWorld Research License')
            self.assertTrue(r['license_url'].endswith('/LICENSE'))
            self.assertEqual(r['readers']['tables'].keys(), r['observations']['counts'].keys())
            self.assertEqual(r['languages'], ['zh'])
            self.assertEqual(r['language_basis'], 'android')
            self.assertEqual(r['database'], plan['database'])
            self.assertTrue(all(not s.endswith(('.jar', '.apk', 'gradle')) for s in inventory['apps'][r['ref']]['files']))
        self.assertEqual(sum(len(records()[k]['readers']['tables']) for k in plans), 266)
        self.assertEqual(records()[APP]['stage'], 'verified')
        self.assertIn('cart', records()[APP]['readers']['tables'])

    def test_bom_metadata_on_cold_build(self):
        project = assets_for(choose({'apps': [APP]}))['phoneworld']['project']
        config = ElementTree.fromstring(project['gradle/verification-metadata.xml'])
        ns = {'': 'https://schema.gradle.org/dependency-verification'}
        self.assertEqual(config.findtext('configuration/verify-metadata', namespaces=ns), 'true')
        expected = {
            'kotlinx-coroutines-bom-1.6.4.pom': 'ab2614855fba66aa8a42514dbe3d5a884315ffe1ed63f5932e710a8006245ce1',
            'kotlinx-coroutines-bom-1.8.0.pom': '1239e9dbe1397cd5971342956b2511bc3ace7b641842e4372a088dcfa8b9ad55',
            'guava-parent-33.3.1-jre.pom': '55441db27e8869dfefe053059bdf478bdc7e95585642bf391f0023345fd56287',
            'junit-bom-5.10.2.module': 'de23b114b3e4119a8fe6eb17bed5a3852816698bace67071579d6d927ebb080a',
            'junit-bom-5.11.0-M2.module': '86477abcf490d6ca059aa9973cb108d22a506f49d1a5569bb32cc6cbf43c2cce',
        }
        for name, value in expected.items():
            path = f"components/component/artifact[@name='{name}']/sha256"
            self.assertEqual([node.get('value') for node in config.findall(path, ns)], [value])

    def test_untrusted_checkout_scripts_are_ignored(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / 'apps_source/mjd/app/src/main'
            (base / 'assets').mkdir(parents=True)
            (base / 'assets/seed.json').write_bytes(b'{}')
            (base / 'not-declared').write_text('ignored', encoding='utf-8')
            (root / 'settings.gradle').write_text('ignored', encoding='utf-8')
            dest = root / 'dest'
            good = {'assets/seed.json': sha256(b'{}').hexdigest()}
            phone_sources(root, 'mjd', good, dest)
            self.assertEqual([f for f in dest.rglob('*') if f.is_file()], [dest / 'assets/seed.json'])
            for bad in ('../escape', '/absolute', r'..\outside', 'assets//foo'):
                with self.assertRaises(ValueError):
                    phone_sources(root, 'mjd', {bad: '0' * 64}, dest)
            with self.assertRaisesRegex(ValueError, 'differs'):
                phone_sources(root, 'mjd', {'assets/seed.json': '0' * 64}, dest)
            with self.assertRaisesRegex(ValueError, 'adjustment'):
                phone_sources(root, 'mjd', good, dest, {'assets/seed.json': '0' * 64})
            with self.assertRaisesRegex(ValueError, 'helper'):
                phone_open_helper(dest, 'mjd', {'helper': 'bad()'})

    @patch('mtb.runtime.phoneworld.run_command')
    def test_standalone_and_invalid_cache(self, command):
        spec = choose({'apps': [APP]})
        p = spec['apps'][0]
        t = assets_for(spec)
        self.assertEqual(list(t['phoneworld']['apps']), ['mjd'])
        self.assertIn('gradle/verification-metadata.xml', t['phoneworld']['project'])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            setup, _ = write_pair({'apps': [APP]}, root)
            scope = runpy.run_path(setup)
            self.assertFalse(scope['describe'](spec)['apps'][0]['requires_local'])
            with self.assertRaisesRegex(FileNotFoundError, 'Offline PhoneWorld cache miss'):
                scope['build_phoneworld'](p, root, t, True, None)
            with self.assertRaisesRegex(ValueError, 'inventory'):
                build_phoneworld(dict(p, inventory_sha256='bad'), root, t, True, None)
            ident = [p['package'], t['phoneworld']['apps']['mjd'], t['phoneworld']['project']]
            cached = root / 'built' / sha256(json.dumps(ident, sort_keys=True).encode()).hexdigest()
            cached.mkdir(parents=True)
            (cached / 'sha256').write_text('0' * 64, encoding='ascii')
            (cached / 'research.apk').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'cache mismatch'):
                build_phoneworld(p, root, t, True, None)
            command.assert_not_called()

    @patch('mtb.runtime.phoneworld.phone_source_cache')
    def test_checkout_override_never_falls_back_to_download(self, download):
        spec = choose({'apps': [APP]})
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                build_phoneworld(spec['apps'][0], root, assets_for(spec), False, root / 'missing')
        download.assert_not_called()

    def test_approved_observation_shapes(self):
        for query in ('ui:visible', 'rows:cart:bad field', 'rows:cart:id;DROP', 'files/seed.json'):
            with self.assertRaises(ValueError):
                choose({'apps': [APP], 'observe': {APP: [query]}})
        with self.assertRaises(ValueError):
            choose({'apps': [APP], 'restore': {APP: True}})
        pair = choose({'apps': [APP, 'digiworld/email'], 'observe': {APP: ['rows:cart:id']}})
        self.assertEqual(pair['apps'][0]['observe'], ['rows:cart:id'])


class DownloadTest(unittest.TestCase):
    def setUp(self):
        cache = TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name).resolve()
        self.files = {'assets/seed.json': sha256(b'seed').hexdigest()}
        self.input = 'apps_source/mjd/app/src/main/assets/seed.json'
        self.base = f'https://raw.githubusercontent.com/EthanLeo-LYX/PhoneWorld/{PHONE_REVISION}/'
        self.cached = self.root / 'phoneworld' / PHONE_REVISION

    def fake_file(self, request, timeout):
        self.assertTrue(request.full_url.startswith(self.base))
        name = request.full_url.removeprefix(self.base)
        self.assertIn(name, [self.input, *PHONE_NOTICES])
        response = BytesIO(b'seed' if name == self.input else b'notice')
        response.geturl = lambda: request.full_url
        return response

    def test_exported_fetch_and_offline_reuse(self):
        setup, _ = write_pair({'apps': [APP]}, self.root / 'scripts')
        fetch = runpy.run_path(setup)['phone_source_cache']
        runtime = fetch.__globals__
        self.assertEqual(runtime['PHONE_NOTICES'], PHONE_NOTICES)
        runtime['PHONE_NOTICES'] = {name: sha256(b'notice').hexdigest() for name in PHONE_NOTICES}
        runtime['urlopen'] = network = Mock(side_effect=self.fake_file)
        self.assertEqual(fetch(self.root, 'mjd', self.files, False), self.cached)
        self.assertEqual(network.call_count, len(PHONE_NOTICES) + 1)
        self.assertEqual((self.cached / self.input).read_bytes(), b'seed')
        network.reset_mock()
        fetch(self.root, 'mjd', self.files, True)
        fetch(self.root, 'mjd', self.files, False)
        (self.cached / self.input).write_bytes(b'tampered')
        for offline in (True, False):
            with self.assertRaisesRegex(ValueError, 'source cache mismatch'):
                fetch(self.root, 'mjd', self.files, offline)
        (self.cached / self.input).unlink()
        with self.assertRaisesRegex(FileNotFoundError, 'Offline PhoneWorld'):
            fetch(self.root, 'mjd', self.files, True)
        network.assert_not_called()
        fetch(self.root, 'mjd', self.files, False)
        self.assertEqual(network.call_count, 1)

    @patch('mtb.runtime.phoneworld.PHONE_NOTICES', {})
    @patch('mtb.runtime.phoneworld.urlopen')
    def test_no_download_for_invalid_source(self, network):
        for name in ('../escape', '/absolute', r'bad\file', 'assets//seed', 'file?raw=1'):
            with self.assertRaisesRegex(ValueError, 'input name'):
                phone_source_cache(self.root, 'mjd', {name: 'f' * 64}, False)
        with self.assertRaisesRegex(ValueError, 'research app name'):
            phone_source_cache(self.root, '../mjd', self.files, False)
        network.assert_not_called()

    @patch('mtb.runtime.phoneworld.PHONE_NOTICES', {})
    @patch('mtb.runtime.phoneworld.time.sleep')
    @patch('mtb.runtime.phoneworld.urlopen')
    def test_retry_and_invalid_download(self, network, sleep):
        network.side_effect = self.fake_file
        with self.assertRaisesRegex(ValueError, 'Unexpected PhoneWorld source bytes'):
            phone_source_cache(self.root, 'mjd', {'assets/seed.json': '0' * 64}, False)
        self.assertFalse((self.cached / self.input).exists())
        network.side_effect = OSError('interrupted')
        with self.assertRaisesRegex(RuntimeError, '--phoneworld-src'):
            phone_source_cache(self.root, 'mjd', self.files, False)
        self.assertEqual(sleep.call_count, 2)
        self.assertFalse((self.cached / self.input).exists())
        network.side_effect = self.fake_file
        phone_source_cache(self.root, 'mjd', self.files, False)
        self.assertEqual((self.cached / self.input).read_bytes(), b'seed')


class SnapshotTest(unittest.TestCase):
    def test_stable_capture_requires_agreement(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / 'test.db'
            db = sqlite3.connect(path)
            try:
                db.execute('CREATE TABLE cart(id INTEGER PRIMARY KEY, name TEXT)')
                db.commit()
                empty = path.read_bytes()
                db.execute('INSERT INTO cart VALUES(1, "Tea")')
                db.commit()
                full = path.read_bytes()
            finally:
                db.close()
            dev = Mock()
            dev.shell.return_value = 'jd.db'
            dev.adb.side_effect = [empty, full, full]
            query = 'rows:cart:id,name'
            with patch('mtb.runtime.android.time.sleep'):
                r = phone_export(dev, dict(DRIVERS[APP], observe=[query]), folder, 'initial')
            self.assertEqual(r['tables'], ['cart'])
            self.assertEqual(r[query], [{'id': 1, 'name': 'Tea'}])
            self.assertEqual(r['sha256'], sha256(full).hexdigest())
            self.assertEqual(dev.adb.call_count, 3)
            self.assertTrue(all(c.args[3] == 'cat' for c in dev.adb.call_args_list))

    def test_reject_wal_and_paths(self):
        dev = Mock()
        dev.shell.return_value = 'jd.db\njd.db-wal'
        with self.assertRaisesRegex(ValueError, 'WAL'):
            phone_export(dev, DRIVERS[APP], Path('.'), 'initial')
        with self.assertRaisesRegex(ValueError, 'Invalid research database'):
            phone_export(dev, dict(DRIVERS[APP], database='../bad.db'), Path('.'), 'initial')
        dev.adb.assert_not_called()


if __name__ == '__main__':
    unittest.main()
