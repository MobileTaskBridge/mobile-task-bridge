"""Authoring decisions are isolated from both the catalog and the portable scripts."""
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
from mtb.catalog import records

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
DEMO = EXAMPLES / 'initial-state'
VOICE = EXAMPLES / 'review-voicemail.json'


class TestHistory(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.store = self.folder / 'history'
        self.registry = self.folder / 'extensions'
        self.out = self.folder / 'task'
        for context in (mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(self.store)),
                        mock.patch.object(extensions, 'REGISTRY', self.registry)):
            context.start()
            self.addCleanup(context.stop)
        self.receipt = ('export', '--selection', DEMO / 'selection.json', '--initializer',
                        DEMO / 'initializer.py', '--judge', DEMO / 'judge.py', '--out', self.out)

    def cli(self, *args, code=0):
        output, errors = StringIO(), StringIO()
        with mock.patch.object(sys, 'argv', ['mtb', *map(str, args)]), redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(main(), code, errors.getvalue() or output.getvalue())
        return json.loads(output.getvalue()) if output.getvalue() else errors.getvalue()

    def test_no_export_still_records_alternatives_and_final_decline(self):
        ref = self.cli('history', 'start', '--task', '听留言')['attempt']
        offer = self.cli('history', 'propose', ref, '--proposal', VOICE)
        self.assertEqual(offer['proposed'], ['L1', 'L4'])
        self.cli('history', 'decide', ref, 'alternatives', '--note', 'Try a smaller design')
        self.cli('history', 'decide', ref, 'approve', '--token', offer['token'], code=2)
        revised = self.cli('history', 'propose', ref, '--proposal', VOICE, '--note', 'Still needs L4')
        self.assertNotEqual(revised['token'], offer['token'])
        self.cli('history', 'decide', ref, 'approve', '--token', offer['token'], code=2)
        self.cli('history', 'decide', ref, 'decline', '--note', 'Cost')
        task, = self.cli('history', 'list')
        self.assertEqual(task['task'], '听留言')
        self.assertEqual(task['status'], 'declined')
        events = task['attempts'][0]['events']
        self.assertEqual([e['action'] for e in events], ['start', 'propose', 'alternatives', 'propose', 'decline'])
        self.assertFalse(any('actual' in e or 'files' in e for e in events))
        self.assertFalse(self.out.exists())
        retry = self.cli('history', 'retry', task['id'], '--allow', 'L1')
        self.assertNotEqual(retry['attempt'], ref)
        self.assertEqual(len(self.cli('history', 'show', task['id'])['attempts']), 2)
        self.cli('history', 'update', ref, 'declined', '--note', 'late edit', code=2)

    def test_approval_matches_attempt_task_and_actual_apps(self):
        pending = self.cli(*self.receipt, code=3)
        self.assertEqual(pending['status'], 'pending')
        self.assertEqual(pending['proposed'], ['L1'])
        self.assertFalse(self.out.exists())
        ref = pending['attempt']
        self.cli(*self.receipt, '--attempt', ref, '--allow', 'L1', code=2)
        self.cli('history', 'decide', ref, 'approve', code=2)
        changes = json.loads((DEMO / 'batch.json').read_bytes())['tasks'][1]['changes']
        wrong = history.propose(ref, changes[:1])
        history.decide(ref, 'approve', wrong['token'])
        missing = self.cli(*self.receipt, '--attempt', ref, code=3)
        self.assertEqual(len(missing['missing']), 2)
        review = history.propose(ref, changes)
        history.decide(ref, 'approve', review['token'])
        self.cli('export', '--attempt', ref, '--task', 'changed', '--app', 'mobilegym-plusplus/notes',
                 '--out', self.out, code=2)
        self.cli(*self.receipt, '--attempt', ref)
        self.assertEqual(sorted(f.name for f in self.out.iterdir()), ['evaluator.py', 'setup.py'])
        self.cli('history', 'update', ref, 'completed', '--note', 'no proof', code=2)
        self.cli('history', 'update', ref, 'validating', '--note', 'testing')
        self.cli('history', 'update', ref, 'completed', '--note', 'success, failure, reset and replay',
                 '--evidence', 'report.json')
        task, = history.list_tasks()
        self.assertEqual(task['status'], 'completed')
        export = next(e for e in task['attempts'][0]['events'] if e['action'] == 'export')
        self.assertEqual(export['actual'], ['L1'])
        self.assertEqual(len(export['files']), 2)
        self.assertTrue(any(r.startswith('initializer@') for r in export['resources']))
        self.assertNotIn('Willow Cafe', json.dumps(task))

    def test_local_design_separate_from_reuse(self):
        changes = json.loads(VOICE.read_bytes())
        for flags, expected in [
                ({'allow': ['L1', 'L4']}, 'pending'),
                ({'allow': ['L1', 'L4'], 'allow_design': True}, 'building'),
                ({'forbid': ['L4']}, 'blocked')]:
            ref = history.start('Design', **flags)['attempt']
            self.assertEqual(history.propose(ref, changes)['status'], expected)
        with self.assertRaises(ValueError):
            history.decide(ref, 'approve', 'unused')
        with self.assertRaises(ValueError):
            history.policy(allow=['L1'], forbid=['L1'])
        with self.assertRaises(ValueError):
            history.policy(allow_design=True)
        for key in ('design', 'reuse', 'problem', 'impact', 'size', 'scope'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                history.check_changes([{k: v for k, v in changes[0].items() if k != key}])

    def test_skip_and_refusal_are_distinct_and_no_evidence_is_required_to_stop(self):
        result = self.cli('batch', DEMO / 'batch.json', '--on-unresolved', 'skip', '--out', self.out)
        self.assertEqual(result['counts'], {'skipped': 2})
        self.assertFalse(self.out.exists())
        self.assertEqual([r['status'] for r in history.list_tasks()], ['skipped', 'skipped'])
        result = self.cli('batch', DEMO / 'batch.json', '--on-unresolved', 'ask')
        self.assertEqual(len(result['review']), 1)
        ref = result['tasks'][0]['attempt']
        history.decide(ref, 'reject')
        self.assertEqual(history.read(ref.split('-')[0])['status'], 'analyzing')
        history.update(ref, 'deferred', 'awaiting a new source')
        self.assertEqual(history.read(ref.split('-')[0])['status'], 'deferred')
        with self.assertRaises(ValueError):
            history.update(ref, 'completed', 'not run')

    def test_local_app_batch_and_direct_export_are_gated(self):
        folder = EXAMPLES / 'local-web'
        shutil.copytree(folder / 'parcel-desk', self.registry / 'local/parcel-desk')
        path = folder / 'batch.json'
        waiting = batch.review_batch(path)
        self.assertEqual(waiting['counts'], {'unresolved': 1})
        token = waiting['gaps'][0]['token']
        self.assertEqual(batch.review_batch(path, approve=[token], forbid=['L4'])['counts'], {'unresolved': 1})
        self.assertEqual(batch.review_batch(path, approve=[token])['counts'], {'ready': 1})
        result = self.cli('export', '--selection', folder / 'selection.json',
                          '--local-app', 'local/parcel-desk', '--out', self.out, code=3)
        self.assertEqual(result['proposed'], ['L4'])
        self.assertFalse(self.out.exists())

    def test_approval_expires_with_initializer_body_not_just_filename(self):
        folder = self.folder / 'example'
        shutil.copytree(DEMO, folder)
        path = folder / 'batch.json'
        report = batch.review_batch(path)
        token = next(g['token'] for g in report['gaps'] if g['tasks'] == ['receipt'])
        self.assertEqual(batch.review_batch(path, approve=[token])['counts'], {'ready': 1, 'unresolved': 1})
        with (folder / 'initializer.py').open('a') as file:
            file.write('\n# changed\n')
        with self.assertRaisesRegex(ValueError, 'stale'):
            batch.review_batch(path, approve=[token], out=self.out)
        self.assertFalse(self.out.exists())

    def test_unregistered_proposals_are_recorded_before_any_code(self):
        changes = json.loads(VOICE.read_bytes())
        path = self.folder / 'batch.json'
        path.write_text(json.dumps({'tasks': [{'id': 'voice', 'task': 'Voicemail', 'changes': changes}]}))
        result = self.cli('batch', path, '--allow', 'L1', '--allow', 'L4')
        self.assertEqual(result['counts'], {'unresolved': 1})
        self.assertEqual(history.list_tasks()[0]['status'], 'pending')
        result = self.cli('batch', path, '--allow', 'L1', '--allow', 'L4', '--allow-design')
        self.assertEqual(result['counts'], {'needs-analysis': 1})
        self.assertFalse(self.out.exists())

    def test_transitive_app_changes_require_every_level(self):
        app = 'maigym/sonora_music'
        for name, level, requires in [('first', 'L2', []), ('second', 'L3', ['first'])]:
            root = self.registry / app / name
            root.mkdir(parents=True)
            data = dict(level=level, base=records()[app]['fingerprint'], summary=name,
                        capabilities=[name], requires=requires)
            (root / 'manifest.json').write_text(json.dumps(data))
            (root / 'changes.json').write_text(json.dumps([dict(path='index.html', before=name, after='updated')]))
        args = ('export', '--app', app, '--extension', app + '/second', '--out', self.out)
        result = self.cli(*args, '--allow', 'L3', code=3)
        self.assertEqual(result['missing'], [{'level': 'L2', 'app': app}])
        self.cli(*args, '--allow', 'L2', '--allow', 'L3')
        self.assertEqual(history.list_tasks()[0]['attempts'][0]['events'][-1]['action'], 'draft')

    def test_partial_work_and_drafts(self):
        ref = history.start('Draft')['attempt']
        history.update(ref, 'failed', 'incomplete patch', resources=['demo/changes.json'], actual=['L3'])
        event = history.list_tasks()[0]['attempts'][0]['events'][-1]
        self.assertEqual(event['actual'], ['L3'])
        self.assertNotIn('files', event)
        with self.assertRaises(ValueError):
            history.read('../etc')
        self.cli('export', '--task', 'invalid app', '--app', 'bogus', '--out', self.out, code=2)
        self.assertEqual(history.list_tasks()[0]['status'], 'failed')

    def test_draft_inspection_can_be_followed_by_a_proposal_and_final_pair(self):
        row = json.loads((DEMO / 'batch.json').read_bytes())['tasks'][1]
        ref = history.start(row['task'], allow=['L1'])['attempt']
        self.cli('export', '--selection', DEMO / 'selection.json', '--attempt', ref,
                 '--out', self.folder / 'draft')
        with self.assertRaises(ValueError):
            history.update(ref, 'completed', 'only a draft', evidence=['a'])
        self.cli(*self.receipt, '--attempt', ref, code=3)
        result = history.propose(ref, row['changes'])
        self.assertEqual(result['status'], 'building')
        self.cli(*self.receipt, '--attempt', ref)
        events = history.list_tasks()[0]['attempts'][0]['events']
        self.assertEqual([e['action'] for e in events], ['start', 'draft', 'review', 'propose', 'export'])

    def test_accept_plan_does_not_allow_implementation(self):
        result = self.cli('batch', DEMO / 'batch.json')
        ref = result['tasks'][1]['attempt']
        step = self.cli('history', 'decide', ref, 'accept-plan', '--note', 'review only')
        self.assertEqual(step['status'], 'reviewed')
        self.cli(*self.receipt, '--attempt', ref, code=2)
        self.assertFalse(self.out.exists())
        self.assertFalse(any(e.get('actual') for e in history.read(ref.split('-')[0])['attempts'][0]['events']))

    def test_policy_requires_a_separate_explicit_source(self):
        path = self.folder / 'policy.json'
        start = ('history', 'start', '--task', 'Do not infer --allow L4', '--policy', path)
        for text in ('{"allowed":"L1"}', '{"allowed":[],"task":"x"}', '{"allowed":["L1"],"forbidden":["L1"]}',
                     '{"allow_design":true}', '{"allowed":["L4"],"allow_design":1}',
                     '{"allowed":["L4"],"allowed":[]}', '{"forbidden":[null]}', '{}', '[]'):
            path.write_text(text, encoding='utf-8')
            self.cli(*start, code=2)
        scope = dict(allowed=['L1', 'L2', 'L3'], forbidden=['L4'])
        path.write_text(json.dumps(scope), encoding='utf-8')
        self.cli(*start, '--allow', 'L4', code=2)
        self.cli(*start, '--ask', code=2)
        self.assertEqual(history.list_tasks(), [])
        ref = self.cli(*start)['attempt']
        path.write_text('{"allowed":["L4"]}', encoding='utf-8')
        blocked = self.cli('history', 'propose', ref, '--proposal', VOICE)
        self.assertNotIn('approve', blocked['choices'])
        task, = history.list_tasks()
        first = task['attempts'][0]['events'][0]
        self.assertEqual(first['policy_source'], 'file')
        self.assertEqual((first['allowed'], first['forbidden']), (scope['allowed'], scope['forbidden']))
        self.assertEqual(task['status'], 'blocked')
        self.cli('history', 'policy', ref, '--note', 'replace', '--policy', path, code=2)

    def test_omitted_scope_can_be_recorded_once_without_a_fictitious_vote(self):
        initial = self.cli('history', 'start', '--task', 'Voice')
        self.assertIn('history policy', initial['notice'])
        ref = initial['attempt']
        pending = self.cli('history', 'propose', ref, '--proposal', VOICE)
        correction = ('history', 'policy', ref, '--note', 'batch scope was omitted', '--allow', 'L1', '--forbid', 'L4')
        self.assertEqual(self.cli(*correction)['policy_source'], 'flags')
        self.cli(*correction, code=2)
        self.cli('history', 'decide', ref, 'approve', '--token', pending['token'], code=2)
        self.assertEqual(self.cli('history', 'propose', ref, '--proposal', VOICE)['status'], 'blocked')
        retry = self.cli('history', 'retry', ref, '--inherit-policy')
        self.assertEqual(retry['allowed'], ['L1'])
        self.assertEqual(retry['forbidden'], ['L4'])
        self.assertEqual(retry['policy_source'], 'inherit')
        self.cli('history', 'retry', ref, code=2)
        task, = history.list_tasks()
        first, second = task['attempts']
        self.assertEqual(second['id'], retry['attempt'])
        self.assertEqual([e['action'] for e in first['events']],
                         ['start', 'propose', 'policy', 'propose', 'superseded'])
        self.assertEqual(first['status'], 'superseded')

    def test_correction_cannot_replace_ask_or_override_a_decision(self):
        for i, options in enumerate([['--ask'], [], []]):
            ref = self.cli('history', 'start', '--task', str(i), *options)['attempt']
            if i:
                event = self.cli('history', 'propose', ref, '--proposal', VOICE)
                self.cli('history', 'decide', ref, 'approve' if i == 1 else 'reject', '--token', event['token'])
            self.cli('history', 'policy', ref, '--note', 'late', '--allow', 'L4', code=2)
            if i == 2:
                self.cli('history', 'retry', ref, '--inherit-policy', code=2)
            elif i == 1:
                retry = self.cli('history', 'retry', ref, '--inherit-policy')
                self.assertEqual(retry['allowed'], [])
                new = self.cli('history', 'propose', retry['attempt'], '--proposal', VOICE)
                self.assertEqual(new['status'], 'pending')
                self.assertNotEqual(event['token'], new['token'])

    def test_instance_and_rebuild_keep_one_original_record_and_evidence(self):
        row = json.loads((DEMO / 'batch.json').read_bytes())['tasks'][1]
        start = ('history', 'start', '--task', row['task'])
        ref = self.cli(*start, '--allow', 'L1')['attempt']
        self.assertIn(ref, self.cli(*start, code=2))
        self.assertIn(ref, self.cli(*self.receipt, '--allow', 'L1', code=2))
        instance = ('history', 'instance', ref, '--params')
        for bad in ('null', '{}', '{"a":1,"a":2}', '{"k":[]}', '{"k":null}', '{"d":NaN}', '{"k":"  "}'):
            self.cli(*instance, bad, code=2)
        param = '{"人数":3,"receipt":"test"}'
        text = self.cli(*instance, param)['task']
        self.assertEqual(text, row['task'] + '\n\n{"receipt": "test", "人数": 3}')
        plan = self.cli('plan', '--selection', DEMO / 'selection.json', '--attempt', ref)
        self.assertEqual(plan['task'], text)
        self.assertEqual(history.propose(ref, row['changes'])['status'], 'building')
        self.cli(*instance, param, code=2)
        self.cli('export', '--task', text, '--app', 'mobilegym-plusplus/notes',
                 '--attempt', ref, '--out', self.out, code=2)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.cli(*self.receipt, '--attempt', ref)['action'], 'export')
        self.assertIn('TASK = ' + repr(text), (self.out / 'evaluator.py').read_text(encoding='utf-8'))
        history.update(ref, 'completed', 'synthetic test', evidence=['test.json'])
        copy = self.folder / 'rebuilt'
        changed = self.folder / 'new.py'
        changed.write_text((DEMO / 'judge.py').read_text(encoding='utf-8').replace('Demo Bank', 'Other Bank'),
                           encoding='utf-8')
        self.cli(*self.receipt[:-3], changed, '--out', copy, '--attempt', ref, code=2)
        self.assertFalse(copy.exists())
        self.assertEqual(self.cli(*self.receipt[:-1], copy, '--attempt', ref)['action'], 'rebuild')
        for name in ('setup.py', 'evaluator.py'):
            self.assertEqual((copy / name).read_bytes(), (self.out / name).read_bytes())
        task, = history.list_tasks()
        self.assertEqual((task['task'], task['status']), (row['task'], 'completed'))
        attempt, = task['attempts']
        events = attempt['events']
        self.assertEqual([e['action'] for e in events], ['start', 'instance', 'propose', 'export', 'update', 'rebuild'])
        self.assertEqual(events[-2]['evidence'], ['test.json'])
        self.assertEqual(events[-1]['digests'], events[-3]['digests'])
        again = self.cli('history', 'retry', ref)
        self.assertFalse(again['allowed'])
        self.cli(*self.receipt[:-1], self.folder / 'old', '--attempt', ref, code=2)
        self.assertEqual(self.cli('plan', '--selection', DEMO / 'selection.json',
                                  '--attempt', again['attempt'])['task'], row['task'])
        new = self.cli(*start, '--new', '--ask')
        self.assertEqual(new['allowed'], [])
        self.assertEqual(len(history.list_tasks()), 2)

    def test_correct_an_unapproved_export_before_work_then_use_only_this_scope(self):
        pending = self.cli(*self.receipt, code=3)
        ref = pending['attempt']
        self.assertFalse(self.out.exists())
        self.cli('history', 'policy', ref, '--allow', 'L1', '--forbid', 'L4', '--note', 'Omitted prior scope')
        row = json.loads((DEMO / 'batch.json').read_bytes())['tasks'][1]
        self.assertEqual(history.propose(ref, row['changes'])['status'], 'building')
        self.cli(*self.receipt, '--attempt', ref)
        task, = history.list_tasks()
        attempt, = task['attempts']
        self.assertEqual([e['action'] for e in attempt['events']], ['start', 'review', 'policy', 'propose', 'export'])
        self.assertEqual(attempt['events'][-1]['actual'], ['L1'])

    def test_legacy_pair_without_digests_cannot_be_certified_as_an_exact_rebuild(self):
        result = self.cli(*self.receipt, '--allow', 'L1')
        ref = result['attempt']
        with history._edit(ref.split('-')[0]) as task:
            events = task['attempts'][0]['events']
            del events[0]['policy_source']
            del events[-1]['digests']
        previous = history.list_tasks()
        self.assertIn('history retry', self.cli(*self.receipt[:-1], self.folder / 'copy', '--attempt', ref, code=2))
        self.assertFalse((self.folder / 'copy').exists())
        self.assertEqual(previous, history.list_tasks())

    def test_batch_and_single_requests_do_not_borrow_each_others_authorizations(self):
        report = self.cli('batch', DEMO / 'batch.json', '--allow', 'L1')
        batch_ref = report['tasks'][1]['attempt']
        waiting = self.cli(*self.receipt, code=3)
        self.assertEqual(waiting['status'], 'pending')
        self.assertNotEqual(batch_ref, waiting['attempt'])
        self.assertFalse(self.out.exists())
        self.assertNotIn(batch_ref, self.cli(*self.receipt, code=2))
