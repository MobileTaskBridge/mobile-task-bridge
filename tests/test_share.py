"""Share source inputs from an exact event without executing anything from the task."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import community, extensions, history, local_web, share
from mtb.__main__ import main
from mtb.catalog import records

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
APP = 'maigym/sonora_music'
RULE = 'def judge(before, after, answer, bridge, cache):\n    raise AssertionError("secret judge")\n'


class TestShare(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.store = self.root / 'history'
        self.live = self.root / 'extensions'
        for ctx in (mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(self.store)),
                    mock.patch.object(extensions, 'REGISTRY', self.live)):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.judge = self.root / 'judge.py'
        self.judge.write_text(RULE, encoding='utf-8')
        self.out = self.root / 'export'
        self.draft = self.root / 'share'
        self.parser = argparse.ArgumentParser()
        share.configure(self.parser)

    def cli(self, *args):
        out, err = StringIO(), StringIO()
        with mock.patch.object(sys, 'argv', ['mtb', *map(str, args)]), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main(), 0, err.getvalue() or out.getvalue())
        return json.loads(out.getvalue())

    def export(self, *flags, app=APP):
        result = self.cli('export', '--app', app, '--task', 'secret request', '--out', self.out,
                          '--judge', self.judge, *flags)
        ref = result['attempt']
        event = len(history.list_tasks()[0]['attempts'][-1]['events'])
        return share.preview(ref, event)

    def stage(self, row, *flags, out=None, slug='shared'):
        args = ['draft', row['attempt'], '--event', row['event'], '--revision', row['revision'],
                '--out', out or self.draft, '--id', slug, *flags]
        return share.execute(self.parser.parse_args(list(map(str, args))))

    def check_reviewed(self):
        for manifest in self.draft.glob('*/*/1/manifest.json'):
            record = json.loads(manifest.read_bytes())
            record.update(author='Test author', license='MIT', title=['Delivery', '收件'],
                          summary=['Synthetic test fixture', '合成测试样例'],
                          validation=['Offline export only', '仅离线导出'])
            manifest.write_text(json.dumps(record), encoding='utf-8')
        for readme in self.draft.glob('tasks/*/1/README.md'):
            readme.write_text('Offline test fixture. Run positive and negative checks before use.')
        community.check(self.draft)

    def test_only_archived_inputs_and_no_private_preview(self):
        row = self.export()
        ref, index = row['attempt'], row['event']
        self.assertRegex(row['revision'], '^[a-f0-9]{64}$')
        self.assertEqual(row['apps'], [APP])
        self.assertEqual(row['levels'], ['L0'])
        self.assertEqual(row['components'], [])
        self.assertNotIn('secret request', json.dumps(row))
        self.assertNotIn('secret judge', json.dumps(row))
        self.assertNotIn('secret patch', json.dumps(row))
        self.assertNotIn(str(self.root), json.dumps(row))
        self.assertNotEqual(row['warnings'], share.preview(ref, index, 'zh')['warnings'])
        args = self.parser.parse_args(['inspect', ref, '--event', str(index)])
        self.assertEqual(share.execute(args), row)
        before = history.list_tasks()
        self.judge.write_text('new content')
        shutil.rmtree(self.out)
        files = self.stage(row)['files']
        self.assertEqual({Path(name).name for name in files},
                         {'manifest.json', 'README.md', 'selection.json', 'judge.py'})
        staged = self.draft / 'tasks/shared/1'
        self.assertEqual((staged / 'judge.py').read_text(), RULE)
        self.assertEqual(json.loads((staged / 'selection.json').read_bytes())['task'], 'secret request')
        manifest = json.loads((staged / 'manifest.json').read_bytes())
        self.assertEqual((manifest['author'], manifest['license'], manifest['components']), ('', '', []))
        self.assertEqual(history.list_tasks(), before)

    def test_draft_or_invalid_event_and_legacy_records_refused(self):
        ref = history.start('test')['attempt']
        args = ('export', '--app', APP, '--task', 'test', '--attempt', ref, '--out', self.out)
        self.cli(*args)
        for value in (None, -1, 0, 1, True, '2', 2, 2.0, 3):
            with self.assertRaises(ValueError):
                share.preview(ref, value)
        shutil.rmtree(self.out)
        self.cli(*args, '--judge', self.judge)
        share.preview(ref, 3)
        shutil.rmtree(self.out)
        self.cli(*args, '--judge', self.judge)
        with self.assertRaises(ValueError):
            share.preview(ref, 4)  # Rebuilds belong to the original export.
        for invalid in (None, '../bad', ref.split('-')[0]):
            with self.assertRaises(ValueError):
                share.preview(invalid, 3)
        path = history._file(ref.split('-')[0])
        data = json.loads(path.read_bytes())
        del data['attempts'][0]['events'][2]['artifact']
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            share.preview(ref, 3)

    def test_checked_again_at_write_and_no_overwrite(self):
        row = self.export()
        with self.assertRaises(ValueError):
            self.stage(dict(row, revision='f' * 64))
        with self.assertRaises(ValueError):
            self.stage(row, slug='../outside')
        with self.assertRaises(ValueError):
            self.stage(row, '--only', 'not-listed')
        with self.assertRaises(ValueError):
            self.stage(row, out=self.out)
        with self.assertRaises(ValueError):
            self.stage(row, out=self.store / 'new')
        link = self.root / 'redirect'
        try:
            link.symlink_to(self.out, target_is_directory=True)
        except (OSError, NotImplementedError):
            pass  # Some platforms require separate privileges to create links.
        else:
            with self.assertRaises(ValueError):
                self.stage(row, out=link / 'new')
        self.assertFalse((self.out / 'new').exists())
        path, = (self.store / 'artifacts').rglob('judge.py')
        path.write_text('tampered')
        with self.assertRaises(ValueError) as error:
            self.stage(row)
        self.assertNotIn(str(path), str(error.exception))
        path.unlink()
        with self.assertRaises(ValueError):
            self.stage(row)
        self.assertFalse(self.draft.exists())

    def test_patch_dependency_closure_omits_unrelated_components(self):
        demo = EXAMPLES / 'initial-state'
        for name, level, requires in [('parent', 'L2', []), ('child', 'L3', ['parent'])]:
            folder = self.live / APP / name
            folder.mkdir(parents=True)
            meta = dict(level=level, base=records()[APP]['fingerprint'], summary='secret patch',
                        capabilities=[name], requires=requires)
            (folder / 'manifest.json').write_text(json.dumps(meta))
            edits = [dict(path='index.html', before=name, after='update')]
            (folder / 'changes.json').write_text(json.dumps(edits))
            (folder / 'private').write_text('private')
        ids = json.loads((demo / 'selection.json').read_bytes())['apps']
        flags = [arg for key in ids for arg in ('--app', key)]
        row = self.export(*flags, '--initializer', demo / 'initializer.py', '--extension', APP + '/child',
                          '--allow', 'L1', '--allow', 'L2', '--allow', 'L3')
        shutil.rmtree(self.live)
        self.assertNotIn('secret request', json.dumps(row))
        self.assertNotIn('secret judge', json.dumps(row))
        self.assertNotIn('secret patch', json.dumps(row))
        self.assertEqual(row['levels'], ['L1', 'L2', 'L3'])
        parent, child, seed = row['components']
        self.assertEqual(child['dependencies'], [parent['id']])
        self.assertEqual(set(seed['apps']), set(ids))
        self.stage(row, '--only', child['id'], '--only', child['id'])
        self.assertEqual([p.name for p in self.draft.iterdir()], ['patches'])
        self.assertEqual(len(list(self.draft.rglob('changes.json'))), 2)
        self.assertFalse(list(self.draft.rglob('private')))
        full = self.root / 'full'
        self.stage(row, out=full)
        manifest = json.loads((full / 'tasks/shared/1/manifest.json').read_bytes())
        self.assertEqual(manifest['components'], [part['id'] + '@1' for part in (parent, child, seed)])
        patch = full / 'patches' / child['id'] / '1/manifest.json'
        self.assertEqual(json.loads(patch.read_bytes())['dependencies'], [parent['id'] + '@1'])
        init, = full.rglob('initializer.py')
        self.assertEqual(init.read_bytes(), (demo / 'initializer.py').read_bytes())

    def test_local_web_uses_explicit_files_only(self):
        app = 'local/parcel-desk'
        target = self.live / app
        shutil.copytree(EXAMPLES / 'local-web/parcel-desk', target)
        (target / 'site/private.html').write_text('not registered')
        ref = history.start('secret request', allow=['L4'])['attempt']
        history.propose(ref, [dict(app=app, level='L4', reuse=True, size='small', design='Parcel app',
                                   problem='test', scope='existing site', impact='test')])
        row = self.export('--local-app', app, '--attempt', ref, app=app)
        shutil.rmtree(target)
        part, = row['components']
        self.assertEqual(part['level'], 'L4')
        self.stage(row, '--only', part['id'])
        folder = self.draft / 'apps' / part['id'] / '1'
        self.assertTrue((folder / 'registry' / app / 'site/index.html').is_file())
        self.assertFalse(list(self.draft.rglob('private.html')))
        self.assertFalse((self.draft / 'tasks').exists())
        self.check_reviewed()
        self.draft = self.root / 'share-all'
        self.stage(row)
        self.check_reviewed()

    def test_bundled_app_reuses_public_component(self):
        row = self.export('--allow', 'L4', app=local_web.SMS_TABLES)
        self.assertEqual(row['levels'], ['L4'])
        self.assertEqual(row['components'], [])
        self.stage(row)
        manifest = json.loads((self.draft / 'tasks/shared/1/manifest.json').read_bytes())
        self.assertEqual(manifest['components'], ['sms-tables@1'])
        self.assertFalse((self.draft / 'apps').exists())

    def test_bundled_initializer_references_external_dependency(self):
        key = local_web.SMS_TABLES
        init = self.root / 'initializer.py'
        init.write_text(f"TARGETS = {{'{key}': '{records()[key]['fingerprint']}'}}\n"
                        "def initialize(app_id, before, ctx):\n"
                        "    return {'app': before['app']}\n")
        row = self.export('--allow', 'L4', '--allow', 'L1', '--initializer', init, app=key)
        seed, = row['components']
        self.assertEqual(seed['dependencies'], ['sms-tables'])
        self.stage(row, '--only', seed['id'])
        manifest, = self.draft.rglob('manifest.json')
        self.assertEqual(json.loads(manifest.read_bytes())['dependencies'], ['sms-tables@1'])
        self.check_reviewed()

    def test_prices_export_to_community_check(self):
        demo = EXAMPLES / 'cases/prices'
        shutil.copytree(demo / 'registry', self.live)
        result = self.cli('export', '--selection', demo / 'selection.json', '--judge', demo / 'judge.py',
                          '--initializer', demo / 'initializer.py', '--allow', 'L1', '--allow', 'L2', '--allow', 'L3',
                          '--extension', 'mobilegym-plusplus/jingdong/checkout-preview',
                          '--extension', 'mobilegym-plusplus/taobao/button-contrast', '--out', self.out)
        ref = result['attempt']
        shutil.rmtree(self.live)
        event = len(history.read(ref.split('-')[0])['attempts'][0]['events'])
        row = self.cli('share', 'inspect', ref, '--event', event)
        self.cli('share', 'draft', ref, '--event', event, '--revision', row['revision'],
                 '--id', 'shared-prices', '--out', self.draft)
        manifest = json.loads((self.draft / 'tasks/shared-prices/1/manifest.json').read_bytes())
        self.assertEqual(manifest['components'], [p['id'] + '@1' for p in row['components']])
        self.assertIn('prices@1', row['matching_tasks'])
        self.assertTrue(all(part['matching_sources'] for part in row['components']))
        self.assertEqual(row['levels'], ['L1', 'L2', 'L3'])
        self.check_reviewed()
        catalog = community.Collection(self.draft)
        pair = catalog.build(catalog.get('shared-prices@1', task=True))
        self.assertEqual(pair, {name: (self.out / name).read_text(encoding='utf-8')
                                for name in ('setup.py', 'evaluator.py')})

    def test_batch_inputs_and_fixed_example(self):
        batch = self.root / 'batch.json'
        batch.write_text(json.dumps(dict(tasks=[dict(id='sample', task='test', selection=dict(apps=[APP]),
                                                     judge='judge.py')])))
        result = self.cli('batch', batch, '--out', self.out)
        ref = result['tasks'][0]['attempt']
        data = history.read(ref.split('-')[0])['attempts'][0]
        batch_row = share.preview(ref, len(data['events']))
        self.assertIn('judge.py', batch_row['task_files'])
        result = self.cli('export', '--example', 'add-ball', '--review', 'standard', '--out', self.root / 'example')
        ref = result['attempt']
        data = history.read(ref.split('-')[0])['attempts'][0]
        example = share.preview(ref, len(data['events']))
        self.assertNotIn('judge.py', example['task_files'])
        self.assertIn('appsim/amazon', example['apps'])
