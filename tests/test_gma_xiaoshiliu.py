"""Offline controls for the two source-tree media sets and GMA XiaoShiLiu evidence."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from mtb.runtime import gma_media as media
from mtb.runtime import gma_xiaoshiliu as xsl


class GmaMediaTest(unittest.TestCase):
    @staticmethod
    def _source(files):
        stream = io.BytesIO()
        root = f"GMA-{media._GMA_MEDIA_REV}/src/gma/apps/seed_data/"
        with tarfile.open(fileobj=stream, mode='w:gz') as arc:
            for name, data in files:
                info = tarfile.TarInfo(root + name)
                info.size = len(data)
                arc.addfile(info, io.BytesIO(data))
        stream.seek(0)
        return stream

    def test_combined_fetch_reuses_cache_and_rejects_tampering(self):
        files = [('unrelated.txt', b'ignore'), ('mall/a.png', b'a'), ('xiaoshiliu/b.png', b'b')]
        index = {}
        for name, data in files[1:]:
            key, image = name.split('/')
            index[key] = (key, 1, 8, len(data), hashlib.sha256(image.encode()).hexdigest(),
                          hashlib.sha256(hashlib.sha256(data).digest()).hexdigest())
        with TemporaryDirectory() as tmp, patch.object(media, '_GMA_MEDIA', index), \
                patch.object(media.urllib.request, 'urlopen', return_value=self._source(files)) as get:
            cache = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                media.gma_preload_media(cache, index, True)
            result = media.gma_preload_media(cache, index)
            self.assertEqual(result['mall'], media.gma_media(cache, 'mall', True))
            self.assertEqual((result['mall'] / 'a.png').read_bytes(), b'a')
            self.assertEqual((result['xiaoshiliu'] / 'b.png').read_bytes(), b'b')
            get.assert_called_once()
            (result['mall'] / 'a.png').write_bytes(b'X')
            with self.assertRaises(ValueError):
                media.gma_media(cache, 'mall', True)
            (result['xiaoshiliu'] / 'extra.png').write_bytes(b'X')
            with self.assertRaises(ValueError):
                media.gma_media(cache, 'xiaoshiliu', True)

    def test_no_archive_selected_subdirectory(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            folder = base / 'pictures'
            folder.mkdir()
            bad = [('xiaoshiliu/images/../other.png', b'bad')]
            with self.assertRaises(ValueError):
                media._gma_stream_media(self._source(bad), {'xiaoshiliu': folder})
            self.assertFalse((base / 'other.png').exists())


class XiaoShiLiuTest(unittest.TestCase):
    def setUp(self):
        self.initial = dict(user_id='xsl_user_000', owner_id=69, posts=200, likes=[], collections=[], follows=[])

    def test_probe_sorts_post_ids_and_does_not_log_in(self):
        stack = Mock()
        stack.exec.return_value = json.dumps(dict(self.initial, likes=[240, 220]))
        self.assertEqual(xsl.xiaoshiliu_state(stack), dict(self.initial, likes=[220, 240]))
        stack.exec.assert_called_once()
        query = stack.exec.call_args.kwargs['stdin'].decode()
        self.assertTrue(query.strip().startswith('SELECT'))
        self.assertIn('target_type=1', query)
        self.assertNotIn('user_sessions', query)
        self.assertNotIn('password', query)

    def test_validate_owner_seed_and_distinct_business_records(self):
        changed = dict(self.initial, likes=[220], follows=[40], collections=[240])
        xsl.xiaoshiliu_pair(self.initial, changed)
        for invalid in (dict(likes=[220]), dict(posts=199)):
            with self.subTest(initial=invalid), self.assertRaises(ValueError):
                xsl.xiaoshiliu_pair(dict(self.initial, **invalid), changed)
        for invalid in (dict(user_id='other'), dict(owner_id=1), dict(posts=False), dict(follows=[True]),
                        dict(likes=[220, 220]), dict(likes=[240, 220]), dict(collections=[0])):
            with self.subTest(after=invalid), self.assertRaises(ValueError):
                xsl.xiaoshiliu_pair(self.initial, dict(changed, **invalid))

    def test_example_rejects_other_posts_and_extra_likes(self):
        import runpy
        src = Path(__file__).resolve().parents[1] / 'examples' / 'gma-xiaoshiliu' / 'judge.py'
        judge = runpy.run_path(str(src))['judge']
        key = 'gma/xiaoshiliu'
        for likes, expected in (([], False), ([240], False), ([220], True), ([220, 240], False)):
            with self.subTest(likes=likes):
                result = judge({key: self.initial}, {key: dict(self.initial, likes=likes)}, None, None, None)
                self.assertIs(all(result.values()), expected)
