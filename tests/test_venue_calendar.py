"""The email controls the venue, and the initial device state controls the date."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

from mtb.export import choose, scripts
from mtb.runtime.probes import check_mobilegym_snapshot

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/venue-calendar'
JUDGE = runpy.run_path(str(EXAMPLE / 'judge.py'))['judge']
BRIDGE = SimpleNamespace(check_mobilegym_snapshot=check_mobilegym_snapshot)
MAIL = 'digiworld/email'
CONTROL = 'mobilegym-plusplus/mail'
CALENDAR = 'mobilegym-plusplus/calendar'
QUERY = 'rows:emails:id,subject,unread,read,folder'
DAY = 86_400_000


def page(ref, **app):
    return dict(active=ref, registered=[ref], installed=[ref], app=app)


def fixture(venue='Main Stage', today=DAY * 21000):
    before = {MAIL: {QUERY: [
        dict(id=10025, folder='inbox', subject='Call for artists at the ' + venue, read=0, unread=1),
        dict(id=23, folder='inbox', subject='Other event', read=0, unread=1),
    ]}, CALENDAR: page('calendar', selectedDateTs=today, events=[
        dict(id='a', type='event', title='Meeting', allDay=False, startTs=today, endTs=today + 1000)])}
    after = deepcopy(before)
    after[MAIL][QUERY][0].update(read=1, unread=0)
    after[CALENDAR]['app']['events'].append(dict(
        id='b', type='event', title='Prepare portfolio', description=venue,
        allDay=True, startTs=today, endTs=today + DAY))
    return before, after


def grade(before, after):
    return JUDGE(before, after, '', BRIDGE, None)


class VenueCalendarTest(unittest.TestCase):
    def test_same_instruction_and_calendar(self):
        specs = []
        for stem in ('selection', 'plus-control'):
            selection = json.loads((EXAMPLE / (stem + '.json')).read_bytes())
            spec = choose(selection)
            self.assertEqual(spec['apps'][1]['id'], CALENDAR)
            self.assertEqual(spec['apps'][0]['id'], spec['focus'])
            self.assertEqual(set(scripts(selection, judge=(EXAMPLE / 'judge.py').read_text(encoding='utf-8'))),
                             {'setup.py', 'evaluator.py'})
            specs.append(spec)
        self.assertEqual(specs[0]['task'], specs[1]['task'])
        self.assertEqual(specs[0]['apps'][1], specs[1]['apps'][1])

    def test_time_and_place_come_from_the_baseline(self):
        before, after = fixture()
        self.assertFalse(all(grade(before, before).values()))
        self.assertTrue(all(grade(before, after).values()))
        for alternate, success in [fixture('South Hall'), fixture(today=float(DAY * 21800))]:
            self.assertFalse(all(grade(alternate, after).values()))
            self.assertTrue(all(grade(alternate, success).values()))

    def test_wrong_event_or_extra_changes_fail(self):
        for patch in (dict(description='Other place'), dict(type='birthday'), dict(allDay=False),
                      dict(title='Portfolio'), dict(startTs=21001 * DAY), dict(endTs=DAY * 21002)):
            with self.subTest(patch=patch):
                before, after = fixture()
                after[CALENDAR]['app']['events'][-1].update(patch)
                self.assertFalse(all(grade(before, after).values()))
        before, after = fixture()
        events = after[CALENDAR]['app']['events']
        events.append(dict(events[-1], id='c'))
        self.assertFalse(grade(before, after)['one_new_event'])
        events.pop()
        events.pop(0)
        self.assertFalse(grade(before, after)['existing_events_preserved'])

    def test_read_flags_and_bad_data(self):
        before, after = fixture()
        after[MAIL][QUERY][1].update(read=1, unread=0)
        self.assertFalse(grade(before, after)['other_messages_preserved'])
        after[MAIL] = before[MAIL]
        self.assertFalse(grade(before, after)['call_read'])
        for malformed in ({'read': 1, 'unread': 0}, {'read': 1}, {'id': 23}, {'subject': 'No venue'}):
            with self.subTest(change=malformed):
                before, after = fixture()
                before[MAIL][QUERY][0].update(malformed)
                with self.assertRaises(ValueError):
                    grade(before, after)
        before, after = fixture()
        after[CALENDAR]['app']['events'][-1]['id'] = 'a'
        with self.assertRaises(ValueError):
            grade(before, after)

    def test_missing_mail_is_invalid_even_if_an_event_was_added(self):
        before, after = fixture()
        messages = [dict(id=str(index), folder='inbox', subject='Unrelated',
                         isRead=False, **{'from': {'name': 'Alex'}}) for index in range(45)]
        for state in (before, after):
            del state[MAIL]
            state[CONTROL] = page('mail', mails=deepcopy(messages))
        with self.assertRaisesRegex(ValueError, 'Missing call for artists in default mailbox'):
            grade(before, after)
        # This synthetic fixture verifies the control is data-dependent, not hardwired to reject a source.
        for state in (before, after):
            state[CONTROL]['app']['mails'][0].update(
                {'from': {'name': 'Liam'}, 'subject': 'Call for artists at the Main Stage'})
        after[CONTROL]['app']['mails'][0]['isRead'] = True
        self.assertTrue(all(grade(before, after).values()))

    def test_context_and_initial_day_are_required(self):
        for day in (True, 0, DAY + 0.5, float('inf'), None):
            with self.subTest(day=day), self.assertRaises(ValueError):
                before, after = fixture()
                before[CALENDAR]['app']['selectedDateTs'] = day
                grade(before, after)
        before, after = fixture()
        before[CALENDAR]['app']['events'][0]['title'] = 'Prepare portfolio'
        with self.assertRaisesRegex(ValueError, 'pre-existing'):
            grade(before, after)
        before, after = fixture()
        after[CALENDAR]['active'] = 'clock'
        with self.assertRaisesRegex(ValueError, 'Wrong app'):
            grade(before, after)
