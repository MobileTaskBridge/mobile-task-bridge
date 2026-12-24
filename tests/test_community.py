"""Offline round trips with the distribution's immutable cases and private draft trees."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile

from mtb import community, extensions, share
from mtb.__main__ import parser
from mtb.catalog import read, records, sha


class CommunityTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.collection = community.Collection()

    def cli(self, *args):
        return community.execute(parser().parse_args(['community', *map(str, args)]))

    def submission(self):
        source = self.root / 'draft'
        self.cli('get', 'diary@1', '--task', '--out', source)
        original = source / 'tasks/diary'
        original.rename(source / 'tasks/submission')
        folder = source / 'tasks/submission/1'
        manifest = folder / 'manifest.json'
        meta = json.loads(manifest.read_bytes())
        meta.update(id='submission', author='Test')
        manifest.write_text(json.dumps(meta), encoding='utf-8')
        return source, folder

    def test_shared_commands_check_revision_before_writing(self):
        for op, key, task in [('export', 'prices@1', True), ('get', 'sms-tables@1', False)]:
            digest = self.collection.version_digest(self.collection.get(key, task))
            out = self.root / op
            for stale in ('', 'x', '0' * 64, digest[:12]):
                with self.assertRaisesRegex(ValueError, 'Revision mismatch'):
                    self.cli(op, key, '--out', out, '--revision', stale)
                self.assertFalse(out.exists())
            actual = self.cli(op, key, '--out', out, '--revision', digest)
            self.assertEqual(actual['revision'], digest)
            self.assertTrue(out.is_dir())

    def test_verified_starters_download_without_live_extensions(self):
        with mock.patch.object(extensions, 'REGISTRY', self.root / 'empty'):
            report = community.check()
            for path in community.STARTERS:
                self.assertIn(path, report)
                if path.startswith('tasks/'):
                    key = path.split('/')[1]
                    self.assertEqual(report[path]['scripts'], read('case-lock.json')[key])
                    pin = dict(id=key, version='1', revision=report[path]['revision'])
                    _, data = community.download(dict(pin, kind='task'))
                    with ZipFile(BytesIO(data)) as archive:
                        self.assertEqual(sorted(archive.namelist()), ['evaluator.py', 'setup.py'])
                        self.assertEqual(sha({n: archive.read(n).decode() for n in archive.namelist()}),
                                         report[path]['scripts'])
            self.assertFalse((self.root / 'empty').exists())

    def test_source_downloads_match_get_and_round_trip_with_notices(self):
        notices = {name: (community.ROOT.parent / name).read_bytes() for name in ('LICENSE', 'NOTICE.md')}
        for item in self.collection.items.values():
            with self.subTest(path=item.path):
                kind = 'source' if item.task else 'component'
                revision = self.collection.pins[item.path]['revision']
                _, data = community.download(dict(kind=kind, id=item.meta['id'], version=item.meta['version'],
                                                  revision=revision))
                folder = self.root / kind / item.key
                downloaded, unpacked = folder / 'get', folder / 'zip'
                flags = ['--task'] if item.task else []
                result = self.cli('get', item.key, *flags, '--out', downloaded)
                parts = self.collection.closure(item)
                expected = {c.path + '/' + n: b for c in parts for n, b in c.files.items()}
                expected.update(notices)
                self.assertEqual(result['files'], sorted(expected))
                self.assertEqual(result['revision'], revision)
                with ZipFile(BytesIO(data)) as archive:
                    self.assertEqual(sorted(archive.namelist()), sorted(expected))
                    for name, contents in expected.items():
                        self.assertEqual(archive.read(name), contents)
                        self.assertEqual((downloaded / name).read_bytes(), contents)
                    archive.extractall(unpacked)
                report = self.cli('check', '--root', unpacked)
                self.assertEqual({k: v['revision'] for k, v in report.items()},
                                 {c.path: self.collection.pins[c.path]['revision'] for c in parts})
                if item.task:
                    out = folder / 'scripts'
                    self.cli('export', item.key, '--root', unpacked, '--out', out)
                    self.assertEqual(sha({p.name: p.read_bytes().decode() for p in out.iterdir()}),
                                     self.collection.pins[item.path]['scripts'])

    def test_only_the_original_notice_pair_is_allowed_at_the_root(self):
        source = self.root / 'source'
        self.cli('get', 'class-schedule@1', '--out', source)
        for name in ('LICENSE', 'NOTICE.md'):
            with self.subTest(name=name):
                path = source / name
                content = path.read_bytes()
                path.write_bytes(content + b'changed')
                with self.assertRaisesRegex(ValueError, 'Unexpected source notice'):
                    community.check(source)
                path.unlink()
                with self.assertRaisesRegex(ValueError, 'Expected both'):
                    community.check(source)
                path.mkdir()
                with self.assertRaises(ValueError):
                    community.check(source)
                path.rmdir()
                path.write_bytes(content)
        extra = source / 'registry.json'
        extra.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Unexpected collection entry'):
            community.check(source)
        extra.unlink()
        (source / 'LICENSE').unlink()
        (source / 'NOTICE.md').unlink()
        self.assertEqual(list(community.check(source)), ['initializers/class-schedule/1'])

    def test_linked_source_notice_is_rejected_even_with_the_right_content(self):
        source = self.root / 'source'
        self.cli('get', 'class-schedule@1', '--out', source)
        notice = source / 'NOTICE.md'
        original = notice.rename(self.root / notice.name)
        try:
            notice.symlink_to(original)
        except (OSError, NotImplementedError):
            self.skipTest('Links unavailable')
        with self.assertRaises(ValueError):
            community.check(source)

    def test_standalone_component_and_full_dependency_tree(self):
        out = self.root / 'parts'
        self.cli('get', 'button-contrast@1', '--out', out)
        self.assertEqual(list(community.check(out)), ['patches/button-contrast/1'])
        self.assertEqual(sorted(p.name for p in out.iterdir()), ['LICENSE', 'NOTICE.md', 'patches'])
        self.assertFalse(list(out.rglob('selection.json')))
        with self.assertRaises(ValueError):
            self.cli('get', 'sms-tables@1', '--out', out)
        source = self.root / 'prices'
        self.cli('get', 'prices@1', '--task', '--out', source)
        self.assertEqual(len(community.check(source)), 4)
        (source / 'patches/button-contrast/1/registry').rename(self.root / 'missing')
        with self.assertRaises(ValueError):
            community.check(source)

    def test_private_export_never_registers_submissions_or_executes_rules(self):
        source, folder = self.submission()
        out = self.root / 'render'
        (folder / 'judge.py').write_text(
            'def judge(before, after, answer, bridge, cache):\n    raise AssertionError("not executed")\n')
        report = community.check(source)['tasks/submission/1']
        result = self.cli('export', 'submission@1', '--root', source, '--out', out)
        self.assertEqual(result['revision'], report['revision'])
        self.assertEqual(sha({p.name: p.read_bytes().decode() for p in out.iterdir()}), report['scripts'])
        self.assertFalse(any(row['id'] == 'submission' for row in community.index()['tasks']))
        with self.assertRaises(ValueError):
            self.cli('export', 'submission@1', '--out', self.root / 'bad')
        with self.assertRaises(ValueError):
            self.cli('export', 'sms@1', '--root', source, '--out', self.root / 'absent')
        with self.assertRaises(ValueError):
            self.cli('export', 'submission@1', '--root', source, '--out', out)

    def test_reject_unsafe_content_and_declared_badges(self):
        source, folder = self.submission()
        for name, payload in [('evidence.json', b'{}'), ('app.apk', b'package'),
                              ('notes.env', b'secret'), ('README.md', b'ghp_' + b'0' * 34)]:
            with self.subTest(name=name):
                (folder / name).write_bytes(payload)
                with self.assertRaises(ValueError):
                    community.check(source)
                (folder / name).unlink()
        (folder / 'README.md').write_text('Test reference')
        manifest = folder / 'manifest.json'
        meta = json.loads(manifest.read_bytes())
        for override in [dict(checks=['independent_review']), dict(origin='project'), dict(license=''),
                         dict(components=['../sample@1']), dict(components=['unknown@1']), dict(version='2')]:
            manifest.write_text(json.dumps(dict(meta, **override)))
            with self.assertRaises(ValueError):
                community.check(source)

    def test_no_missing_judge_or_blank_goal(self):
        source, folder = self.submission()
        data = folder / 'selection.json'
        selection = json.loads(data.read_bytes())
        data.write_text(json.dumps(dict(selection, task='   ')))
        with self.assertRaises(ValueError):
            community.check(source)
        (folder / 'judge.py').unlink()
        data.write_text(json.dumps(dict(selection, example=' ')))
        with self.assertRaises(ValueError):
            community.check(source)

    def test_initializers_keep_target_options_without_other_apps(self):
        for app, key, value in [('upstream/amaze-file-manager', 'observe', ['ui:visible']),
                                ('digiworld/music', 'restore', False)]:
            target = self.root / key
            source = (f"TARGETS = {{{app!r}: {records()[app]['fingerprint']!r}}}\n"
                      "def initialize(app_id, before, ctx):\n    raise AssertionError('no execution')\n")
            raw = dict(apps=[app, 'maigym/sonora_music'], task='Test', **{key: {app: value}})
            raw[key]['maigym/sonora_music'] = ['excluded']
            files = {'inputs/selection.json': json.dumps(raw).encode(),
                     'inputs/recipe.json': b'{"extensions":[],"local_apps":[]}',
                     'inputs/initializer.py': source.encode(), 'inputs/judge.py': b'# ignored'}
            apps, task, parts = share._ingredients(files)
            self.assertEqual(json.loads(parts[0].files['options.json']), {key: {app: value}})
            staged = share._stage('other', [parts[0].id], apps, task, parts)
            share.write_sources(target, staged)
            manifest, = target.rglob('manifest.json')
            info = json.loads(manifest.read_bytes())
            info.update(author='Test', license='MIT', title=['Test', '测试'], summary=['Test', '测试'],
                        validation=['Static check', '静态检查'])
            manifest.write_text(json.dumps(info))
            self.assertEqual(len(community.check(target)), 1)

    def test_stale_pin_or_changed_scripts_fail_closed(self):
        row = self.collection.row(self.collection.get('sms@1', True))
        body = dict(kind='task', id='sms', version='1', revision=row['revision'])
        for change in [dict(id='../sms'), dict(kind='component'), dict(version=1), dict(path='judge.py'),
                       dict(kind='arbitrary'), dict(revision='a' * 64)]:
            with self.assertRaises(ValueError):
                community.download(dict(body, **change))
        with mock.patch.object(community, 'scripts', return_value={'setup.py': 'unexpected'}):
            with self.assertRaises(ValueError):
                community.download(body)
        source = self.root / 'source'
        self.cli('get', 'sms@1', '--task', '--out', source)
        (source / 'tasks/sms/1/README.md').write_text('different version')
        with self.assertRaises(ValueError):
            community.check(source)

    def test_dependency_cycle_and_symlink_are_rejected(self):
        source = self.root / 'source'
        self.cli('get', 'class-schedule@1', '--out', source)
        folder = source / 'initializers/class-schedule'
        folder.rename(source / 'initializers/loop')
        folder = source / 'initializers/loop/1'
        manifest = folder / 'manifest.json'
        info = json.loads(manifest.read_bytes())
        manifest.write_text(json.dumps(dict(info, id='loop', dependencies=['loop@1'])))
        with self.assertRaisesRegex(ValueError, 'Circular'):
            community.check(source)
        manifest.write_text(json.dumps(dict(info, id='loop')))
        self.assertEqual(len(community.check(source)), 1)
        try:
            (folder / 'README.md').symlink_to(manifest)
        except (OSError, NotImplementedError):
            self.skipTest('Links unavailable')
        with self.assertRaisesRegex(ValueError, 'Links'):
            community.check(source)
