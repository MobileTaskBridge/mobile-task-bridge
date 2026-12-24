"""Local app source additions and the reusable bulk-copy example."""
import copy
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import extensions
from mtb.catalog import records, sha
from mtb.export import scripts
from mtb.initializer import read_initializer
from mtb.runtime.patches import apply_extensions


DEMO = Path(__file__).resolve().parents[1] / 'examples/patch-business'
APP = 'mobilegym-plusplus/notes'
TARGET = 'system/Notes/components/CopyNotes.tsx'


class ExtraFiles(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.registry = self.root / 'extensions'
        registry = mock.patch.object(extensions, 'REGISTRY', self.registry)
        registry.start()
        self.addCleanup(registry.stop)

    def register(self, path=TARGET, *, content='export const copy = true;', app=APP, slug='copy', **extra):
        name = app + '/' + slug
        folder = self.registry / name
        folder.mkdir(parents=True, exist_ok=True)
        meta = dict(level='L2', base=records()[app]['fingerprint'], summary='Local repair', capabilities=['repair'])
        (folder / 'manifest.json').write_text(json.dumps(meta), encoding='utf-8')
        edits = [dict(path=path, create=content, **extra)]
        (folder / 'changes.json').write_text(json.dumps(edits), encoding='utf-8')
        return name

    def test_create_new_sibling_with_pinned_content(self):
        name = self.register(content='// 示例\n')
        extension = extensions.resolve([name])[0]
        pinned = name + '@' + extension['digest']
        self.assertEqual([extension], extensions.resolve([pinned]))
        self.register(content='Changed')
        with self.assertRaisesRegex(ValueError, 'changed'):
            extensions.resolve([pinned])
        path = self.root / TARGET
        path.parent.mkdir(parents=True)
        plan = {'extensions': [extension]}
        apply_extensions(plan, self.root)
        self.assertEqual(path.read_bytes(), '// 示例\n'.encode())
        with self.assertRaisesRegex(ValueError, 'already exists'):
            apply_extensions(plan, self.root)
        extension['changes'][0]['create'] = 'Changed'
        with self.assertRaisesRegex(ValueError, 'digest'):
            apply_extensions(plan, self.root)

    def test_source_roots_and_types(self):
        for app, path in [
                ('phoneworld/mjd', 'assets/patch.json'),
                ('maigym/sonora_music', 'Add.js'),
                ('scalewob/cainiao', 'js/helper.js'),
                ('mobilegym-plusplus/alipay', 'apps/Alipay/Search.tsx'),
                ('mobilegym/notes', 'system/Notes/Copy.ts'),
                ('foldmobilegym/notes', 'system/Notes/Patch.css')]:
            with self.subTest(app=app):
                extensions.resolve([self.register(path, app=app)])
        for app, path in [
                ('digiworld/music', 'helper.js'), ('appsim/amazon', 'helper.js'),
                ('phoneworld/mjd', 'AndroidManifest.xml'),
                ('maigym/sonora_music', 'app.kt'), ('scalewob/cainiao', 'proxy.py'),
                (APP, 'os/helpers.ts'), (APP, 'system/Notes/notesapp.tsx'),
                (APP, 'system/Notes/package.json'), (APP, 'system/Notes/manifest.ts'),
                (APP, 'system/Notes/missing/copy.ts'), (APP, '../copy.ts'),
                (APP, '/system/Notes/Demo.tsx'), (APP, 'system/Notes/X:ADS.js'),
                (APP, r'system/Notes/..\copy.ts'), (APP, 'system/Notes/AUX.ts')]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                extensions.resolve([self.register(path, app=app)])

    def test_reject_invalid_content_and_conflicts(self):
        for bad in ('\x00', None, True, '   ', 'a' * (256 * 1024 + 1)):
            with self.assertRaises(ValueError):
                extensions.resolve([self.register(content=bad)])
        with self.assertRaisesRegex(ValueError, '512 KiB'):
            extensions.resolve([self.register(content='a' * (512 * 1024))])
        with self.assertRaises(ValueError):
            extensions.resolve([self.register(before='x', after='y')])
        for path in (TARGET, TARGET.replace('CopyNotes', 'copynotes')):
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                extensions.resolve([self.register(), self.register(path, slug='other')])

    def test_no_symlinked_parent_or_destination(self):
        plan = {'extensions': extensions.resolve([self.register()])}
        path = self.root / TARGET
        other = self.root / 'outside'
        other.mkdir()
        path.parent.parent.mkdir(parents=True)
        try:
            path.parent.symlink_to(other, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest('Links unavailable')
        with self.assertRaises(ValueError):
            apply_extensions(plan, self.root)
        self.assertEqual([], list(other.iterdir()))
        path.parent.unlink()
        path.parent.mkdir()
        path.symlink_to(other / 'untouched')
        with self.assertRaises(ValueError):
            apply_extensions(plan, self.root)
        self.assertEqual([], list(other.iterdir()))

    def test_notes_demo_rebuild_without_registry_and_grade_controls(self):
        name = runpy.run_path(str(DEMO / 'register.py'))['register'](self.registry)
        with self.assertRaises(FileExistsError):
            runpy.run_path(str(DEMO / 'register.py'))['register'](self.registry)
        pair = scripts(json.loads((DEMO / 'selection.json').read_bytes()),
                       extensions=[name], initializer=read_initializer(DEMO / 'initializer.py'),
                       judge=(DEMO / 'judge.py').read_text(encoding='utf-8'))
        self.registry.rename(self.root / 'moved')
        ns = {'__name__': 'offline_check'}
        exec(pair['setup.py'], ns)
        plan = ns['SPEC']['apps'][0]
        self.assertEqual(plan['extensions'][0]['level'], 'L3')
        site = self.root / 'site'
        (site / TARGET).parent.mkdir(parents=True)
        page = site / plan['extensions'][0]['changes'][1]['path']
        page.parent.mkdir()
        page.write_text('\n'.join(edit['before'] for edit in plan['extensions'][0]['changes'][1:]), encoding='utf-8')
        ns['apply_extensions'](plan, site)
        self.assertEqual((site / TARGET).read_text(encoding='utf-8'), (DEMO / 'CopyNotes.tsx').read_text(encoding='utf-8'))
        self.assertIn('<CopyNotes ', page.read_text(encoding='utf-8'))
        grade = runpy.run_path(str(DEMO / 'judge.py'))['judge']
        scope = {}
        exec(ns['TEMPLATES']['initializer'], scope)
        ctx = mock.Mock(seed=lambda fields: {'app': fields})
        start = {APP: scope['initialize'](APP, {}, ctx)}
        self.assertEqual(sha(start[APP]['app']), json.loads((DEMO / 'results.json').read_bytes())['initial'])
        end = copy.deepcopy(start)
        notes = end[APP]['app']['notes']

        def passed():
            return all(grade(start, end, '', None, None).values())

        self.assertFalse(passed())
        for i in (0, 2):
            notes.append(dict(notes[i], id=str(i), title=notes[i]['title'] + ' (copy)'))
        self.assertTrue(passed())
        notes[-1]['content'] += 'changed'
        self.assertFalse(passed())
        notes[-1]['content'] = notes[2]['content']
        notes[0]['title'] = 'overwritten'
        self.assertFalse(passed())
