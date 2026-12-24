import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from mtb.compare import compare, differences


class CompareTest(unittest.TestCase):
    def test_fields_only(self):
        first = {'users': [{'name': 'private-first', 'active': True}, {'name': 'a'}]}
        second = {'users': [{'name': 'b', 'active': 1}, {'name': 'c'}, {'name': 'd'}]}
        found = differences(first, second)
        self.assertNotIn('private-first', str(found))
        self.assertIn({'field': '$.users[].name', 'kind': 'value', 'count': 2}, found)
        self.assertIn({'field': '$.users[].active', 'kind': 'type', 'count': 1}, found)
        self.assertIn({'field': '$.users', 'kind': 'length', 'count': 1}, found)
        self.assertFalse(differences(first, first))

    def test_phases(self):
        with TemporaryDirectory() as tmp:
            a = Path(tmp) / 'a.json'
            b = Path(tmp) / 'b.json'
            first = {'id': 'x', 'before': {'app': {'count': 0}}, 'after': {'app': {'count': 1}}}
            a.write_text(json.dumps(first), encoding='utf-8')
            b.write_text(json.dumps(dict(first, after={'app': {'count': 2}})), encoding='utf-8')
            self.assertFalse(compare(a)['same'])
            self.assertTrue(compare(a, b)['same'])
            self.assertFalse(compare(a, b, after=True)['same'])
            b.write_text(json.dumps(dict(first, id='y')), encoding='utf-8')
            with self.assertRaises(ValueError):
                compare(a, b)
            with self.assertRaises(ValueError):
                compare(a, after=True)
