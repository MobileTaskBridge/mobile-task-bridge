"""Offline checks of app selection, isolation, provenance and UI-only observation."""
import copy
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from mtb.catalog import DRIVERS, ROOT, read, records
from mtb.export import assets_for, choose, scripts
from mtb.runtime.android import Device
from mtb.runtime.mobilegym import include_optional_app, mobilegym_site
from mtb.runtime.probes import check_mobilegym_snapshot, read_visible, visible_nodes
from mtb.runtime.session import native_artifact
from tools import mobilegym


class MobileGymTest(unittest.TestCase):
    def test_inventory_lock(self):
        inventory = read('mobilegym-files.json')
        expected = {}
        mobilegym.add_plans(expected, inventory)
        self.assertEqual(expected, {k: v for k, v in DRIVERS.items() if k.startswith('mobilegym-plusplus/')
                                    and v.get('inventory_sha256')})
        self.assertEqual(len(expected), 62)
        self.assertEqual(len({v['package'] for v in expected.values()}), len(expected))
        for ref, app in inventory['apps'].items():
            with self.subTest(ref=ref):
                paths = set(app['blobs'])
                self.assertIn(app['component'], paths)
                self.assertIn(app['directory'] + '/manifest.ts', paths)
                self.assertEqual([k for k in paths if k.endswith('App.tsx') and k.count('/') == 2],
                                 [app['component']])
                self.assertFalse(any(t.startswith(('/', '..')) or '\\' in t for t in paths))
                self.assertFalse(any(t.endswith(('.sh', '.py', '.pyc')) for t in paths))
                self.assertEqual(any(t.startswith('public/sdcard/') for t in paths), ref in mobilegym.SDCARD)
        with self.assertRaisesRegex(ValueError, 'tree'):
            mobilegym.inventory({'truncated': True, 'tree': []}, {})

    def test_three_versions_one_name(self):
        ids = [family + '/alipay' for family in ('mobilegym', 'mobilegym-plusplus', 'foldmobilegym')]
        selected = choose({'apps': ids})
        self.assertEqual(len({p['package'] for p in selected['apps']}), 3)
        bundle = assets_for(selected)
        self.assertIn('alipay', bundle)
        self.assertNotIn('single', bundle)
        for family, n in [('mobilegym', 27), ('foldmobilegym', 37)]:
            self.assertEqual(set(bundle['gyms'][family]['apps']), {'alipay'})
            inventory = read(family + '-extra.json')
            expected = {}
            mobilegym.add_family_plans(expected, inventory, family)
            self.assertEqual(len(expected), n)
            self.assertEqual(expected, {k: v for k, v in DRIVERS.items() if k.startswith(family + '/')})
            self.assertEqual(inventory['base'], bundle['gyms'][family]['base'])
            for ref, app in inventory['apps'].items():
                row = records()[family + '/' + ref]
                self.assertEqual(row['language_basis'], 'android')
                self.assertEqual(app['optional'], bool(row.get('source_only')))
                self.assertEqual([k for k in app['blobs'] if k.endswith('/manifest.ts') and k.count('/') == 2],
                                 [app['directory'] + '/manifest.ts'])
            with self.assertRaisesRegex(ValueError, 'tree'):
                mobilegym.family_inputs({'truncated': True, 'tree': []}, {}, family)
        selected['apps'][0]['inventory_sha256'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'inventory'):
            assets_for(selected)

    def test_fold_optional_module_only(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            rule = root / 'os/PackageManagerService.ts'
            rule.parent.mkdir()
            other = b"    '!../apps/Other/manifest.ts',"
            line = b"    '!../apps/Fitness/manifest.ts',"
            rule.write_bytes(other + b'\r\n' + line + b'\r\n')
            with self.assertRaises(ValueError):
                include_optional_app(root, 'mobilegym', 'apps/Fitness')
            include_optional_app(root, 'foldmobilegym', 'apps/Fitness')
            self.assertEqual(rule.read_bytes(), other + b'\r\n\r\n')
            with self.assertRaises(ValueError):
                include_optional_app(root, 'foldmobilegym', 'apps/Fitness')
            rule.write_bytes(line + line)
            with self.assertRaises(ValueError):
                include_optional_app(root, 'foldmobilegym', 'apps/Fitness')

    def test_per_family_registry(self):
        for ref, stores in [('appstore', []), ('calculator', ['calculator']), ('sms', ['contacts', 'sms'])]:
            plan = dict(ref=ref, gym_family='foldmobilegym')
            data = dict(active=ref, installed=[ref], registered=stores, app={})
            check_mobilegym_snapshot(plan, data)
            with self.assertRaises(ValueError):
                check_mobilegym_snapshot({'ref': ref}, data)
            with self.assertRaises(ValueError):
                check_mobilegym_snapshot(plan, dict(data, installed=[ref, 'contacts']))

    def test_only_selected_apps_are_packaged(self):
        picked = choose({'apps': ['mobilegym-plusplus/' + k for k in ('didi', 'weather', 'alipay')]})
        bundle = assets_for(picked)
        self.assertEqual(set(bundle['single']['apps']), {'didi', 'weather'})
        self.assertIn('alipay', bundle)
        self.assertNotIn('apps/Map/MapApp.tsx', bundle['single']['apps']['didi']['blobs'])
        self.assertNotIn('system/Settings/manifest.ts', bundle['single']['apps']['weather']['blobs'])
        broken = copy.deepcopy(picked)
        broken['apps'][0]['inventory_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'inventory'):
            assets_for(broken)

    def test_source_validation_precedes_build(self):
        with TemporaryDirectory() as tmp, patch('mtb.runtime.mobilegym.shutil.which', return_value='node'), \
                patch('mtb.runtime.mobilegym.run_command', return_value=b'24.0.0') as run:
            root = Path(tmp)
            (root / 'test.ts').write_bytes(b'wrong')
            for i, (name, reason) in enumerate([('../escape.ts', 'Unsafe'), ('test.ts', 'Wrong')]):
                dest = root / str(i)
                dest.mkdir()
                files = {'inventory': {'base': mobilegym.BASE, 'blobs': {name: '0' * 40}}}
                with self.assertRaisesRegex(ValueError, reason):
                    mobilegym_site(files, dest, root, offline=True, source=root)
            self.assertEqual(run.call_count, 2)

    def test_reject_wrong_app_or_store(self):
        for ref, stores in [('didi', ['map', 'didi']), ('weather', ['weather', 'settings']),
                            ('calculator', []), ('taobao', ['taobao'])]:
            data = dict(active=ref, registered=stores, installed=[ref], app={})
            check_mobilegym_snapshot({'ref': ref}, data)
            for mutation in [dict(registered=stores + ['other']), dict(installed=[ref, 'extra']),
                             dict(active='other'), dict(app=None), dict(registered=[1])]:
                with self.assertRaises(ValueError):
                    check_mobilegym_snapshot({'ref': ref}, {**data, **mutation})
        with self.assertRaises(ValueError):
            check_mobilegym_snapshot({'ref': 'calculator'},
                                     dict(active='calculator', registered=[], installed=['calculator'], app={'x': 1}))


class NativeTest(unittest.TestCase):
    def test_provenance_and_artifacts(self):
        expected = {k: v for k, v in DRIVERS.items() if v['driver'] == 'native'}
        self.assertEqual(len(expected), 77)
        self.assertIn('upstream/tempus', expected)
        self.assertNotIn('gma/tempus', expected)
        self.assertEqual(expected['upstream/tempus']['package'], 'com.eddyizm.degoogled.tempus')
        self.assertEqual(len({r['package'] for r in expected.values()}), len(expected))
        for key in expected:
            app = records()[key]
            self.assertEqual(app['app_type'], 'open_source')
            self.assertIn(app['distribution'], {'AndroidWorld', 'F-Droid', 'GitHub Releases', 'Proton'})
            if app['distribution'] == 'AndroidWorld':
                self.assertIn('AndroidWorld', app['used_by'])
                self.assertNotEqual(app['source'], 'AndroidWorld')
            else:
                self.assertTrue(app['license'])
                if app.get('rolling_download'):
                    self.assertEqual(key, 'upstream/proton-calendar')
                else:
                    self.assertIn('fallback', expected[key]['files']['apk'])
        self.assertEqual({a['name'] for a in records().values() if a.get('anyapp_tasks', 0) and
                          a['app_type'] == 'system'}, {'Google Clock', 'Google Contacts', 'Google Messages'})
        self.assertEqual(len({r['declared_package'] for r in records().values()
                              if r.get('anyapp_tasks') and r['app_type'] == 'open_source'}), 47)
        vlc = dict(expected['upstream/vlc'], id='upstream/vlc')
        self.assertNotEqual(native_artifact(vlc, 'x86_64'), native_artifact(vlc, 'arm64-v8a'))
        with self.assertRaisesRegex(ValueError, 'no locked APK'):
            native_artifact(vlc, 'x86')

    def test_unmarked_native_install_is_never_reset(self):
        device = Mock()
        device.installed_digest.return_value = 'same'
        device.shell.return_value = ''
        with self.assertRaisesRegex(RuntimeError, 'unmarked native'):
            Device.provision(device, {'org.test': {'native': True, 'sha256': 'same'}}, True)
        device.adb.assert_not_called()
        self.assertEqual(device.shell.call_count, 1)
        self.assertEqual(device.shell.call_args.args[0], 'cat')

    def test_visible_observation_is_explicit(self):
        case = json.loads((ROOT.parent / 'examples/expense-ui/selection.json').read_bytes())
        judge = (ROOT.parent / 'examples/expense-ui/judge.py').read_text(encoding='utf-8')
        self.assertEqual(set(scripts(case, judge=judge)), {'setup.py', 'evaluator.py'})
        self.assertEqual(choose({'apps': case['apps']})['apps'][0]['observe'], [])
        key = 'upstream/vlc'
        with self.assertRaisesRegex(ValueError, 'Only one'):
            choose({'apps': case['apps'] + [key], 'observe': {**case['observe'], key: ['ui:visible']}})
        for key, field in [('upstream/vlc', 'files/private.json'), ('appsim/amazon', 'ui:visible')]:
            with self.assertRaisesRegex(ValueError, 'Unsupported observation'):
                choose({'apps': [key], 'observe': {key: [field]}})

    def test_private_and_foreign_nodes_omitted(self):
        sample = (b'<hierarchy><node package="org.test" text="a" password="false">'
                  b'<node package="org.test" password="true" text="secret"/>'
                  b'<node package="android" password="false" text="system"/>'
                  b'<node package="org.test" password="false" text="b"/>'
                  b'</node></hierarchy>UI hierchary dumped to: /dev/tty')
        nodes = visible_nodes(sample, 'org.test')
        self.assertEqual([(n['text'], n['parent']) for n in nodes], [('a', None), ('b', 0)])
        for raw in [sample[:10], b'<!DOCTYPE node>' + sample, sample.replace(b'org.test', b'other')]:
            with self.assertRaises(ValueError):
                visible_nodes(raw, 'org.test')
        device = Mock()
        device.shell.side_effect = ['mCurrentFocus=Window{a u0 org.test/Home}', 'mCurrentFocus=Window{b u0 other/}']
        device.adb.return_value = sample
        with self.assertRaisesRegex(ValueError, 'foreground'):
            read_visible(device, {'package': 'org.test'})

    def test_judge_rejects_unrelated_screens_and_malformed_evidence(self):
        path = ROOT.parent / 'examples/expense-ui/judge.py'
        judge = runpy.run_path(str(path))['judge']

        def snapshot(*items):
            return {'upstream/pro-expense': {'ui:visible': [
                {'id': 'com.arduia.expense:id/' + k, 'text': text, 'parent': parent}
                for k, text, parent in items]}}

        initial = snapshot(('tv_welcome', '', None), ('tv_language_name', '', None))
        result = snapshot(('ml_home', '', None), ('tv_recent_lists', 'Recent', 0),
                          ('tv_title', 'Expenses in this Week', 0), ('cd_expense', '', 0),
                          ('tv_name', 'Lunch', 3), ('tv_amount', '12', 3), ('tv_currency_symbol', 'EUR', 3),
                          ('tv_outcome_value', '12', 0), ('tv_outcome_symbol', 'EUR', 0),
                          ('tv_income_value', '0', 0), ('tv_income_symobol', 'EUR', 0))
        self.assertTrue(all(judge(initial, result, None, None, None).values()))
        with self.assertRaises(ValueError):
            judge(result, result, None, None, None)
        nodes = result['upstream/pro-expense']['ui:visible']
        nodes[4]['parent'] = 0
        self.assertFalse(judge(initial, result, None, None, None)['recent_lunch'])
        nodes[4]['parent'] = 4
        with self.assertRaises(ValueError):
            judge(initial, result, None, None, None)
