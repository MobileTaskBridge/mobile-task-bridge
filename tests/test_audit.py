"""Evaluator review is separate from task approval, delivery and device validation."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import audit, history, server
from mtb.__main__ import main

APP = 'maigym/sonora_music'
RULE = """def judge(before, after, answer, bridge, cache):
    return {'right_title': after['maigym/sonora_music']['title'] == 'Evening',
            'answer': answer == 'Done'}
"""


class TestReview(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        context = mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(self.folder / 'history'))
        context.start()
        self.addCleanup(context.stop)
        self.rule = self.folder / 'judge.py'
        self.rule.write_text(RULE, encoding='utf-8')
        self.plan = self.folder / 'plan.json'
        self.cases = self.folder / 'cases.json'
        self.scenarios = [
            dict(id='created', expected='pass', scenario='New title matches'),
            dict(id='nothing', expected='fail', scenario='No change'),
            dict(id='typo', expected='fail', scenario='Title differs by one character'),
            dict(id='gap', expected='invalid', scenario='State did not load')]
        self.rows = [
            dict(id='created', evidence='good.json', answer='Done'),
            dict(id='nothing', evidence='none.json', answer='Done', failed_check='right_title'),
            dict(id='typo', evidence='good.json', answer='Done', failed_check='right_title',
                 edits=[dict(path=['after', APP, 'title'], value='Evning')]),
            dict(id='gap', evidence='good.json', answer='Done',
                 edits=[dict(path=['after', APP, 'title'], remove=True)])]
        self.save_specs()

    def save_specs(self):
        self.plan.write_text(json.dumps(dict(requirements=['Correct title'], questions=[], cases=self.scenarios)))
        self.cases.write_text(json.dumps(self.rows))

    def cli(self, *args, error=False):
        output, err = StringIO(), StringIO()
        with mock.patch.object(sys, 'argv', ['mtb', *map(str, args)]), redirect_stdout(output), redirect_stderr(err):
            self.assertEqual(main(), 2 if error else 0, err.getvalue() or output.getvalue())
        return err.getvalue() if error else json.loads(output.getvalue())

    def build(self, mode='enhanced', complete=True):
        task = 'Create Evening'
        ref = self.cli('history', 'start', '--task', task, '--new', '--review', mode, '--ask')['attempt']
        self.cli('history', 'instance', ref, '--params', '{"count":1}')
        target = self.folder / ref
        self.cli('export', '--task', task, '--app', APP, '--judge', self.rule, '--out', target, '--attempt', ref)
        export_id = re.search("EXPORT_ID = '(.+)'", (target / 'evaluator.py').read_text(encoding='utf-8'))[1]
        for name, title in [('good', 'Evening'), ('none', 'Morning')]:
            data = dict(id=export_id, before={APP: dict(epoch='one', title='Morning')},
                        after={APP: dict(epoch='one', title=title)})
            (self.folder / (name + '.json')).write_text(json.dumps(data))
        if complete:
            history.update(ref, 'completed', 'test only', evidence=['private-file'])
        return ref

    def freeze(self, ref, *extra, error=False, independent=True):
        return self.cli('audit', 'plan', ref, '--independent' if independent else '--self-check',
                        '--reviewer', 'private-reviewer', '--plan', self.plan, *extra, error=error)

    def replay(self, ref, plan, error=False):
        return self.cli('audit', 'run', ref, '--plan-id', plan['plan_id'], '--cases', self.cases, error=error)

    def finish(self, ref, result, verdict='passed', error=False):
        return self.cli('audit', 'finish', ref, '--run-id', result['run_id'], '--verdict', verdict,
                        '--note', 'private-observations', error=error)

    def test_cost_and_consent_are_independent_of_environment_authorization(self):
        standard = self.build('standard')
        ask = self.build('ask')
        auto = self.build()
        pending = self.build(complete=False)
        with mock.patch.object(audit, '_replay', side_effect=AssertionError()):
            result = self.cli('audit', 'queue', standard, ask, auto, pending)
            self.assertEqual([r['next'] for r in result], ['skip', 'offer', 'review', 'wait_for_basic'])
            for ref in (standard, ask, pending):
                self.freeze(ref, error=True)
                self.assertFalse(audit._path(ref).exists())
            self.cli('audit', 'brief', pending, error=True)
            self.cli('audit', 'stop', ask, '--reason', 'declined', '--note', 'No extra cost')
            self.assertEqual(self.cli('audit', 'queue', ask)[0]['next'], 'done')
            self.freeze(ask, error=True)
            self.assertEqual(self.freeze(ask, '--requested')['status'], 'planned')
            self.cli('audit', 'stop', ask, '--reason', 'unavailable', '--note', 'No fresh context')
            self.assertEqual(self.cli('audit', 'show', ask)['summary']['status'], 'unavailable')
            self.assertEqual(self.freeze(standard, '--requested')['mode'], 'standard')
        for item in history.list_tasks():
            self.assertEqual(item['attempts'][0]['events'][0]['allowed'], [])

    def test_offer_once_is_neither_consent_nor_decline(self):
        ask = self.build('ask')
        self.cli('audit', 'offered', self.build('standard'), error=True)
        self.cli('audit', 'offered', self.build('enhanced'), error=True)
        self.cli('audit', 'offered', self.build('ask', complete=False), error=True)
        self.cli('audit', 'offered', ask)
        self.cli('audit', 'offered', ask, error=True)
        self.freeze(ask, error=True)
        row = self.cli('audit', 'queue', ask)[0]
        self.assertEqual((row['basic'], row['status'], row['next']), ('completed', 'offered', 'wait_for_reply'))
        self.assertEqual(self.freeze(ask, '--requested')['status'], 'planned')
        other = self.build('ask')
        self.cli('audit', 'offered', other)
        self.cli('audit', 'stop', other, '--reason', 'declined', '--note', 'No')
        self.assertEqual(self.cli('audit', 'queue', other)[0]['status'], 'declined')

    def test_changed_preference_blocks_open_plan(self):
        ref = self.build()
        plan = self.freeze(ref)
        with mock.patch.object(history, 'review_mode', return_value='standard'):
            self.assertEqual(self.cli('audit', 'queue', ref)[0]['next'], 'check_preference')
            self.replay(ref, plan, error=True)
            self.cli('audit', 'stop', ref, '--reason', 'declined', '--note', 'Basic only')

    def test_exact_version_replay_and_privacy(self):
        ref = self.build()
        brief = self.cli('audit', 'brief', ref)
        self.assertEqual(brief, dict(attempt=ref, task='Create Evening', params={'count': 1}, approved_revision=None))
        before = history.list_tasks()
        original = (self.folder / 'good.json').read_bytes()
        plan = self.freeze(ref)
        self.freeze(ref, error=True)
        self.replay(ref, {'plan_id': 'stale'}, error=True)
        self.plan.write_text('{}')
        shutil.rmtree(self.folder / ref)
        self.rule.unlink()
        run = self.replay(ref, plan)
        self.assertEqual(run['mismatches'], 0)
        self.assertEqual([c['actual'] for c in run['results']], ['pass', 'fail', 'fail', 'invalid'])
        self.assertEqual((self.folder / 'good.json').read_bytes(), original)
        self.replay(ref, plan, error=True)
        self.finish(ref, dict(run_id='wrong'), error=True)
        self.assertEqual(self.finish(ref, run)['status'], 'passed')
        self.assertEqual(before, history.list_tasks())
        summary = self.cli('audit', 'show', ref)['summary']
        self.assertEqual((summary['status'], summary['cases'], summary['event']), ('passed', 4, 3))
        payload = json.dumps(server.history_index())
        for key in ('private-reviewer', 'private-observations', 'good.json', 'right_title', 'Wrong title'):
            self.assertNotIn(key, payload)
        self.assertNotIn('Morning', audit._path(ref).read_text())
        self.assertIn('passed', payload)
        newer = self.cli('history', 'retry', ref, '--inherit-policy')['attempt']
        self.assertEqual(self.cli('audit', 'queue', newer)[0]['status'], 'unreviewed')
        self.assertEqual(self.cli('audit', 'show', ref)['summary'], summary)

    def test_mismatches_skip_and_self_review_never_become_independent_pass(self):
        ref = self.build()
        plan = self.freeze(ref)
        self.rows[2]['failed_check'] = 'answer'
        self.rows[-1] = dict(id='gap', skipped='no matching field')
        self.save_specs()
        run = self.replay(ref, plan)
        self.assertEqual((run['mismatches'], run['skipped']), (1, 1))
        self.finish(ref, run, error=True)
        self.assertEqual(self.finish(ref, run, 'insufficient')['status'], 'insufficient')
        self.freeze(ref, error=True)
        other = self.build()
        self.freeze(other, independent=False, error=True)
        self.assertFalse(audit._path(other).exists())
        plan = self.freeze(other, '--requested', independent=False)
        self.rows[2]['failed_check'] = 'right_title'
        self.rows[-1] = dict(id='gap', evidence='good.json', edits=[dict(path=['after', APP, 'epoch'], value='two')])
        self.save_specs()
        run = self.replay(other, plan)
        self.assertEqual(self.finish(other, run)['status'], 'self_checked')
        self.assertFalse(self.cli('audit', 'show', other)['events'][-1]['independent'])

    def test_incorrect_accept_and_incorrect_reject_block_approval(self):
        for rule in ('True', 'False'):
            self.rule.write_text(RULE.replace("after['maigym/sonora_music']['title'] == 'Evening'", rule))
            ref = self.build()
            plan = self.freeze(ref)
            run = self.replay(ref, plan)
            self.assertGreater(run['mismatches'], 0)
            self.finish(ref, run, error=True)
            self.finish(ref, run, 'needs_fix')
            self.assertEqual(self.cli('audit', 'queue', ref)[0]['status'], 'needs_fix')

    def test_no_unplanned_cases_tampering_or_bad_bindings(self):
        ref = self.build()
        plan = self.freeze(ref)
        data = json.loads((self.folder / 'good.json').read_bytes())
        data['id'] = 'another-task'
        (self.folder / 'bad.json').write_text(json.dumps(data))
        for change in (dict(id='other'), dict(evidence='bad.json'), dict(evidence='../private.json'),
                       dict(expected='fail'), dict(edits=[dict(path=['id'], value='another-task')]),
                       dict(edits=[dict(path=['after', APP, 'typo'], value=True)]),
                       dict(edits=[dict(path=['after', APP, 'title'], value='Evening')])):
            trial = [dict(self.rows[0], **change), *self.rows[1:]]
            self.cases.write_text(json.dumps(trial))
            self.replay(ref, plan, error=True)
        self.assertEqual(self.cli('audit', 'queue', ref)[0]['status'], 'planned')
        path = audit._path(ref)
        blob = path.read_bytes()
        path.write_bytes(blob.replace(b'planned', b'passed'))
        self.assertEqual(self.cli('audit', 'queue', ref)[0]['status'], 'damaged')
        self.cli('audit', 'show', ref, error=True)
        path.write_bytes(blob)
        archive = history.directory() / 'artifacts' / ref / plan['version']['artifact']
        (archive / 'evaluator.py').write_bytes(b'bad')
        self.assertEqual(self.cli('audit', 'queue', ref)[0]['status'], 'damaged')
        self.replay(ref, plan, error=True)
