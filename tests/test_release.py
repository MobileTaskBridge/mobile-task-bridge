"""Content and isolation guarantees of the portable distribution."""
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import build_release as release


class PortableReleaseTests(unittest.TestCase):
    def test_archive_scope(self):
        with ZipFile(BytesIO(release.build())) as archive:
            self.assertIsNone(archive.testzip())
            root = release.NAME + '/'
            paths = release.MANIFEST.read_text(encoding='utf-8').splitlines()
            self.assertEqual(archive.namelist(), [root + name for name in paths] + [root + '.gitignore'])
            self.assertEqual(archive.read(root + '.gitignore'), release.PORTABLE_IGNORE)
            self.assertEqual([name for name in paths if name.startswith('extensions/')],
                             ['extensions/README.md'])
            self.assertEqual({name for name in paths if name.endswith(('.jpg', '.mp4'))}, release.DEMO_MEDIA)
            self.assertFalse(any(name.startswith(('out/', 'studies/', 'tools/', 'tests/')) for name in paths))
            self.assertTrue({'.agents/skills/mtb-build-task/SKILL.md', 'docs/initial.md',
                             'docs/review.md', 'examples/initial-state/batch.json',
                             'mtb/web/app.js', 'site/site.js', 'NOTICE.md', 'LICENSE'} <= set(paths))
            self.assertEqual(archive.read(root + 'LICENSE'), (release.ROOT / 'LICENSE').read_bytes())
            self.assertIn(b'Mobile Task Bridge contributors', archive.read(root + 'LICENSE'))
            for file in ('README.md', 'README.zh-CN.md'):
                text = archive.read(root + file).decode()
                self.assertIn('](docs/release.md)', text)
                self.assertNotIn('](studies/', text)
                self.assertNotIn('](LOG.md)', text)
            self.assertIn(release.VERSION, archive.read(root + 'site/site.js').decode())
            self.assertIn(release.VERSION, archive.read(root + 'docs/release.md').decode())

    @unittest.skipUnless(shutil.which('git'), 'Git is required to exercise .gitignore')
    def test_extracted_gitignore_keeps_private_files_out_and_public_examples_visible(self):
        with TemporaryDirectory() as tmp, ZipFile(BytesIO(release.build())) as archive:
            archive.extractall(tmp)
            root = Path(tmp) / release.NAME
            for name in ('out/history/tasks/private.json', 'out/share/selection.json', 'out/task/setup.py',
                         'extensions/local/demo/app.json', 'extensions/mobilegym-plusplus/app/edit.py',
                         'run/.mtb-runs/initial.json', '.mtb-cache/app.json', 'selection.json',
                         'evidence-1.json', 'mobile-task.zip', 'setup.py', 'evaluator.py', '.env', 'key.jks'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            # Isolate Git from a caller's repository and global exclusion rules.
            env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
            subprocess.run(['git', 'init', '--quiet', '--template='], cwd=tmp, env=env, check=True)
            visible = subprocess.check_output(
                ['git', 'ls-files', '--others', '--exclude-per-directory=.gitignore', '-z'], cwd=tmp, env=env)
            self.assertEqual(set(visible.decode('utf-8').split('\0')[:-1]), set(archive.namelist()))

    def test_only_reviewed_ui_screens_and_demos_are_included(self):
        originals = dict(release.inputs())
        self.assertEqual({p for p in originals if p.endswith('.png')}, release.UI_IMAGES)
        read = Path.read_bytes

        for target in (next(iter(release.UI_IMAGES)), 'site/demo/en.jpg', 'site/demo/zh.mp4'):
            def changed(path):
                payload = read(path)
                return payload + b'changed' if path == release.ROOT / target else payload

            with self.subTest(target=target), patch.object(Path, 'read_bytes', changed):
                with self.assertRaisesRegex(ValueError, 'Unreviewed .*' + target):
                    list(release.inputs())

    def test_invalid_manifest_entries(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            manifest = root / 'release.txt'
            for item in release.TOP:
                (root / item).parent.mkdir(parents=True, exist_ok=True)
                (root / item).write_text('placeholder', encoding='utf-8')
            (root / 'mtb').mkdir()
            (root / 'mtb/template.txt').write_bytes(b'a\x00b')
            with patch.object(release, 'ROOT', root), patch.object(release, 'MANIFEST', manifest):
                for bad in ['LICENSE', 'mtb/../LICENSE', 'mtb/app.apk', 'extensions/private/changes.json',
                            'out/task.py', 'mtb/template.txt', 'mtb/.env',
                            'site/demo/extra.mp4', 'site/private.jpg']:
                    names = sorted([*release.TOP, bad])
                    manifest.write_text('\n'.join(names), encoding='utf-8')
                    with self.subTest(bad=bad), self.assertRaises(ValueError):
                        list(release.inputs())

    def test_links_keep_bundled_files_and_omit_research_images(self):
        source = ('[usage](../docs/guide.md#start) · [report](../studies/report.md) '
                  '![image](../studies/capture.png)')
        text = release.portable_doc('examples/README.md', source, ['docs/guide.md'])
        self.assertIn('[usage](../docs/guide.md#start)', text)
        self.assertIn('studies/report.md', text)
        self.assertNotIn('capture.png', text)
        with self.assertRaisesRegex(ValueError, 'Unresolved local link'):
            release.portable_doc('README.md', '[guide](docs/guide.md)', [])
