"""Offline contract checks for explicit local WebView exports."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mtb import batch, extensions, history, local_web
from mtb.catalog import DRIVERS, prompt_document, records, search
from mtb.export import choose, scripts
from mtb.runtime.local_web import check_local_names

DEMO = Path(__file__).resolve().parents[1] / 'examples/local-web'
ID = 'local/parcel-desk'


class LocalWebTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        registry = self.root / 'extensions'
        self.project = registry / ID
        shutil.copytree(DEMO / 'parcel-desk', self.project)
        self.index = self.project / 'site/index.html'
        self.manifest = self.project / 'manifest.json'
        self.raw = json.loads((DEMO / 'selection.json').read_text(encoding='utf-8'))
        change = patch.object(extensions, 'REGISTRY', registry)
        change.start()
        self.addCleanup(change.stop)

    def test_project_app_is_pinned_and_ignores_user_registry(self):
        key = local_web.SMS_TABLES
        for name in ('行信', 'Xingxin', 'SMS Tables', '项目自建应用', key):
            self.assertEqual(search(name, verified=True, public_only=True)[0]['ids'], [key])
        raw = {'apps': [key, 'mobilegym-plusplus/notes'], 'focus': key}
        plan = choose(raw)
        app = plan['apps'][0]
        with self.assertRaisesRegex(ValueError, 'custom task'):
            choose({'example': 'add-ball', 'apps': ['appsim/amazon', key]})
        self.assertEqual(history.requirements(plan), [('L4', key, DRIVERS[key]['bundled_pin'])])
        self.assertEqual(app['package'], 'org.mtb.local.p' + app['local_digest'][:24])
        self.assertNotIn('local_pin', app)
        # A similarly named private registration cannot replace the reviewed site.
        other = self.project.parent / 'sms-tables'
        other.mkdir()
        (other / 'manifest.json').write_text('private content', encoding='utf-8')
        pair = scripts(raw)
        self.assertNotIn('private content', pair['setup.py'])
        self.assertIn('local_sites', pair['setup.py'])
        self.assertIn('check_local_snapshot', pair['evaluator.py'])
        self.assertIn('L4 复用授权', prompt_document('记录交易', [key], True)['prompt'])
        with patch.dict(DRIVERS[key], {'local_digest': 'changed'}):
            with self.assertRaisesRegex(ValueError, 'changed since review'):
                scripts(raw)

    def test_project_app_accepts_the_catalog_initializer_fingerprint(self):
        key = local_web.SMS_TABLES
        pin = records()[key]['fingerprint']
        source = (f"TARGETS = {{'{key}': '{pin}'}}\n"
                  "def initialize(app_id, before, ctx):\n"
                  "    return {'app': before['app']}\n")
        raw = {'apps': [key], 'fingerprints': {key: pin}}
        levels = history.details(choose(raw, initializer=source))['proposed']
        self.assertEqual(levels, ['L1', 'L4'])
        self.assertIn('.customseed', scripts(raw, initializer=source)['setup.py'])
        with self.assertRaisesRegex(ValueError, 'Stale'):
            choose(raw, initializer=source.replace(pin, 'old'))

    def test_project_app_cli_consent_and_rebuild(self):
        key = local_web.SMS_TABLES
        judge = self.root / 'judge.py'
        source = DEMO.parent / 'cases/sms/judge.py'
        judge.write_text(source.read_text(encoding='utf-8').replace('local/sms-tables', key), encoding='utf-8')
        for name, flags in [('pending', []), ('blocked', ['--forbid', 'L4']), ('allowed', ['--allow', 'L4'])]:
            root = self.root / name
            out = root / 'out'
            env = dict(os.environ, MTB_HISTORY_DIR=str(root / 'history'))
            cmd = [sys.executable, '-B', '-m', 'mtb']
            result = subprocess.run([*cmd, 'export', '--app', key, '--task', 'Log debits',
                                     '--judge', judge, '--out', out, *flags],
                                    env=env, cwd=DEMO.parents[1], capture_output=True)
            self.assertEqual(result.returncode, 0 if name == 'allowed' else 3, result.stderr)
            event = json.loads(result.stdout)
            if name != 'allowed':
                self.assertEqual(event['status'], name)
                self.assertFalse(out.exists())
                continue
            restored = root / 'restored'
            subprocess.run([*cmd, 'history', 'restore', event['attempt'], '--rebuild', '--with-inputs',
                            '--out', restored], cwd=DEMO.parents[1], env=env, capture_output=True, check=True)
            for filename in ('setup.py', 'evaluator.py'):
                self.assertEqual((out / filename).read_bytes(), (restored / filename).read_bytes())

    def test_project_app_batch_needs_reuse_consent_even_on_switch(self):
        key = local_web.SMS_TABLES
        path = self.root / 'batch.json'
        job = dict(id='demo', task='Record a transaction', selection={'apps': [key]}, judge='judge.py')
        (self.root / 'judge.py').write_text(
            "def judge(before, after, answer, bridge, cache):\n    return {}\n", encoding='utf-8')
        path.write_text(json.dumps({'tasks': [job], 'gaps': {}}), encoding='utf-8')
        pending = batch.review_batch(path)
        self.assertEqual(pending['gaps'][0]['status'], 'pending')
        self.assertEqual(pending['gaps'][0]['levels'], ['L4'])
        self.assertEqual(batch.review_batch(path, forbid=['L4'])['gaps'][0]['status'], 'forbidden')
        allowed = batch.review_batch(path, allow=['L4'], out=self.root / 'out')
        self.assertEqual(allowed['counts'], {'exported': 1})
        self.assertIn(DRIVERS[key]['bundled_pin'], allowed['tasks'][0]['resources'])
        old = 'mobilegym-plusplus/sms'
        job.update(selection={'apps': [old]}, needs=['swap'])
        gap = dict(app=old, switch_to={'app': key}, reason='Different UI', recommendation='Use SMS Tables')
        path.write_text(json.dumps({'tasks': [job], 'gaps': {'swap': gap}}), encoding='utf-8')
        switched = batch.review_batch(path, forbid=['L4'])
        self.assertIn('forbidden', [g['status'] for g in switched['gaps']])
        self.assertEqual(switched['counts'], {'unresolved': 1})

    def test_discovery_requires_opt_in_and_preserves_selection(self):
        row, = extensions.listings('parcel pickup')
        self.assertEqual(row['status'], 'local-web')
        with self.assertRaises(ValueError):
            choose(self.raw)
        with self.assertRaises(ValueError):
            choose({'apps': ['mobilegym-plusplus/notes'], 'locked': True}, local_apps=[ID])
        with self.assertRaises(ValueError):
            choose({'example': 'music-handoff'}, local_apps=[ID])
        with self.assertRaises(ValueError):
            choose({'apps': []}, local_apps=[ID, ID])
        chosen = choose({'apps': ['mobilegym-plusplus/notes'], 'focus': ID}, local_apps=[row['pin']])
        self.assertEqual([p['id'] for p in chosen['apps']], ['mobilegym-plusplus/notes', ID])
        self.assertEqual(chosen['focus'], ID)
        self.assertEqual(chosen['apps'][1]['package'], row['package'])
        self.assertNotIn('local_sites', json.dumps(chosen))
        mixed = scripts({'apps': ['mobilegym-plusplus/notes']}, local_apps=[row['pin']])
        self.assertIn('local_sites', mixed['setup.py'])
        self.assertIn('check_local_snapshot', mixed['evaluator.py'])

    def test_custom_seed_uses_local_pin(self):
        plan = local_web.plans([ID])[ID]
        source = ("TARGETS = " + repr({ID: plan['local_digest']}) + "\n"
                  "def initialize(app_id, before, ctx):\n"
                  "    return {'app': before['app']}\n")
        exported = scripts(self.raw, local_apps=[ID], initializer=source)
        self.assertIn(plan['package'] + '.customseed', exported['setup.py'])
        self.assertIn('check_local_snapshot', exported['evaluator.py'])
        self.assertIn('verify_seed', exported['evaluator.py'])
        with self.assertRaisesRegex(ValueError, 'Stale'):
            choose(self.raw, local_apps=[ID], initializer=source.replace(plan['local_digest'], 'stale'))

    def test_revision_and_asset_pins_and_unlisted_files(self):
        plan = local_web.plans([ID])[ID]
        (self.project / 'site/unlisted.js').write_text('private', encoding='utf-8')
        self.assertNotIn('unlisted.js', local_web.assets([plan])[ID])
        with self.index.open('a', encoding='utf-8') as stream:
            stream.write('\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            local_web.assets([plan])
        updated = local_web.plans([ID])[ID]
        self.assertNotEqual(plan['package'], updated['package'])
        self.manifest.write_text(self.manifest.read_text(encoding='utf-8').replace('1.0', '1.1'), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'changed'):
            local_web.plans([updated['local_pin']])
        with self.assertRaisesRegex(ValueError, 'Stale'):
            choose(dict(self.raw, fingerprints={ID: plan['local_digest']}), local_apps=[ID])

    def test_invalid_registration_does_not_disable_discovery(self):
        for bad in ('../x', '..', '/etc', '.', 'file://'):
            with self.subTest(bad=bad):
                meta = json.loads(self.manifest.read_text(encoding='utf-8'))
                meta['project'] = bad
                self.manifest.write_text(json.dumps(meta), encoding='utf-8')
                self.assertEqual(extensions.listings()[0]['status'], 'invalid')
                with self.assertRaises(ValueError):
                    local_web.plans([ID])
        for name in ('../index.html', 'index.html', 'Index.html', 'C:/asset.js', '.tokens.json',
                     '//cdn/asset.js', 'foo/../app.js', 'src/.x/main.js', 'tools/build.gradle', 'run.py'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                check_local_names(['index.html', name])

    def test_linked_or_oversized_assets(self):
        with patch.object(local_web, 'MAX_BYTES', 64), self.assertRaises(ValueError):
            local_web.plans([ID])
        data = self.index.rename(self.root / 'other.html')
        try:
            self.index.symlink_to(data)
        except OSError:
            self.skipTest('Creating a symlink is not available on this account')
        with self.assertRaises(ValueError):
            local_web.plans([ID])

    def test_isolated_build_and_cache_recheck(self):
        pair = scripts(self.raw, local_apps=[ID])
        self.assertNotIn(str(self.root), pair['setup.py'])
        ns = {'__name__': 'offline_test'}
        exec(pair['setup.py'], ns)
        plan, = ns['SPEC']['apps']
        templates = ns['TEMPLATES']
        expected = self.index.read_bytes()
        shutil.move(str(self.project), str(self.root / 'detached'))

        def compile_apk(base, package, label, java, target):
            self.assertEqual((base / 'assets/site/index.html').read_bytes(), expected)
            self.assertIn('window.MTB.snapshot()', (base / 'assets/probe.txt').read_text())
            target.write_bytes(b'local test')

        ns['compile_apk'] = compile_apk
        apk = ns['build_web'](plan, {}, self.root, templates, True, None)
        self.assertEqual(apk.read_bytes(), b'local test')
        templates['local_sites'][ID]['index.html'] = 'AA=='
        with self.assertRaisesRegex(ValueError, 'assets changed'):
            ns['build_web'](plan, {}, self.root, templates, True, None)

    def test_example_batch_replay_and_reload(self):
        result = batch.review_batch(DEMO / 'batch.json', allow=('L4',), out=self.root / 'out')
        self.assertEqual(result['counts'], {'exported': 1}, result)
        folder = self.root / 'out/pickup'
        ns = {'__name__': 'offline_test'}
        exec((folder / 'setup.py').read_text(encoding='utf-8'), ns)
        app = {'parcels': [{'id': 'A72', 'location': 'South lobby', 'collected': False},
                           {'id': 'A27', 'location': 'North lobby', 'collected': False}]}
        before = dict(ref='parcel-desk', epoch='demo', pageStart=123, app=app)
        after = json.loads(json.dumps(before))
        proof = self.root / 'snapshot.json'

        def expect(status):
            proof.write_text(json.dumps(dict(id=ns['EXPORT_ID'], before={ID: before}, after={ID: after})))
            run = subprocess.run([sys.executable, '-I', '-B', 'evaluator.py', '--replay', str(proof)],
                                 cwd=folder, capture_output=True)
            self.assertEqual(json.loads(run.stdout)['status'], status, run)

        expect('fail')
        after['app']['parcels'][1]['collected'] = True
        expect('pass')
        after['app']['parcels'][0]['collected'] = True
        expect('fail')
        for key, value in [('pageStart', 456), ('epoch', 'new'), ('ref', 'other'), ('app', [])]:
            with self.subTest(key=key):
                after = dict(before, **{key: value})
                expect('invalid')

    def test_switch_one_catalog_version_in_mixed_task(self):
        from mtb.catalog import records
        source, target = 'mobilegym-plusplus/notes', 'foldmobilegym/notes'
        pin = local_web.plans([ID])[ID]['local_digest']
        selection = dict(apps=[ID, source], focus=source, locked=True,
                         fingerprints={ID: pin, source: records()[source]['fingerprint']})
        row = dict(id='mixed', task='Keep parcel desk and take notes', needs=['version'],
                   selection=selection, local_apps=[ID], judge='judge.py')
        change = dict(app=source, switch_to={'app': target}, reason='missing feature',
                      recommendation='Try another Notes')
        path = self.root / 'jobs.json'
        path.write_text(json.dumps(dict(tasks=[row], gaps={'version': change})), encoding='utf-8')
        shutil.copy(DEMO / 'judge.py', self.root / 'judge.py')
        token = next(g['token'] for g in batch.review_batch(path)['gaps'] if g['id'] == 'version')
        result = batch.review_batch(path, approve=[token], allow=('L4',), out=self.root / 'out')
        self.assertEqual(result['counts'], {'exported': 1})
        self.assertEqual(result['tasks'][0]['apps'], [ID, target])
        self.index.write_text('updated', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'stale approval'):
            batch.review_batch(path, approve=[token])
