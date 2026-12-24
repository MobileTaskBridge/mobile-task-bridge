"""The publishable directory is a fresh, explicit snapshot with no local state."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import community, extensions, history
from mtb.cases import case_index
from mtb.catalog import records, read
from tools import build_site


class PublicSiteTests(TestCase):
    def test_only_reviewed_catalog_and_static_assets(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            history_dir = base / 'private'
            history_dir.mkdir()
            (history_dir / 'evidence.json').write_text('PRIVATE_DEVICE_MARKER')
            site = base / 'site'
            with (mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(history_dir)),
                  mock.patch.object(extensions, 'REGISTRY', history_dir),
                  mock.patch.object(history, 'list_tasks', side_effect=AssertionError('read history'))):
                build_site.build(site)
            files = {f.relative_to(site).as_posix() for f in site.rglob('*') if f.is_file()}
            self.assertEqual(files, {*build_site.ASSETS, 'index.html', 'catalog.json', '.nojekyll',
                                     'LICENSE', 'NOTICE.md', 'preview/sms-tables/index.html'})
            for name in ('demo/en.mp4', 'demo/en.jpg', 'demo/zh.mp4', 'demo/zh.jpg'):
                self.assertEqual((site / 'about' / name).read_bytes(),
                                 (build_site.ROOT / 'site' / name).read_bytes())
            self.assertNotIn('history.js', files)
            self.assertNotIn('share.css', files)
            data = json.loads((site / 'catalog.json').read_bytes())
            self.assertEqual(data['community'], community.index())
            self.assertEqual(data['sources'], read('sources.json'))
            self.assertEqual(data['cases'], case_index())
            self.assertEqual(len(data['records']), len(records()))
            self.assertEqual(data['initial'], {'apps': [], 'task': ''})
            self.assertFalse({'history_available', 'candidates', 'history', 'notes'} & data.keys())
            for name in files:
                self.assertNotIn(b'PRIVATE_DEVICE_MARKER', (site / name).read_bytes())
            with self.assertRaises(ValueError):
                build_site.build(site)

    def test_unreviewed_demo_cannot_be_published(self):
        read = build_site._read

        def changed(path):
            return read(path) + (b'changed' if path.name == 'en.jpg' else b'')

        with TemporaryDirectory() as directory, mock.patch.object(build_site, '_read', changed):
            site = Path(directory) / 'site'
            with self.assertRaisesRegex(ValueError, 'Unreviewed demo asset'):
                build_site.build(site)
            self.assertFalse(site.exists())

    def test_project_link_only(self):
        for link in ('javascript:alert(1)', 'https://user@github.com/org/repo',
                     'https://github.com/org/repo?token=private', 'https://github.com/org/..'):
            with self.assertRaises(ValueError):
                build_site.snapshot(link)
