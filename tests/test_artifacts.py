"""Exercise the public recovery commands without an emulator or shared history."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import artifacts, extensions, history
from mtb.__main__ import main
from mtb.catalog import records

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
APP = 'maigym/sonora_music'
RULE = 'def judge(before, after, answer, bridge, cache):\n    return {}\n'


class TestArtifacts(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.store = self.root / 'history'
        self.live = self.root / 'extensions'
        self.judge = self.root / 'judge.py'
        self.judge.write_text(RULE.format('True'), encoding='utf-8')
        self.out = self.root / 'final'
        for ctx in (mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(self.store)),
                    mock.patch.object(extensions, 'REGISTRY', self.live)):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.goal = ('--app', APP, '--task', 'Music')
        self.export = ('export', *self.goal, '--judge', self.judge, '--out', self.out)

    def cli(self, *args, code=0):
        stdout, stderr = StringIO(), StringIO()
        with mock.patch.object(sys, 'argv', ['mtb', *map(str, args)]), redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(main(), code, stderr.getvalue() or stdout.getvalue())
        return json.loads(stdout.getvalue()) if not code else stderr.getvalue()

    def pair(self, folder):
        return {n: (folder / n).read_bytes() for n in artifacts.PAIR}

    def test_overlapping_paths_preserve_drafts_retries_and_exact_rebuilds(self):
        ref = history.start('Music')['attempt']
        self.cli('export', *self.goal, '--attempt', ref, '--out', self.out)
        draft = self.pair(self.out)
        self.cli('history', 'restore', ref, '--out', self.root / 'should-not-guess', code=2)
        shutil.rmtree(self.out)
        self.cli(*self.export, '--attempt', ref)
        original = self.pair(self.out)
        history.update(ref, 'completed', 'mock evidence', evidence=['only-a-reference'])
        shutil.rmtree(self.out)
        self.cli(*self.export, '--attempt', ref)
        attempt = self.cli('history', 'retry', ref)['attempt']
        shutil.rmtree(self.out)
        self.judge.write_text(RULE.format('False'), encoding='utf-8')
        self.cli(*self.export, '--attempt', attempt)
        new = self.pair(self.out)
        self.assertNotEqual(original, new)
        self.judge.unlink()
        before = history.list_tasks()
        rows = self.cli('history', 'artifacts', ref)
        self.assertEqual([r['event'] for r in rows], [2, 3, 5])
        self.assertEqual([r['action'] for r in rows], ['draft', 'export', 'rebuild'])
        self.assertTrue(all(r['archive'] == 'verified' and r['output'] == 'changed' for r in rows))
        self.assertEqual(rows[1]['artifact'], rows[2]['artifact'])
        self.assertEqual(len(list((self.store / 'artifacts' / ref).iterdir())), 2)
        self.assertEqual(self.cli('history', 'artifacts', attempt)[0]['output'], 'match')
        versions = self.cli('history', 'artifacts', ref.split('-')[0])
        self.assertEqual([v['attempt'] for v in versions], [ref, ref, ref, attempt])
        self.assertEqual(versions[0]['attempt_status'], 'completed')
        for i, event, expected in [(ref, 2, draft), (ref, 3, original), (ref, 5, original), (attempt, 2, new)]:
            folder = self.root / f'{i}-{event}'
            result = self.cli('history', 'restore', i, '--event', event, '--out', folder, '--rebuild', '--with-inputs')
            self.assertTrue(result['rebuilt'])
            self.assertEqual(self.pair(folder), expected)
        default = self.root / 'old'
        self.cli('history', 'restore', ref, '--out', default)
        self.assertEqual(self.pair(default), original)
        self.assertEqual({p.name for p in default.iterdir()}, set(artifacts.PAIR))
        self.cli('history', 'restore', ref, '--out', self.out, code=2)
        self.assertEqual(self.pair(self.out), new)
        self.assertEqual(history.list_tasks(), before)

    def test_restore_after_l1_l2_l3_sources_disappear(self):
        demo = EXAMPLES / 'initial-state'
        for name, level, deps in [('parent', 'L2', []), ('child', 'L3', ['parent'])]:
            folder = self.live / APP / name
            folder.mkdir(parents=True)
            manifest = dict(summary=name, capabilities=[name], base=records()[APP]['fingerprint'], level=level, requires=deps)
            (folder / 'manifest.json').write_text(json.dumps(manifest))
            (folder / 'changes.json').write_text(json.dumps([dict(path='index.html', before=name, after='edit')]))
            (folder / 'secret').write_text('not part of the extension')
        row = json.loads((demo / 'selection.json').read_bytes())
        source = self.root / 'seed.py'
        shutil.copyfile(demo / 'initializer.py', source)
        apps = [arg for key in row['apps'] + [APP] for arg in ('--app', key)]
        args = ('export', *apps, '--task', 'Music', '--initializer', source, '--extension', APP + '/child',
                '--judge', self.judge, '--out', self.out)
        ref = self.cli(*args, '--allow', 'L1', '--allow', 'L2', '--allow', 'L3')['attempt']
        original = self.pair(self.out)
        source.unlink()
        shutil.rmtree(self.out)
        shutil.rmtree(self.live)
        self.assertEqual(self.cli('history', 'artifacts', ref)[0]['output'], 'missing')
        self.cli('history', 'restore', ref, '--out', self.out, '--rebuild', '--with-inputs')
        self.assertEqual(self.pair(self.out), original)
        inputs = self.out / 'inputs'
        self.assertEqual((inputs / 'initializer.py').read_bytes(), (demo / 'initializer.py').read_bytes())
        self.assertEqual(len(list(inputs.rglob('changes.json'))), 2)
        self.assertFalse(list(inputs.rglob('secret')))
        self.assertEqual(extensions.registry(), self.live)

    def test_local_project_only_registered_files(self):
        demo = EXAMPLES / 'local-web'
        target = self.live / 'local/parcel-desk'
        shutil.copytree(demo / 'parcel-desk', target)
        (target / 'site/private.html').write_text('not registered')
        args = ('export', '--selection', demo / 'selection.json', '--local-app', 'local/parcel-desk',
                '--judge', demo / 'judge.py', '--out', self.out)
        self.cli(*args, '--forbid', 'L4', code=3)
        self.assertFalse((self.store / 'artifacts').exists())
        self.assertFalse(self.out.exists())
        ref = history.list_tasks()[0]['attempts'][0]['id']
        retry = self.cli('history', 'retry', ref, '--allow', 'L4')['attempt']
        history.propose(retry, [dict(app='local/parcel-desk', level='L4', reuse=True, size='small',
                                     design='Register, search and collect deliveries',
                                     problem='test', scope='existing site', impact='test')])
        self.cli(*args, '--attempt', retry)
        shutil.rmtree(target)
        local = self.root / 'local'
        self.cli('history', 'restore', retry, '--rebuild', '--with-inputs', '--out', local)
        self.assertEqual(self.pair(self.out), self.pair(local))
        self.assertFalse(list(local.rglob('private.html')))
        self.assertTrue((local / 'inputs/extensions/local/parcel-desk/site/app.js').is_file())

    def test_damaged_or_missing_archive_never_falls_back_to_live_output(self):
        row = self.cli(*self.export)
        ref = row['attempt']
        version = self.store / 'artifacts' / ref / row['artifact']
        path = version / 'inputs/judge.py'
        path.write_text('damaged')
        self.assertEqual(self.cli('history', 'artifacts', ref)[0]['archive'], 'damaged')
        self.cli('history', 'restore', ref, '--out', self.root / 'damaged', code=2)
        self.assertFalse((self.root / 'damaged').exists())
        path.unlink()
        path.symlink_to(self.judge)
        self.assertEqual(self.cli('history', 'artifacts', ref)[0]['archive'], 'damaged')
        self.cli('history', 'restore', ref, '--out', self.root / 'linked', code=2)
        shutil.rmtree(version)
        self.assertEqual(self.cli('history', 'artifacts', ref)[0]['archive'], 'missing')
        self.cli('history', 'restore', ref, '--out', self.root / 'missing', code=2)
        self.cli('history', 'archive', ref, '--from', self.out, code=2)

    def test_legacy_import_requires_both_digests_and_preserves_history(self):
        ref = self.cli(*self.export)['attempt']
        path = history._file(ref.split('-')[0])
        record = json.loads(path.read_bytes())
        event = record['attempts'][0]['events'][-1]
        event.pop('artifact')
        event.pop('output_dir')
        event['files'] = ['final/setup.py', 'final/evaluator.py']
        path.write_text(json.dumps(record))
        shutil.rmtree(self.store / 'artifacts')
        old = path.read_bytes()
        row, = self.cli('history', 'artifacts', ref)
        self.assertEqual((row['output'], row['archive']), ('unknown', 'legacy'))
        dest = self.root / 'restored'
        command = ('history', 'archive', ref, '--from', self.out)
        script = self.out / 'evaluator.py'
        correct = script.read_bytes()
        script.write_text('not the original')
        self.cli(*command, code=2)
        script.write_bytes(correct)
        (self.root / 'selection.json').write_text(json.dumps(dict(apps=[APP], task='Changed')))
        self.cli(*command, '--inputs', self.root, code=2)
        self.assertFalse(self.cli(*command)['inputs'])
        row, = self.cli('history', 'artifacts', ref, '--base', self.root)
        self.assertEqual((row['output'], row['archive']), ('match', 'verified'))
        self.cli('history', 'restore', ref, '--rebuild', '--out', dest, code=2)
        self.cli('history', 'restore', ref, '--out', dest)
        self.assertEqual(self.pair(dest), self.pair(self.out))
        self.assertEqual(path.read_bytes(), old)
        event.pop('digests')
        path.write_text(json.dumps(record))
        self.cli(*command, code=2)
        self.cli('history', 'restore', ref, '--out', self.root / 'nohash', code=2)

    def test_failed_writes_leave_no_referenced_version_and_rebuild_drift_is_rejected(self):
        ref = history.start('Music')['attempt']
        args = (*self.export, '--attempt', ref)
        root = self.store / 'artifacts' / ref
        self.out.mkdir()
        blocker = self.out / 'setup.py'
        blocker.write_text('existing')
        self.cli(*args, code=2)
        self.assertEqual(blocker.read_text(), 'existing')
        self.assertFalse(list(root.glob('*')))
        blocker.unlink()
        with mock.patch.object(history.os, 'replace', side_effect=OSError('full')):
            self.cli(*args, code=2)
        self.assertFalse(list(root.glob('*')))
        self.assertFalse(list(self.out.iterdir()))
        self.assertEqual(self.cli('history', 'artifacts', ref), [])
        self.cli(*args)
        out = self.root / 'copy'
        with mock.patch.object(artifacts, 'scripts', return_value={n: 'changed' for n in artifacts.PAIR}):
            self.cli('history', 'restore', ref, '--rebuild', '--out', out, code=2)
            self.assertFalse(out.exists())
            self.cli('history', 'restore', ref, '--out', out)
        self.assertEqual(self.pair(out), self.pair(self.out))
