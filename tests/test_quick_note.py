"""Synthetic counterexamples for configurable notes. No device state or real inbox data."""
from copy import deepcopy
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

from mtb.catalog import BILLS, EXAMPLES, MAIL, MUSIC, NETEASE, NOTES, PICKUP, records
from mtb.export import choose
from mtb.runtime.probes import check_mobilegym_snapshot

JUDGE = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'mtb/templates/rules/quick-note.py'))['judge']
EMAILS = 'rows:emails:id,subject,unread,read,folder'


def web(key, **state):
    ref = key.split('/')[1]
    return dict(active=ref, installed=[ref], registered=[ref], app=state)


class QuickNoteTest(unittest.TestCase):
    def setUp(self):
        self.before = {
            NOTES: web(NOTES, notes=[dict(id='a', title='Prior', content='Keep', folderId='1')]),
            BILLS: web(BILLS, transferRecords=[
                dict(id='b', displayTitle='退款-GitHub学生认证指导', kind='refund', delta=11.5)
            ], billSearchHistory=[]),
            PICKUP: web(PICKUP, packages=[dict(id='x', status='已取件', pickupCode='000011'),
                                         dict(id='y', status='待取件', pickupCode='001234')]),
            MAIL: {EMAILS: [dict(id=10025, folder='inbox', subject='Call for artists at the gallery', read=0, unread=1),
                            dict(id=71, folder='inbox', subject='News', read=0, unread=1)]}
        }
        self.after = deepcopy(self.before)
        self.after[BILLS]['app']['billSearchHistory'].append('GitHub')
        self.after[MAIL][EMAILS][0].update(read=1, unread=0)
        self.after[NOTES]['app']['notes'].append(
            dict(id='new', folderId='1', title='Friday', content='001234 11.50 gallery'))

    def grade(self, key='day-brief'):
        plan = choose({'example': key, 'parameter': 'Friday'})
        before, after = [{a['id']: snap[a['id']] for a in plan['apps']} for snap in (self.before, self.after)]
        bridge = SimpleNamespace(SPEC=plan, check_mobilegym_snapshot=check_mobilegym_snapshot)
        return all(JUDGE(before, after, None, bridge, None).values())

    def test_derived_values(self):
        self.assertTrue(self.grade())
        for snapshot in (self.before, self.after):
            snapshot[PICKUP]['app']['packages'][1]['pickupCode'] = '054321'
            snapshot[BILLS]['app']['transferRecords'][0]['delta'] = 27.25
            snapshot[MAIL][EMAILS][0]['subject'] = 'Call for artists at the library'
        self.assertFalse(self.grade())
        self.after[NOTES]['app']['notes'][-1]['content'] = '054321 27.25 library'
        self.assertTrue(self.grade())

    def test_wrong_or_partial_actions(self):
        for change in [
            lambda a: a[MAIL][EMAILS][0].update(read=0, unread=1),
            lambda a: a[MAIL][EMAILS][1].update(read=1, unread=0),
            lambda a: a[BILLS]['app']['billSearchHistory'].clear(),
            lambda a: a[BILLS]['app']['transferRecords'][0].update(delta=7),
            lambda a: a[PICKUP]['app']['packages'].pop(),
            lambda a: a[NOTES]['app']['notes'].pop(0),
            lambda a: a[NOTES]['app']['notes'][1].update(trashedAt=1),
            lambda a: a[NOTES]['app']['notes'][1].update(images=['x']),
            lambda a: a[NOTES]['app']['notes'][1].update(title='Other'),
            lambda a: a[NOTES]['app']['notes'][1].update(content='001234 11.50'),
        ]:
            with self.subTest(change=change):
                saved = deepcopy(self.after)
                change(self.after)
                self.assertFalse(self.grade())
                self.after = saved

    def test_bad_seed_is_invalid(self):
        for change in [
            lambda a: a[MAIL][EMAILS][0].update(read=1, unread=0),
            lambda a: a[PICKUP]['app']['packages'].clear(),
            lambda a: a[BILLS]['app']['transferRecords'][0].update(delta=-1),
            lambda a: a[NOTES]['app']['notes'][0].update(title='Friday'),
        ]:
            with self.subTest(change=change):
                saved = deepcopy(self.before)
                change(self.before)
                with self.assertRaises(ValueError):
                    self.grade()
                self.before = saved

    def test_two_source_variants(self):
        for key, body in [('pickup-log', '001234'), ('refund-log', '11.50')]:
            self.after[NOTES]['app']['notes'][1].update(content=body)
            self.assertTrue(self.grade(key))
            self.after[NOTES]['app']['notes'][1].update(content=body + '0')
            self.assertFalse(self.grade(key))

    def test_cross_source_ratio_and_required_setup(self):
        counts = {key: len({records()[a]['source'] for a in row['apps']}) for key, row in EXAMPLES.items()}
        self.assertGreater(sum(n > 1 for n in counts.values()), len(counts) / 2)
        self.assertEqual((counts['day-brief'], counts['music-mirror']), (4, 3))
        for key, app in [('day-brief', MAIL), ('music-mirror', MUSIC)]:
            with self.assertRaises(ValueError):
                choose({'example': key, 'restore': {app: False}})
            plans = {p['id']: p for p in choose({'example': key})['apps']}
            self.assertTrue(plans[app]['restore'])
            self.assertEqual(plans[MAIL]['observe'] if key == 'day-brief' else plans[NETEASE]['observe'],
                             [EMAILS] if key == 'day-brief' else ['files/playlists.json'])
