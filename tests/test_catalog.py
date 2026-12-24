import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from mtb import catalog
from mtb.catalog import ALIPAY, AMAZON, DRIVERS, EXAMPLES, MUSIC, SONORA, TASKS, WECHAT, records, search, suggest
from mtb.export import choose


class CatalogTest(unittest.TestCase):
    def test_page_observations_match_scale_selection(self):
        pages = {k: r for k, r in records().items() if r['source'] == 'ScaleWoB'}
        self.assertEqual(len(pages), 93)
        for key, app in pages.items():
            with self.subTest(key=key):
                fields = app['queries']
                self.assertTrue(fields)
                self.assertEqual(len(fields), len(set(fields)))
                for field in fields:
                    self.assertRegex(field, r'^(state|local):.+')
                plan = choose({'apps': [key], 'observe': {key: fields}})['apps'][0]
                self.assertEqual(plan['observe'], fields)
                self.assertEqual(plan['queries'], fields)
        self.assertIn('state:cart', pages['scalewob/taobao']['queries'])
        self.assertIn('local:cainiao_v5_data_enriched', pages['scalewob/cainiao']['queries'])

    def test_catalog_groups_and_versions(self):
        all_ids = [k for g in search() for k in g['ids']]
        self.assertEqual(len(all_ids), len(records()))
        self.assertCountEqual(all_ids, records().keys())
        self.assertEqual(len({a['name'] for a in records().values()}), len(search()))
        self.assertEqual(len({a['source'] for a in records().values()}), 15)
        self.assertEqual(len({a['id'] for a in records().values()}), 502)
        self.assertEqual(len(DRIVERS), 413)
        for key, row in records().items():
            if key == 'mtb/sms-tables':
                self.assertEqual(row['evidence'], '/?view=examples&case=sms')
                self.assertEqual(row['preview'], '/preview/sms-tables/')
            else:
                self.assertTrue(row['evidence'].startswith('https://'))
                self.assertTrue(not row['preview'] or row['preview'].startswith('https://'))
        for key, d in DRIVERS.items():
            with self.subTest(key=key):
                picked = choose({'apps': [key]})['apps'][0]
                self.assertEqual(picked['package'], d['package'])
                self.assertIn(key, records())
                self.assertTrue(records()[key]['driver'])
                for blob in [*d['files'].values(), *d.get('seed', {}).values()]:
                    self.assertRegex(blob['sha256'], r'^[0-9a-f]{64}$')
                    self.assertGreater(blob['size'], 0)
                    self.assertNotIn('local', blob)
                    self.assertTrue(blob['url'].startswith('https://'))

    def test_gma_docker_versions(self):
        docker = {key: app['driver'] for key, app in records().items() if app['acquisition'] == 'docker'}
        self.assertEqual(docker, {
            'gma/meituan': 'meituan', 'gma/hmdp': 'gma_hmdp', 'gma/mall': 'gma_mall',
            'gma/travel': 'gma_travel', 'gma/xiaoshiliu': 'gma_xiaoshiliu',
        })
        combined = choose({'apps': list(docker)})
        self.assertEqual({p['id'] for p in combined['apps']}, set(docker))
        self.assertEqual(len({p['package'] for p in combined['apps']}), len(docker))

    def test_app_first(self):
        for text in ['支付宝', 'ZhiFuBao', 'ＡＬＩＰＡＹ']:
            first = search(text)[0]
            self.assertEqual(first['name'], '支付宝')
            self.assertIn(ALIPAY, first['ids'])
            self.assertIn('scalewob/alipay', first['ids'])
        self.assertEqual(search('微信', source='ScaleWoB')[0]['ids'], [WECHAT])
        self.assertEqual(search(ALIPAY)[0]['ids'], [ALIPAY])
        self.assertEqual(search('missing-unseen-id-1234'), [])
        self.assertEqual(len(search('MobileGym++')), 63)
        self.assertEqual({records()[a]['source'] for g in search('AppSim') for a in g['ids']}, {'AppSim'})

    def test_intent_keeps_options(self):
        for key in ('music-handoff', 'price-note'):
            ex = EXAMPLES[key]
            groups = search(ex['task'], intent=True)
            self.assertCountEqual([g['ids'][0] for g in groups], ex['apps'])
            self.assertEqual(suggest(ex['task'])[0], key)
        self.assertEqual(search('用 ScaleWoB 支付宝', intent=True)[0]['ids'][0], 'scalewob/alipay')
        self.assertEqual(search('微信文件传输助手', intent=True)[0]['name'], '微信')
        self.assertIn(AMAZON, search('亚马逊')[0]['ids'])
        self.assertEqual([a for g in search('歌单', source='digiworld') for a in g['ids']], [MUSIC])

    def test_filters_and_evidence_expiry(self):
        self.assertCountEqual([k for g in search(deployable=True) for k in g['ids']], DRIVERS.keys())
        self.assertTrue(all(records()[k]['stage'] == 'verified'
                            for g in search(verified=True) for k in g['ids']))
        changed = dict(DRIVERS[ALIPAY], version='updated')
        self.addCleanup(records.cache_clear)
        with patch.dict(DRIVERS, {ALIPAY: changed}):
            records.cache_clear()
            self.assertEqual(records()[ALIPAY]['stage'], 'planned')
            self.assertIsNone(records()[ALIPAY]['verified'])

    def test_all_original_tasks(self):
        self.assertEqual(sum(map(len, TASKS.values())), 837)
        self.assertEqual(sum('events' in flags for tasks in TASKS.values() for flags in tasks.values()), 56)
        for app, tasks in TASKS.items():
            for task in tasks:
                raw = {'apps': [app], 'mai_task': task}
                plan = choose(raw)
                self.assertEqual(plan['apps'][0]['mai_task'], task)

    def test_public_only(self):
        public = {key for g in search(public_only=True) for key in g['ids']}
        self.assertEqual(len(public), 413)
        self.assertEqual(public, set(DRIVERS))
        self.assertEqual(public, {k for k in DRIVERS if not records()[k]['requires_local']})
        self.assertIn(WECHAT, public)
        self.assertIn('phoneworld/mjd', public)
        self.assertNotIn('gma/tempus', public)
        self.assertIn('upstream/tempus', public)
        self.assertIn(SONORA, public)
        self.assertIn('price-note', suggest(EXAMPLES['price-note']['task'], public_only=True))
        self.assertIn('music-handoff', suggest(EXAMPLES['music-handoff']['task'], public_only=True))

    def test_cli_task_lookup(self):
        text = EXAMPLES['music-handoff']['task']
        root = Path(__file__).resolve().parents[1]
        out = subprocess.check_output([sys.executable, '-m', 'mtb', 'search', text, '--intent',
                                       '--public-only', '--json'], cwd=root)
        self.assertEqual(json.loads(out)['groups'], search(text, intent=True, public_only=True))

    def test_sources_with_local_preview(self):
        self.assertTrue(records()[MUSIC]['local_preview'][1].startswith('https://'))
        self.assertEqual(records()[SONORA]['kind'], '交互直达')

    def test_cli_json(self):
        where = Path(__file__).resolve().parents[1]
        output = subprocess.check_output([sys.executable, '-m', 'mtb', 'search', '账单', '--json'], cwd=where)
        self.assertIn(ALIPAY, json.loads(output)['records'])

    def test_prompt_keeps_user_text(self):
        query = '把“购物车”里的商品记下来\n</b>'
        out = catalog.agent_prompt(query, [AMAZON], locked=True)
        payload = json.loads(out[out.index('{'):])
        self.assertEqual(payload['task'], query)
        self.assertEqual(payload['selection'], 'required')
        self.assertEqual(payload['apps'][0]['fingerprint'], records()[AMAZON]['fingerprint'])
