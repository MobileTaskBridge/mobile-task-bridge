"""GMA Travel controls. No Docker, upstream archive, emulator or network needed."""
import gzip
import io
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from mtb.runtime import gma_travel as travel


def _sample_dump(names):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as archive:
        for name in names:
            info = tarfile.TarInfo('travel-dump/travel/' + name + '.bson')
            info.size = 5
            archive.addfile(info, io.BytesIO(b'\x05\0\0\0\0'))
    buf.seek(0)
    return buf


class TravelTest(unittest.TestCase):
    def test_bounded_bson_restore(self):
        names = ['users', 'accounts', 'airports', 'hotels', 'attractions', 'flightitineraries', 'flightseats']
        names += ['table_' + chr(97+i) for i in range(26)]
        with TemporaryDirectory() as temp:
            folder = Path(temp) / 'dump'
            travel._travel_dump(_sample_dump(names), folder)
            self.assertEqual(len(list(folder.iterdir())), 33)
            self.assertEqual(gzip.decompress((folder/'flightseats.bson.gz').read_bytes()), b'\x05\0\0\0\0')
        for bad in (names[1:], ['../escape'], ['users', 'users']):
            with self.subTest(name=bad[0]), TemporaryDirectory() as temp, self.assertRaises(ValueError):
                travel._travel_dump(_sample_dump(bad), Path(temp) / 'dump')

    def test_travel_pair(self):
        owner = dict(user_id='e81b19c24125bc1a563ca06c', email='owner@example.com', first_name='owner',
                     last_name='', username='owner', hotels=250, attractions=200, airports=25,
                     bookings=[0]*3, bookmarks=[[], [], []])
        result = dict(owner, first_name='Avery', last_name='Chen')
        travel.travel_pair(owner, result)
        travel.travel_pair(owner, dict(result, bookings=[0, 0, 1]))
        with self.assertRaises(ValueError):
            travel.travel_pair(result, result)
        for change in (dict(user_id='other'), dict(email=None), dict(airports=0), dict(hotels=251),
                       dict(bookings=[True, 0, 0]), dict(bookmarks=[[], [], 'bad'])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                travel.travel_pair(owner, dict(result, **change))

    def test_missing_asset_fails_before_loading_images(self):
        with TemporaryDirectory() as tmp:
            stack = Mock(cache=Path(tmp))
            with self.assertRaises(FileNotFoundError):
                travel.travel_start(stack, Path(tmp) / 'missing')
            stack.image.assert_not_called()


    def test_arm_database_locked_and_offline(self):
        from unittest.mock import patch
        with patch('mtb.runtime.gma_stack._stack_local'), patch('mtb.runtime.gma_stack._stack_docker') as docker:
            docker.side_effect = ['aarch64', '']
            with self.assertRaises(FileNotFoundError):
                travel._travel_native_mongo(True)
            self.assertFalse(any(c.args[0] == 'pull' for c in docker.call_args_list))
            docker.side_effect = ['arm64', travel._TRAVEL_MONGO_CONFIG+' amd64']
            with self.assertRaises(ValueError):
                travel._travel_native_mongo(True)
            docker.side_effect = ['arm64', travel._TRAVEL_MONGO_CONFIG+' arm64']
            self.assertTrue(travel._travel_native_mongo(True).endswith('@'+travel._TRAVEL_MONGO_DIGEST))
            docker.side_effect = ['x86_64']
            self.assertIsNone(travel._travel_native_mongo(False))
