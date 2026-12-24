"""Synthetic pickup baselines and mutations. Real codes, app data and private assets are not needed."""
import copy
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

from mtb.export import choose, scripts
from mtb.runtime.probes import check_mobilegym_snapshot

ROOT = Path(__file__).resolve().parents[1] / 'examples/pickup-note'
JUDGE = runpy.run_path(str(ROOT / 'judge.py'))['judge']
STORAGE = 'local:cainiao_v5_data_enriched'


def fixture(case):
    def screen(ref, **app):
        return dict(active=ref, installed=[ref], registered=[ref], app=app)
    spec = json.loads((ROOT / (case + '.json')).read_bytes())
    source, dest = spec['apps']
    bridge = SimpleNamespace(SPEC=choose(spec), check_mobilegym_snapshot=check_mobilegym_snapshot)
    orders = [dict(id='0', status='已签收', direction='incoming', code='999'),
              dict(id='1', status='待取件', direction='outgoing', code='888'),
              dict(id='2', status='待取件', direction='incoming', code='0-007'),
              dict(id='3', status='待取件', direction='incoming', code='1-002')]
    old = dict(id='a', title='old', content='preserve me', folderId='home')
    mail = (dict(ref='cainiao', app={STORAGE: dict(parcels=orders)}) if case.startswith('scale') else
            screen('cainiao', packages=[dict(id='a', status='待取件', pickupCode='000018')]))
    before = {source: mail, dest: screen('notes', notes=[old])}
    after = copy.deepcopy(before)
    answer = ('0-007 1-002' if case.endswith('two') else '0-007') if case.startswith('scale') else '000018'
    after[dest]['app']['notes'].append(dict(id='b', title='Pickup', content=answer, folderId='home'))

    def grade(current):
        return all(JUDGE(before, current, None, bridge, None).values())
    return source, dest, before, after, grade


class PickupTest(unittest.TestCase):
    def test_quantity_cannot_be_relaxed_silently(self):
        for label in ['scale-one', 'plus-one', 'scale-two']:
            source, dest, before, after, grade = fixture(label)
            with self.subTest(label=label):
                self.assertTrue(grade(after))
                self.assertFalse(grade(before))
        source, dest, before, after, grade = fixture('plus-two')
        with self.assertRaisesRegex(ValueError, 'Insufficient pending'):
            grade(after)
        spec = json.loads((ROOT / 'scale-two.json').read_bytes())
        self.assertEqual(spec['task'], json.loads((ROOT / 'plus-two.json').read_bytes())['task'])
        pair = scripts(spec, judge=(ROOT / 'judge.py').read_text(encoding='utf-8'))
        self.assertIn('exact_codes_in_order', pair['evaluator.py'])
        self.assertIn('org.mtb.scale.s_cainiao', pair['setup.py'])

    def test_false_positive_controls(self):
        source, dest, before, after, grade = fixture('scale-two')
        for patch in [dict(content='0-007'), dict(content='1-002 0-007'), dict(content='0-007  1-002'),
                      dict(content='0-007 1-002 extra'), dict(content='0-007 0-007'), dict(content=''),
                      dict(content='007 1002'), dict(title='pickup'), dict(trashedAt=1),
                      dict(hasImage=True), dict(checklist=['x'])]:
            trial = copy.deepcopy(after)
            trial[dest]['app']['notes'][-1].update(patch)
            with self.subTest(patch=patch):
                self.assertFalse(grade(trial))
        trial = copy.deepcopy(after)
        trial[dest]['app']['notes'][0]['content'] = 'changed'
        self.assertFalse(grade(trial))
        trial = copy.deepcopy(after)
        trial[dest]['app']['notes'].append(dict(trial[dest]['app']['notes'][-1], id='second'))
        self.assertFalse(grade(trial))
        trial = copy.deepcopy(after)
        trial[source]['app'][STORAGE]['parcels'][2]['status'] = '已签收'
        self.assertFalse(grade(trial))

    def test_bad_evidence(self):
        source, dest, before, after, grade = fixture('scale-two')
        before[dest]['app']['notes'][0]['title'] = 'Pickup'
        with self.assertRaisesRegex(ValueError, 'Unexpected baseline'):
            grade(after)
        source, dest, before, after, grade = fixture('scale-two')
        before[source]['app'][STORAGE]['parcels'][-1]['code'] = '0-007'
        with self.assertRaisesRegex(ValueError, 'Unexpected baseline'):
            grade(after)
        source, dest, before, after, grade = fixture('scale-two')
        after[dest]['app']['notes'][-1]['id'] = 'a'
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            grade(after)
        source, dest, before, after, grade = fixture('scale-two')
        before[source]['app'][STORAGE]['parcels'][2]['code'] = 42
        with self.assertRaisesRegex(ValueError, 'unusable pickup code'):
            grade(after)
