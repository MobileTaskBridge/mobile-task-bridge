import unittest
from collections import Counter
from urllib.parse import urldefrag

from mtb.catalog import LANGUAGES, read, records, search
from tools.check_previews import preview_urls, image_digests


def ids(**filters):
    return {key for g in search(**filters) for key in g['ids']}


class ProfileTest(unittest.TestCase):
    def test_english_names_and_provenance(self):
        groups = search()
        self.assertEqual(len(groups), 305)
        self.assertEqual(len({r['english_name'] for r in records().values()}), len(groups))
        for group in groups:
            versions = [records()[key] for key in group['ids']]
            self.assertEqual(len({(r['english_name'], r['category']) for r in versions}), 1)
        self.assertEqual(search('Alipay')[0]['name'], '支付宝')
        self.assertEqual(ids(text='F-Droid'), ids(source='F-Droid'))
        self.assertEqual(len(ids(distribution='F-Droid')), 56)
        self.assertEqual(len(ids(distribution='AndroidWorld')), 14)
        self.assertTrue(ids(used_by='AndroidWorld') >= ids(distribution='AndroidWorld'))
        self.assertTrue(ids(used_by='AnyAppBench'))
        self.assertFalse(ids(used_by='PhoneBench'))
        self.assertEqual(sum(a.get('client_family') == 'PhoneBench' for a in records().values()), 6)

    def test_languages(self):
        for r in records().values():
            self.assertTrue(set(r['languages']) <= set(LANGUAGES) - {'unknown'})
            self.assertEqual(bool(r['languages']), r['language_basis'] != 'unknown')
        exact = ids(language='zh', observed=True)
        self.assertIn('mobilegym-plusplus/alipay', exact)
        self.assertIn('appsim/jd', exact)
        self.assertIn('maigym/sable_privacy', exact & ids(language='en', observed=True))
        self.assertIn('scalewob/gmail', ids(language='en', observed=True))
        self.assertIn('scalewob/mijia', exact)
        self.assertEqual(sum(r['language_basis'] == 'web' for key, r in records().items()
                             if key.startswith('scalewob/')), 93)
        self.assertEqual(records()['scalewob/gmail']['initial_scene'], 'content')
        self.assertEqual(records()['scalewob/spotify']['initial_scene'], 'signin')
        self.assertIn('mobilegym/calculator', ids(language='symbols'))
        self.assertIn('upstream/quik-sms', ids(language='unknown'))
        self.assertIn('upstream/notallyx', ids(language='en', observed=True))
        with self.assertRaisesRegex(ValueError, 'language'):
            search(language='unsupported')

    def test_preview_inventory(self):
        audit = preview_urls()
        self.assertEqual(len(audit), 233)
        self.assertTrue(all(url.startswith('https://') for url in audit))
        digests = image_digests()
        self.assertTrue(digests.keys() <= audit.keys())
        self.assertEqual(len(digests), 58)
        for digest in digests.values():
            self.assertRegex(digest, '^[a-f0-9]{64}$')
        for key, row in records().items():
            if row.get('screenshot'):
                self.assertIn(row['screenshot'], digests)
            if row['preview_type'] == 'bundled':
                self.assertEqual(key, 'mtb/sms-tables')
                self.assertNotIn(row['preview'], audit)
                continue
            if not row['preview']:
                continue
            self.assertIn(urldefrag(row['preview'])[0], audit)
            if row['preview_type'] == 'launcher':
                self.assertEqual(row['preview_checked'], 'http')
            if row['preview_type'] == 'device':
                self.assertEqual(row['ref'], row['preview_route'])
                self.assertEqual(row['preview_checked'], 'route')

    def test_changed_images_are_not_the_primary_preview(self):
        images = image_digests()
        changes = read('preview-changes.json')
        marked = {r['changed_screenshot']: r for r in records().values() if 'changed_screenshot' in r}
        self.assertEqual(set(changes), set(marked))
        for url, info in changes.items():
            row = marked[url]
            self.assertNotEqual(images[url], info['observed_sha256'])
            self.assertEqual(row['screenshot'], url)
            self.assertNotEqual(row['preview'], url)
            self.assertIn(url, row['extra_previews'].values())
            self.assertTrue(row['preview'].startswith('https://'))

    def test_first_launch(self):
        prompts = Counter(r['system_prompt'] for r in records().values() if r.get('system_prompt'))
        self.assertEqual(prompts, {'notifications': 9, 'sms_role': 3, 'photos': 2, 'audio': 3, 'contacts': 4,
                                   'location': 2, 'calendar': 1, 'microphone': 1})
        self.assertEqual(records()['upstream/tempus']['system_prompt'], 'notifications')
        for key in {key for key, row in records().items() if row.get('distribution')}:
            r = records()[key]
            self.assertEqual(set(r['first_screen']), {'en', 'zh'})
            self.assertEqual(r['stage'] == 'plan', bool(r.get('system_prompt')))

    def test_localized_and_mixed_query(self):
        result = ids(language='en', observed=True, category='shopping', deployable=True)
        self.assertIn('appsim/amazon', result)
        self.assertNotIn('appsim/jd', result)
