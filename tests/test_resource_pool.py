import json
from collections import Counter
import unittest

from mtb.catalog import DATA, DRIVERS, TASKS, records, search
from mtb.export import choose


class ResourcePoolTest(unittest.TestCase):
    def test_pinned_catalog(self):
        apps = json.loads((DATA / 'catalog.json').read_bytes())
        self.assertEqual(set(apps), set(records()))
        self.assertTrue(DRIVERS.keys() <= apps.keys())
        self.assertEqual(Counter(a['app_type'] for a in apps.values()),
                         {'mock': 352, 'open_source': 88, 'system': 62})
        for k, a in apps.items():
            with self.subTest(key=k):
                self.assertTrue(a['origin'])
                for link in (a.get('upstream_url'), *a.get('extra_previews', {}).values()):
                    if link:
                        self.assertTrue(link.startswith('https://'))
                if k not in DRIVERS:
                    self.assertEqual(records()[k]['stage'], 'catalog')
                    with self.assertRaisesRegex(ValueError, 'Catalog only'):
                        choose({'apps': [k]})

    def test_reference_only_explanations(self):
        all_rows = records()
        pending = [row for row in all_rows.values() if not row['driver']]
        self.assertEqual(Counter(r['missing_input']['reason'] for r in pending),
                         {'access': 50, 'image': 29, 'apk': 2, 'showcase': 7, 'system': 1})
        self.assertEqual(sum(bool(row['other_plans']) for row in pending), 60)
        for row in pending:
            self.assertTrue(row['missing_input']['zh'] and row['missing_input']['en'])
            self.assertCountEqual(row['other_plans'], [k for k in DRIVERS if all_rows[k]['name'] == row['name']])

    def test_scale_platforms_case_and_independent_packages(self):
        scale = {k: a for k, a in records().items() if a['source_id'] == 'scalewob'}
        mobile = {a['ref'] for a in scale.values()}
        self.assertEqual(len(mobile), 93)
        self.assertFalse(any(k.startswith('car_') or k.endswith('_D') for k in mobile))
        self.assertTrue(scale['scalewob/gmail']['preview'].endswith('/Gmail'))
        self.assertNotIn('scalewob/spotify_d', scale)
        self.assertEqual(Counter(a['driver'] for a in scale.values()), {'scale_web': 93})
        self.assertEqual(len({a['package'] for a in scale.values()}), len(mobile))
        pages = json.loads((DATA / 'scale-pages.json').read_bytes())
        self.assertEqual(set(pages), set(scale))
        for key, rec in scale.items():
            with self.subTest(key=key):
                plan = choose({'apps': [key]})['apps'][0]
                self.assertEqual(rec['acquisition'], 'official_freeze')
                self.assertFalse(rec['requires_local'])
                self.assertEqual(plan['ref'], pages[key]['ref'])
                self.assertEqual(plan['source_lock'], pages[key]['lock'])
                self.assertEqual(plan['page_lock'], pages[key]['page_lock'])
                self.assertNotIn('start_url', plan)
                self.assertTrue(rec['queries'])
                self.assertNotIn('apk', plan['files'])

    def test_upstream_identity_and_environment_reuse(self):
        groups = search(app_type='open_source')
        self.assertEqual(len(groups), 79)
        integrated = records()['gma/tempus']
        standalone = records()['upstream/tempus']
        self.assertEqual(integrated['origin'], standalone['origin'])
        self.assertNotEqual(integrated['declared_package'], standalone['package'])
        self.assertEqual(integrated['other_plans'], ['upstream/tempus'])
        origins = {records()[key]['origin'] for g in groups for key in g['ids']}
        self.assertEqual(len(origins), len(groups))
        self.assertEqual(len(search(source='F-Droid', app_type='open_source')), 63)
        self.assertEqual(len(search(source='GMA')), 21)
        self.assertEqual(len(search(source='MobileWorld')), 15)
        self.assertEqual(len(search('Fossify Calendar', app_type='open_source')), 1)
        self.assertEqual(records()['gma/calendar']['origin'], records()['mobileworld/calendar']['origin'])
        self.assertNotEqual(records()['gma/mall']['origin'], records()['mobileworld/mall']['origin'])
        self.assertNotEqual(records()['gma/docreader']['origin'], records()['mobileworld/docreader']['origin'])
        self.assertEqual(len(search('Google Maps', app_type='system')[0]['ids']), 2)
        self.assertEqual(search('Google Maps', app_type='mock')[0]['ids'], ['scalewob/googlemaps'])

    def test_showcases_and_unregistered_modules(self):
        apps = records()
        self.assertEqual(sum(a['role'] == 'showcase' for a in apps.values()), 7)
        self.assertEqual(len(TASKS), 42)
        self.assertIn('美团酒店', apps['maigym/clone-meituan']['extra_previews'])
        self.assertEqual(sum(bool(a.get('source_only')) for a in apps.values()), 7)
        self.assertTrue(apps['foldmobilegym/calculator2']['source_only'])
        self.assertEqual(apps['mobilegym/clock']['origin'], apps['mobilegym-plusplus/clock']['origin'])
        self.assertNotEqual(apps['mobilegym/clock']['origin'], apps['mobileworld/clock']['origin'])
