"""Positive, partial, negative and unusable baselines for the new cross-project note tasks."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

from mtb.catalog import ALIPAY, AMAZON, EXAMPLES, MAIL, PICKUP, records
from mtb.export import choose
from mtb.runtime.probes import check_mobilegym_snapshot
from mtb.runtime.rules import cart_counts

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / 'examples'
BRIDGE = SimpleNamespace(cart_counts=cart_counts, check_mobilegym_snapshot=check_mobilegym_snapshot)
NOTES = 'mobilegym-plusplus/notes'
INBOX = 'rows:emails:id,subject,unread,read,folder'


def page(ref, **state):
    return dict(active=ref, registered=[ref], installed=[ref], app=state)


def judge(folder, before, after):
    fn = runpy.run_path(str(EXAMPLES_DIR / folder / 'judge.py'))['judge']
    return all(fn(before, after, None, BRIDGE, None).values())


def note(key, title, body):
    return dict(id=key, folderId='home', title=title, content=body)


def price():
    before = {AMAZON: {'files/cart_data.json': [dict(productId=str(i), quantity=2 if not i else 1)
                                              for i in range(12)]},
              NOTES: page('notes', notes=[note('first', 'Plan', 'Keep it')])}
    after = deepcopy(before)
    after[NOTES]['app']['notes'].append(note('second', 'Sony WH-1000XM5', '399.99 USD'))
    return before, after


def day():
    before = {
        PICKUP: page('cainiao', packages=[dict(id='1', status='已取件', pickupCode='920123'),
                                           dict(id='2', status='待取件', pickupCode='001234')]),
        ALIPAY: page('alipay', transferRecords=[dict(id='abc', kind='refund', displayTitle='退款-GitHub学生认证指导',
                                                    delta=12.5)], billSearchHistory=[]),
        MAIL: {INBOX: [dict(id=10025, folder='inbox', subject='Call for artists at the Town Hall', read=0, unread=1),
                       dict(id=3, folder='inbox', subject='Other', read=0, unread=1)]},
        NOTES: page('notes', notes=[note('first', 'Plan', 'Keep it')]),
    }
    after = deepcopy(before)
    after[ALIPAY]['app']['billSearchHistory'].append('GitHub')
    after[MAIL][INBOX][0].update(read=1, unread=0)
    after[NOTES]['app']['notes'].append(note('second', 'Today', '001234 12.50 Town Hall'))
    return before, after


class CombinationExamples(unittest.TestCase):
    def test_price_gap_is_about_the_catalog(self):
        rows = [v for v in records().values() if v['driver']]
        self.assertEqual({r['source'] for r in rows if r['name'] == 'Amazon'}, {'AppSim'})
        self.assertFalse(any(r['name'] == '笔记' and r['source'] == 'AppSim' for r in rows))

    def test_price_and_currency(self):
        before, after = price()
        self.assertTrue(judge('price-watch', before, after))
        self.assertFalse(judge('price-watch', before, before))
        for content in ('399.99', '399.98 USD', '399.99 EUR'):
            after[NOTES]['app']['notes'][1]['content'] = content
            self.assertFalse(judge('price-watch', before, after))

    def test_cart_and_existing_note(self):
        before, after = price()
        after[AMAZON]['files/cart_data.json'][0]['quantity'] += 1
        self.assertFalse(judge('price-watch', before, after))
        before, after = price()
        after[NOTES]['app']['notes'][0]['title'] = 'Changed'
        self.assertFalse(judge('price-watch', before, after))

    def test_same_request_with_one_two_and_four_sources(self):
        setup = EXAMPLES_DIR / 'day-brief'
        control, mixed = (json.loads((setup / f'{name}.json').read_bytes())
                          for name in ('plus-control', 'two-source'))
        template = EXAMPLES['day-brief']
        self.assertEqual(control['task'], mixed['task'])
        self.assertEqual(mixed['task'], template['task'].format(value='Today'))
        self.assertEqual(set(mixed['apps']) ^ set(control['apps']), {MAIL, 'mobilegym-plusplus/mail'})
        for n, choice in [(1, control), (2, mixed), (4, {'example': 'day-brief'})]:
            self.assertEqual(len({records()[a['id']]['source'] for a in choose(choice)['apps']}), n)

    def test_values_from_current_baseline(self):
        before, after = day()
        self.assertTrue(judge('day-brief', before, after))
        self.assertFalse(judge('day-brief', before, before))
        for snapshot in (before, after):
            snapshot[PICKUP]['app']['packages'][1]['pickupCode'] = '000902'
            snapshot[ALIPAY]['app']['transferRecords'][0]['delta'] = 7
            snapshot[MAIL][INBOX][0]['subject'] = 'Call for artists at the Museum'
        self.assertFalse(judge('day-brief', before, after))
        after[NOTES]['app']['notes'][1]['content'] = '000902 7.00 Museum'
        self.assertTrue(judge('day-brief', before, after))

    def test_side_effects_and_partial_work(self):
        before, after = day()
        for key in (ALIPAY, MAIL, NOTES):
            self.assertFalse(judge('day-brief', before, {**after, key: before[key]}))
        after[MAIL][INBOX][1].update(read=1, unread=0)
        self.assertFalse(judge('day-brief', before, after))

    def test_missing_invitation_stops_before_scoring(self):
        before, _ = day()
        del before[MAIL]
        rows = [{'id': str(i), 'subject': 'Other', 'from': {'name': 'Other'}, 'folder': 'inbox',
                 'isRead': False} for i in range(45)]
        before['mobilegym-plusplus/mail'] = page('mail', mails=rows)
        with self.assertRaisesRegex(ValueError, 'Missing call for artists'):
            judge('day-brief', before, before)
