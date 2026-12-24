"""Heima Dianping adapter checks. No network access or Docker daemon required."""

import io
import json
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from mtb.runtime import gma_hmdp as hmdp


class HmdpTest(unittest.TestCase):
    def setUp(self):
        self.empty = dict(user_id=hmdp._HMDP_OWNER, index_id=hmdp._HMDP_OWNER, shops=110, favorites=[])
        self.target = dict(
            id=101, name="Ruby Slipper - New Orleans", area="New Orleans", address="200 Magazine St"
        )
        self.full = dict(self.empty, favorites=[self.target])

    def test_read_only_shop_query_covers_both_favorite_shards(self):
        stack = Mock()
        stack.exec.return_value = json.dumps(
            dict(self.full, favorites=[self.target, dict(self.target, id=5, name="B")])
        )
        self.assertEqual([row["id"] for row in hmdp.hmdp_state(stack)["favorites"]], [5, 101])
        stack.exec.assert_called_once()
        query = stack.exec.call_args.kwargs["stdin"]
        self.assertIn(b"START TRANSACTION READ ONLY", query)
        for shard in (b"hmdp_0", b"hmdp_1"):
            self.assertIn(shard + b".tb_shop_favorite", query)
        stack.exec.return_value = ""
        with self.assertRaises(ValueError):
            hmdp.hmdp_state(stack)

    def test_incomplete_shop_or_inconsistent_owner_raises(self):
        hmdp.hmdp_pair(self.empty, self.full)
        for change in (
            dict(user_id=False),
            dict(index_id=0),
            dict(shops=10),
            dict(favorites=[self.target, self.target]),
            dict(favorites=[dict(self.target, id=True)]),
            dict(favorites=[dict(self.target, name=None)]),
            dict(favorites=[dict(self.target, area="")]),
            dict(favorites=[dict(self.target, id=111)]),
            dict(favorites=None),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                hmdp.hmdp_pair(self.empty, dict(self.full, **change))
        with self.assertRaises(ValueError):
            hmdp.hmdp_pair(self.full, self.full)

    def test_one_published_web_service_and_two_separate_imports(self):
        stack = Mock()
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("hmdp-export/.env", "DB_ROOT_PASSWORD=synthetic-fixture\n")
            for role in ("mysql8", "redis7", "backend", "frontend"):
                z.writestr("hmdp-export/docker-images/" + role + ".tar.gz", role)
            for shard in (0, 1):
                z.writestr(f"hmdp-export/data/db/hmdp_{shard}_full.sql", f"SELECT {shard};")
        with patch.object(hmdp, "_hmdp_sql") as query, patch.object(hmdp, "_hmdp_media"):
            hmdp.hmdp_start(stack, archive)
        published = [
            (c.args[0], c.kwargs["port"]) for c in stack.create.call_args_list if c.kwargs.get("port")
        ]
        self.assertEqual(published, [("frontend", 80)])
        for idx in (0, 1):
            command = query.call_args_list[idx].args[1]
            self.assertIn(f"USE hmdp_{idx};".encode(), command)
            self.assertTrue(command.endswith(f"SELECT {idx};".encode()))

    def test_rejects_paths_outside_the_upload_folder(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("hmdp-export/data/uploads/../bad.jpg", b"bad")

        with self.assertRaisesRegex(ValueError, "Unexpected GMA HMDP upload"):
            hmdp._hmdp_media(Mock(root=Path("unused")), archive)
