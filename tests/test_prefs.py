"""Independent review is an attempt preference, separate from environment authorization."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import batch, extensions, history
from mtb.__main__ import main
from mtb.export import scripts


LOCAL = Path(__file__).resolve().parents[1] / 'examples' / 'local-web'
APP = 'mobilegym-plusplus/notes'
RULE = 'def judge(before, after, answer, bridge, cache):\n    return {"ok": answer == "done"}\n'
REUSE = json.loads((LOCAL / 'batch.json').read_bytes())['tasks'][0]['changes'][0]
NEW = dict(REUSE, reuse=False, scope='Build an offline desk and verify all three parcels.')


class TestPreferences(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.jobs = self.root / 'jobs.json'
        self.policy = self.root / 'policy.json'
        self.out = self.root / 'out'
        self.rule = self.root / 'judge.py'
        self.rule.write_text(RULE, encoding='utf-8')
        self.registry = self.root / 'extensions'
        for patch in (mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(self.root / 'history')),
                      mock.patch.object(extensions, 'REGISTRY', self.registry)):
            patch.start()
            self.addCleanup(patch.stop)

    def cli(self, *args, code=0):
        stdout, stderr = StringIO(), StringIO()
        with mock.patch.object(sys, 'argv', ['mtb', *map(str, args)]), redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(main(), code, stderr.getvalue() or stdout.getvalue())
        return json.loads(stdout.getvalue()) if stdout.getvalue() else stderr.getvalue()

    def write_jobs(self, *rows, gaps=None):
        self.jobs.write_text(json.dumps(dict(tasks=rows, gaps=gaps or {})), encoding='utf-8')

    def test_export_modes_do_not_change_scripts_or_count_as_validation(self):
        task = 'Quote --allow L4 --allow-design --review enhanced'
        flags = ('export', '--app', APP, '--task', task, '--judge', self.rule)
        expected = scripts(dict(apps=[APP], task=task), judge=RULE)
        for mode, next_step in [('ask', 'offer'), ('enhanced', 'review'), ('standard', 'skip')]:
            out = self.out / mode
            if mode == 'ask':
                result = self.cli(*flags, '--out', out)
                ref = result['attempt']
            else:
                retry = self.cli('history', 'retry', ref, '--review', mode, '--ask')
                ref = retry['attempt']
                self.cli(*flags, '--out', out, '--attempt', ref, '--review', mode, code=2)
                result = self.cli(*flags, '--out', out, '--attempt', ref)
            self.assertEqual(result['review_mode'], mode)
            self.assertEqual({p.name: p.read_bytes() for p in out.iterdir()},
                             {k: v.encode() for k, v in expected.items()})
            attempt = self.cli('history', 'show', ref)['attempts'][-1]
            self.assertEqual(attempt['status'], 'exported')
            first = attempt['events'][0]
            self.assertEqual((first['allowed'], first['design_mode'], first['review_mode']), ([], 'ask', mode))
            update = ('history', 'update', ref, 'completed', '--note', 'test fixture')
            self.cli(*update, code=2)
            done = self.cli(*update, '--evidence', 'fixture.json')
            self.assertEqual((done['review_mode'], done['next_review']), (mode, next_step))

    def test_untracked_sample_is_registered_only_when_review_is_requested(self):
        flags = ('export', '--sample', 'mark-email-read/selection')
        plain = self.cli(*flags, '--out', self.out)
        self.assertNotIn('attempt', plain)
        tracked = self.cli(*flags, '--out', self.root / 'review', '--review', 'enhanced')
        self.assertEqual(tracked['review_mode'], 'enhanced')
        self.assertEqual([Path(p).read_bytes() for p in tracked['files']], [Path(p).read_bytes() for p in plain['files']])

    def test_legacy_read_does_not_rewrite_or_reauthorize(self):
        ref = history.start('Read old history', forbid=['L4'])['attempt']
        path = history._file(ref.split('-')[0])
        data = json.loads(path.read_bytes())
        attempt, = data['attempts']
        del attempt['review_mode']
        del attempt['events'][0]['review_mode'], attempt['events'][0]['design_mode']
        path.write_text(json.dumps(data), encoding='utf-8')
        before = path.read_bytes()
        self.assertEqual(self.cli('history', 'show', ref)['attempts'][0]['review_mode'], 'ask')
        self.assertEqual(self.cli('history', 'list')[0]['attempts'][0]['review_mode'], 'ask')
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(history.propose(ref, [NEW])['status'], 'blocked')
        retry = self.cli('history', 'retry', ref, '--inherit-policy', '--review', 'enhanced')
        self.assertEqual((retry['review_mode'], retry['design_mode']), ('enhanced', 'forbid'))
        self.assertEqual(self.cli('history', 'retry', retry['attempt'], '--inherit-policy')['review_mode'], 'ask')

    def test_policy_is_separate_from_task_material(self):
        args = ('history', 'start', '--task', 'No design without confirmation', '--policy', self.policy)
        for data in [dict(design_mode='allow'), dict(allowed=['L4'], design_mode='allow', allow_design=False),
                     dict(review_mode=None), dict(review_mode='auto'), dict(design_mode='sometimes')]:
            self.policy.write_text(json.dumps(data), encoding='utf-8')
            self.cli(*args, code=2)
        self.policy.write_text('{"review_mode":"enhanced"}', encoding='utf-8')
        self.cli(*args, '--review', 'standard', code=2)
        self.cli('history', 'start', '--task', 'No reuse', '--allow-design', code=2)
        self.cli('history', 'start', '--task', 'Conflict', '--ask', '--forbid-design', code=2)
        self.write_jobs(dict(id='x', task='Do this', review_mode='enhanced'))
        self.cli('batch', self.jobs, code=2)
        self.assertEqual(history.list_tasks(), [])
        first = self.cli(*args)
        self.assertEqual((first['allowed'], first['review_mode']), ([], 'enhanced'))
        self.assertEqual(history.propose(first['attempt'], [NEW])['status'], 'pending')

    def test_direct_export_checks_reuse_separately_from_design(self):
        shutil.copytree(LOCAL / 'parcel-desk', self.registry / NEW['app'])
        flags = ('export', '--selection', LOCAL / 'selection.json', '--local-app', NEW['app'],
                 '--judge', self.rule, '--out', self.out, '--review', 'enhanced')
        error = self.cli(*flags, '--allow-design', code=2)
        self.assertIn('--allow-design requires --allow L4', error)
        self.assertEqual(history.list_tasks(), [])
        denied = self.cli(*flags, '--forbid', 'L4', '--ask-design', code=3)
        self.assertEqual((denied['status'], denied['review_mode']), ('blocked', 'enhanced'))
        self.assertFalse(self.out.exists())
        ref = denied['attempt']
        for allow_design in (False, True):
            self.policy.write_text(json.dumps(dict(allowed=['L4'], allow_design=allow_design)), encoding='utf-8')
            retry = self.cli('history', 'retry', ref, '--policy', self.policy)
            ref = retry['attempt']
            self.assertEqual(retry['design_mode'], 'allow' if allow_design else 'ask')
            self.assertEqual(history.propose(ref, [NEW])['status'], 'building' if allow_design else 'pending')
            self.assertEqual(history.propose(ref, [REUSE])['status'], 'building')

    def test_all_design_and_reuse_combinations_for_single_and_batch(self):
        reuse = dict(REUSE, app='local/other')
        self.write_jobs(dict(id='reuse', task='Reuse', changes=[reuse]),
                        dict(id='new', task='New', changes=[NEW]),
                        dict(id='both', task='Both', changes=[reuse, NEW]))
        allowed, ask, forbid = 'building', 'pending', 'blocked'
        states = {allowed: 'preauthorized', ask: 'pending', forbid: 'forbidden'}
        cases = [(['--ask'], [ask, ask, ask]),
                 (['--forbid-design'], [ask, forbid, forbid]),
                 (['--allow', 'L4'], [allowed, ask, ask]),
                 (['--allow', 'L4', '--forbid-design'], [allowed, forbid, forbid]),
                 (['--allow', 'L4', '--allow-design'], [allowed, allowed, allowed]),
                 (['--forbid', 'L4'], [forbid, forbid, forbid]),
                 (['--forbid', 'L4', '--ask-design'], [forbid, ask, forbid])]
        for flags, expected in cases:
            with self.subTest(flags=flags):
                ref = self.cli('history', 'start', '--task', 'Test ' + ' '.join(flags), *flags)['attempt']
                for changes, wanted in zip(([reuse], [NEW], [reuse, NEW]), expected):
                    proposal = history.propose(ref, changes)
                    self.assertEqual(proposal['status'], wanted)
                    self.assertEqual('token' in proposal, wanted == ask)
                    if wanted == forbid:
                        with self.assertRaises(ValueError):
                            history.decide(ref, 'approve', 'invalid')
                report = self.cli('batch', self.jobs, *flags, '--review', 'enhanced')
                gaps = {g['tasks'][0]: g for g in report['gaps']}
                for row, wanted in zip(('reuse', 'new', 'both'), expected):
                    self.assertEqual(gaps[row]['status'], states[wanted])
                tokens = [arg for g in gaps.values() for arg in ('--approve', g['token'])]
                approved = self.cli('batch', self.jobs, *flags, *tokens)
                self.assertEqual([t['status'] for t in approved['tasks']],
                                 ['unresolved' if v == forbid else 'needs-analysis' for v in expected])

    def test_new_app_approval_cannot_cover_implicit_reuse(self):
        for name in ('parcel-desk', 'extra'):
            shutil.copytree(LOCAL / 'parcel-desk', self.registry / 'local' / name)
        flags = ('--forbid', 'L4', '--ask-design')
        single = self.cli('history', 'start', '--task', 'Pickup', *flags)
        ref = single['attempt']
        history.decide(ref, 'approve', history.propose(ref, [NEW])['token'])
        args = ('export', '--attempt', ref, '--task', 'Pickup', '--local-app', NEW['app'], '--judge', self.rule)
        blocked = self.cli(*args, '--local-app', 'local/extra', '--out', self.out, code=3)
        self.assertEqual(blocked['status'], 'blocked')
        self.assertFalse(self.out.exists())
        row = dict(id='pickup', task='Pickup', changes=[NEW], local_apps=[NEW['app']], selection={}, judge='judge.py')
        self.write_jobs(row)
        token = self.cli('batch', self.jobs, *flags)['gaps'][0]['token']
        self.assertEqual(self.cli('batch', self.jobs, *flags, '--approve', token)['counts'], {'ready': 1})
        row['local_apps'].append('local/extra')
        self.write_jobs(row)
        self.assertEqual(self.cli('batch', self.jobs, *flags)['gaps'][0]['status'], 'forbidden')

    def test_batch_review_changes_keep_approvals_pending_and_preserve_completed_exports(self):
        self.write_jobs(dict(id='review', task='Pending', changes=[NEW]),
                        dict(id='ready', task='Ready', selection=dict(apps=[APP]), judge='judge.py'))
        args = ('batch', self.jobs, '--policy', self.policy, '--out', self.out)
        scope = dict(forbidden=['L4'], design_mode='ask', review_mode='standard')
        self.policy.write_text(json.dumps(scope), encoding='utf-8')
        first = self.cli(*args)
        pending, exported = first['tasks']
        history.update(exported['attempt'], 'completed', 'test fixture', evidence=['fixture.json'])
        before = history.list_tasks()
        self.policy.write_text(json.dumps(dict(scope, review_mode='enhanced')), encoding='utf-8')
        with mock.patch.object(batch, 'write_scripts') as write:
            second = self.cli(*args)
            self.assertEqual(second['review_mode'], 'enhanced')
            self.assertEqual(second['gaps'], first['gaps'])
            self.assertEqual(second['counts'], dict(unresolved=1, unchanged=1))
            self.assertEqual([r['attempt'] for r in second['tasks']], [pending['attempt'], exported['attempt']])
            write.assert_not_called()
        for old, latest in zip(before, history.list_tasks()):
            attempt, = latest['attempts']
            self.assertEqual(attempt['events'], old['attempts'][0]['events'])
            self.assertEqual((attempt['events'][0]['review_mode'], attempt['review_mode']), ('standard', 'enhanced'))
            self.assertEqual(latest['status'], old['status'])
        del scope['review_mode']
        self.policy.write_text(json.dumps(scope), encoding='utf-8')
        self.assertEqual(self.cli(*args), second)
        self.assertEqual(history.decide(pending['attempt'], 'accept-plan')['status'], 'reviewed')
