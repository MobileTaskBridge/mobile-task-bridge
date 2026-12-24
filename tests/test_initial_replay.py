"""Controlled replays for changed task parameters. No device state is used."""
from copy import deepcopy
import json
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from mtb.catalog import ROOT
from mtb.export import write_pair
from mtb.initializer import read_initializer

HERE = ROOT.parent / 'examples' / 'initial-state'
CAL, MAIL, NOTES, SMS = ['mobilegym-plusplus/' + name for name in ('calendar', 'mail', 'notes', 'sms')]


class InitialReplayTests(unittest.TestCase):
    def export(self, inputs, selection='selection.json', judge='judge.py'):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        write_pair(json.loads((HERE / selection).read_bytes()), self.out, initializer=inputs,
                   judge=(HERE / judge).read_text(encoding='utf-8'))
        setup = run_path(str(self.out / 'setup.py'))
        before, after, scope = {}, {}, {}
        exec(setup['TEMPLATES']['initializer'], scope)
        ctx = SimpleNamespace(seed=lambda fields, store='app': {store: fields})
        for plan in setup['SPEC']['apps']:
            ref, key = plan['ref'], plan['id']
            provider = dict(conversations=[], messagesByConversationId={})
            expected = scope['initialize'](key, dict(provider=provider), ctx)
            snapshot = dict(app={}, installed=[ref], registered=[ref], active=ref, epoch='test')
            snapshot.update(expected)
            after[key] = deepcopy(snapshot)
            proof = dict(sha256=plan['initializer']['sha256'], expected=deepcopy(expected))
            before[key] = dict(snapshot, _mtb_seed=proof)
        self.evidence = dict(id=setup['EXPORT_ID'], before=before, after=after)
        return after

    def check(self, expected):
        (self.out / 'state.json').write_text(json.dumps(self.evidence), encoding='utf-8')
        result = subprocess.run([sys.executable, '-I', '-B', 'evaluator.py', '--replay', 'state.json'],
                                cwd=self.out, capture_output=True, timeout=20)
        verdict = json.loads(result.stdout)
        self.assertEqual(verdict['status'], expected, verdict)
        self.assertEqual(result.returncode, {'pass': 0, 'fail': 1, 'invalid': 2}[expected])
        self.assertEqual(verdict['score'], {'pass': 1, 'fail': 0, 'invalid': None}[expected])

    def test_receipt_amount_follows_both_inputs(self):
        inputs = read_initializer(HERE / 'initializer.py').replace('28.45 USD', '97.06 USD')
        after = self.export(inputs)
        after[MAIL]['app']['mails'][0]['isRead'] = True
        after[SMS]['provider']['conversations'][0]['isUnread'] = False
        note = dict(id='new', title='Receipt', content='28.45 USD')
        after[NOTES]['app']['notes'].append(note)
        self.check('fail')
        note['content'] = '97.06 USD'
        self.check('pass')
        after[SMS]['provider']['conversations'][1]['isUnread'] = False
        self.check('fail')
        after[SMS]['provider']['conversations'][1]['isUnread'] = True
        self.evidence['before'][MAIL]['app']['mails'][0]['isRead'] = True
        self.check('invalid')

    def test_calendar_uses_account_even_after_reordering(self):
        inputs = read_initializer(HERE / 'classes-initializer.py').replace('Physics', '物理实验')
        inputs = inputs.replace('events=[', 'events=list(reversed([').replace('    ]))\n', '    ]))))\n')
        after = self.export(inputs, 'classes-selection.json', 'classes.py')
        todos = after[NOTES]['app']['todos']
        todos.extend([dict(id='a', text='Art', completed=False),
                      dict(id='b', text='Staff', completed=False)])
        self.check('fail')
        todos[-1]['text'] = '物理实验'
        self.check('pass')
        todos[-1]['completed'] = True
        self.check('fail')
        after[NOTES]['epoch'] = 'restarted'
        self.check('invalid')
