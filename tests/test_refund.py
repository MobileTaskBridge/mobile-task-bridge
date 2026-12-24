"""Exercise the local example rule without APKs, credentials or captured phone data."""
import copy
import json
from pathlib import Path
import runpy
import unittest

from mtb.export import choose, scripts
from mtb.runtime import probes

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/refund-note'
JUDGE = runpy.run_path(str(EXAMPLE / 'judge.py'))['judge']


def capture(pay, notes):
    def screen(ref, **data):
        return dict(registered=[ref], active=ref, installed=[ref], app=data)
    rows = [dict(id=str(i), kind='other', delta=-1, displayTitle='Other') for i in range(62)]
    rows[7].update(kind='refund', displayTitle='退款-GitHub学生认证指导', delta=5.2)
    original = [dict(id=f'xn_{i}', folderId='home', title='Old', content=str(i)) for i in range(1, 6)]
    before = {pay: screen('alipay', transferRecords=rows, billSearchHistory=[]),
              notes: screen('notes', notes=original)}
    after = copy.deepcopy(before)
    after[pay]['app']['billSearchHistory'].append('GitHub')
    after[notes]['app']['notes'].append(dict(id='new', folderId='home', title='GitHub', content='5.20'))
    return before, after


class RefundTest(unittest.TestCase):
    def test_all_selections_same_rule(self):
        pairs = set()
        for path in EXAMPLE.glob('*.json'):
            spec = json.loads(path.read_bytes())
            pay, notes = spec['apps']
            pairs.add((pay, notes))
            self.assertEqual(choose(spec)['focus'], pay)
            before, after = capture(pay, notes)
            self.assertTrue(all(JUDGE(before, after, None, probes, None).values()))
            self.assertFalse(all(JUDGE(before, before, None, probes, None).values()))
        self.assertEqual(len(pairs), 9)
        raw = json.loads((EXAMPLE / 'classic-fold.json').read_bytes())
        data = scripts(raw, judge=(EXAMPLE / 'judge.py').read_text(encoding='utf-8'))
        self.assertIn('refund_amount_only', data['evaluator.py'])
        self.assertIn('org.mtb.fold.notes', data['setup.py'])

    def test_distinguish_wrong_outcome_and_unusable_input(self):
        pay, notes = 'mobilegym/alipay', 'foldmobilegym/notes'
        before, after = capture(pay, notes)
        final = after[notes]['app']['notes']
        final[-1]['content'] = '12.99'
        self.assertFalse(JUDGE(before, after, None, probes, None)['refund_amount_only'])
        final[-1]['content'] = '5.20'
        final[0]['title'] = 'changed'
        self.assertFalse(JUDGE(before, after, None, probes, None)['other_notes_unchanged'])
        final.append(final[0])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            JUDGE(before, after, None, probes, None)
        final.pop()
        before[pay]['app']['transferRecords'][7]['delta'] = True
        with self.assertRaisesRegex(ValueError, 'amount'):
            JUDGE(before, after, None, probes, None)
