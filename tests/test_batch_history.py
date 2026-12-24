"""Batch approvals, instance identity and local history across repeated CLI operations."""
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import artifacts, batch, extensions, history
from mtb.__main__ import parser
from mtb.catalog import records


APP = 'mobilegym-plusplus/notes'
RULE = 'def judge(before, after, answer, bridge, cache):\n    return {"ok": answer == "done"}\n'


class TestBatchHistory(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / 'batch.json'
        self.out = self.root / 'out'
        store = mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(self.root / 'history'))
        store.start()
        self.addCleanup(store.stop)
        self.row = dict(id='note', task='Create a note', selection={'apps': [APP]}, judge='judge.py')
        self.gaps = {}
        self.judge = self.root / 'judge.py'
        self.judge.write_text(RULE, encoding='utf-8')

    def review(self, *, record=True, **kwargs):
        data = dict(tasks=[self.row], gaps=self.gaps)
        self.path.write_text(json.dumps(data), encoding='utf-8')
        return batch.review_batch(self.path, record=record, **kwargs)

    def task(self, **kwargs):
        return self.review(**kwargs)['tasks'][0]

    def restore(self, ref, *flags):
        destination = self.root / ref
        history.execute(parser().parse_args(['history', 'restore', ref, '--out', str(destination), *flags]))
        return destination

    def proposal(self):
        self.row.update(needs=['edit'], params={'title': '测试', 'count': 1})
        self.gaps['edit'] = dict(reason='Cannot create a note', recommendation='Edit one instead',
                                 replacement='Edit a note')

    def test_recheck_export_and_rebuild_do_not_reset_validation(self):
        self.row['params'] = {'title': 'todo'}
        self.assertEqual(self.task(record=False)['status'], 'ready')
        self.assertEqual(history.list_tasks(), [])
        ready = self.task()
        self.assertEqual(self.task(), ready)
        ref = ready['attempt']
        exported = self.task(out=self.out)
        self.assertEqual(exported['attempt'], ref)
        self.assertEqual(exported['status'], 'exported')
        history.update(ref, 'completed', 'checked on device', evidence=['run.json'])
        before, = history.list_tasks()
        first, = before['attempts']
        event = first['events'][-2]
        self.assertEqual(event['params'], self.row['params'])
        self.assertNotIn('revised', event)
        self.assertEqual(event['digests'], {Path(p).name: sha256(Path(p).read_bytes()).hexdigest()
                                           for p in exported['files']})
        self.assertEqual(self.task(out=self.out)['status'], 'unchanged')
        self.assertEqual(self.task(), ready)
        self.assertEqual(history.list_tasks(), [before])
        copy = self.root / 'copy'
        self.assertEqual(self.task(out=copy)['attempt'], ref)
        self.assertEqual(self.task(out=copy)['status'], 'unchanged')
        after, = history.list_tasks()
        self.assertEqual(after['status'], 'completed')
        attempt, = after['attempts']
        self.assertEqual([e['action'] for e in attempt['events']], ['start', 'batch', 'batch', 'update', 'rebuild'])
        self.assertEqual(attempt['events'][-1]['digests'], event['digests'])
        self.assertRegex(event['artifact'], r'^[0-9a-f]{64}$')
        self.assertEqual(attempt['events'][-1]['artifact'], event['artifact'])
        archived = history.execute(parser().parse_args(['history', 'artifacts', ref]))
        self.assertEqual([(e['action'], e['archive'], e['output']) for e in archived],
                         [('batch', 'verified', 'match'), ('rebuild', 'verified', 'match')])

    def test_first_record_of_existing_scripts_preserves_the_pair(self):
        with mock.patch.object(artifacts, 'snapshot') as snapshot:
            self.assertEqual(self.task(out=self.out, record=False)['status'], 'exported')
            self.assertFalse(history.directory().exists())
            self.assertEqual(self.task()['status'], 'ready')
            snapshot.assert_not_called()
        with mock.patch.object(batch, 'write_scripts') as write:
            result = self.task(out=self.out)
            self.assertEqual(result['status'], 'unchanged')
            before = history.list_tasks()
            self.assertEqual(self.task(out=self.out), result)
            self.assertEqual(history.list_tasks(), before)
            write.assert_not_called()
        events = before[0]['attempts'][0]['events']
        self.assertEqual([e['action'] for e in events if 'artifact' in e], ['batch'])
        self.assertEqual(events[-1]['files'], result['files'])
        self.assertNotIn('def judge(', json.dumps([before, result]))

    def test_restore_after_reusing_the_output_path_for_a_retry(self):
        first = self.task(out=self.out)
        original = {Path(p).name: Path(p).read_bytes() for p in first['files']}
        for p in first['files']:
            Path(p).unlink()
        self.judge.write_text(RULE.replace('done', 'other'), encoding='utf-8')
        second = self.task(out=self.out)
        revised = {Path(p).name: Path(p).read_bytes() for p in second['files']}
        self.assertNotEqual(first['attempt'], second['attempt'])
        self.assertNotEqual(original, revised)
        self.judge.unlink()
        self.path.unlink()
        for task, expected in [(first, original), (second, revised)]:
            destination = self.restore(task['attempt'])
            self.assertEqual({p.name: p.read_bytes() for p in destination.iterdir()}, expected)

    def test_rebuild_with_approved_switch_and_detached_patch(self):
        registry = self.root / 'extensions'
        example = Path(__file__).resolve().parents[1] / 'examples/patch-business/register.py'
        name = run_path(str(example))['register'](registry)
        original = 'foldmobilegym/notes'
        self.row.update(selection=dict(apps=[original], focus=original, locked=True,
                                       fingerprints={original: records()[original]['fingerprint']}),
                        needs=['version', 'patch'])
        self.gaps['version'] = dict(app=original, reason='Missing toolbar action',
                                    recommendation='Switch Notes', switch_to={'app': APP})
        self.gaps['patch'] = dict(app=APP, extension=name, reason='Need copies',
                                  recommendation='Use the duplicate action')
        with mock.patch.object(extensions, 'REGISTRY', registry):
            review = self.review(allow=['L3'], out=self.out)
            self.assertEqual(review['counts'], {'unresolved': 1})
            self.assertFalse(self.out.exists())
            token = next(g['token'] for g in review['gaps'] if g['id'] == 'version')
            task = self.task(allow=['L3'], approve=[token], out=self.out)
        detached = registry.rename(self.root / 'detached')
        inputs = self.restore(task['attempt'], '--with-inputs', '--rebuild') / 'inputs'
        selection = json.loads((inputs / 'selection.json').read_bytes())
        self.assertEqual(selection['apps'], [APP])
        self.assertEqual(selection['focus'], APP)
        self.assertEqual(selection['fingerprints'], {APP: records()[APP]['fingerprint']})
        for filename in ('manifest.json', 'changes.json'):
            self.assertEqual(json.loads((inputs / 'extensions' / name / filename).read_bytes()),
                             json.loads((detached / name / filename).read_bytes()))

    def test_failed_history_commit_rolls_back_only_fresh_outputs(self):
        self.task(out=self.out, record=False)
        before = {p: p.read_bytes() for p in (self.out / 'note').iterdir()}
        ref = self.task()['attempt']
        target = history._file(ref.split('-')[0])
        replace = os.replace

        def fail_commit(src, dst):
            if Path(dst) == target:
                raise OSError('commit failed')
            return replace(src, dst)

        fresh = self.root / 'new'
        with mock.patch.object(os, 'replace', side_effect=fail_commit):
            for out in (self.out, fresh):
                with self.assertRaisesRegex(OSError, 'commit failed'):
                    self.task(out=out)
        self.assertFalse(list(fresh.rglob('*.py')))
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        self.assertEqual(history.list_tasks()[0]['status'], 'building')

    def test_damaged_archive_blocks_a_new_delivery(self):
        ref = self.task(out=self.out)['attempt']
        before = history.list_tasks()
        event = before[0]['attempts'][0]['events'][-1]
        archive = history.directory() / 'artifacts' / ref / event['artifact']
        (archive / 'inputs/judge.py').write_bytes(b'changed')
        fresh = self.root / 'copy'
        with self.assertRaisesRegex(ValueError, 'integrity'):
            self.task(out=fresh)
        self.assertFalse(fresh.exists())
        self.assertEqual(history.list_tasks(), before)

    def test_params_preserve_original_and_separate_the_two_approval_sources(self):
        self.proposal()
        self.row['initializer'] = 'seed.py'
        (self.root / 'seed.py').write_text(
            f"TARGETS = {{{APP!r}: {records()[APP]['fingerprint']!r}}}\n"
            "def initialize(app_id, before, ctx):\n    return before\n", encoding='utf-8')
        options = dict(allow=['L1'], forbid=['L4'], policy_source='file')
        waiting = self.review(**options)
        self.assertEqual(self.review(**options), waiting)
        ref = waiting['tasks'][0]['attempt']
        self.assertEqual(waiting['review'], ['edit'])
        token = next(g['token'] for g in waiting['gaps'] if g['id'] == 'edit')
        with mock.patch.object(artifacts, 'snapshot') as snapshot:
            self.assertEqual(self.task(out=self.out, **options)['status'], 'unresolved')
            snapshot.assert_not_called()
        task = self.task(out=self.out, approve=[token], **options)
        self.assertEqual(task['attempt'], ref)
        self.assertEqual(task['original'], self.row['task'])
        expected = history.render_task('Edit a note', self.row['params'])
        self.assertEqual(task['task'], expected)
        inputs = self.restore(ref, '--with-inputs', '--rebuild') / 'inputs'
        self.assertEqual(json.loads((inputs / 'selection.json').read_bytes())['task'], expected)
        self.assertEqual((inputs / 'judge.py').read_text(encoding='utf-8'), RULE)
        self.assertEqual((inputs / 'initializer.py').read_text(encoding='utf-8'),
                         (self.root / 'seed.py').read_text(encoding='utf-8'))
        evaluator = (self.out / 'note/evaluator.py').read_text(encoding='utf-8')
        self.assertIn('TASK = ' + repr(expected), evaluator)
        data, = history.list_tasks()
        self.assertEqual(data['task'], self.row['task'])
        attempt, = data['attempts']
        start, pending, exported = attempt['events']
        self.assertEqual(start['policy_source'], 'file')
        self.assertEqual(start['forbidden'], ['L4'])
        self.assertEqual(pending['params'], self.row['params'])
        self.assertEqual(pending['approved'], [])
        self.assertEqual(exported['approved'], ['edit'])
        self.assertEqual(exported['preauthorized'], ['environment:note'])
        self.assertEqual(exported['revised'], 'Edit a note')

    def test_stale_approval_cannot_change_instance_or_judge(self):
        self.proposal()
        token = self.review()['gaps'][0]['token']
        before = history.list_tasks()
        self.row['params']['count'] = 2
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.review(approve=[token], out=self.out)
        self.row['params']['count'] = 1
        self.judge.write_text(RULE.replace('done', 'other'), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.review(approve=[token], out=self.out)
        self.assertEqual(history.list_tasks(), before)
        self.assertFalse(self.out.exists())

    def test_refusal_invalidates_old_token_and_review_keeps_the_refusal(self):
        self.proposal()
        first = self.review()
        ref = first['tasks'][0]['attempt']
        token = first['gaps'][0]['token']
        history.decide(ref, 'decline', note='Keep current task')
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.review(approve=[token], out=self.out)
        self.assertFalse(self.out.exists())
        review = self.review()
        self.assertEqual(review['tasks'][0]['attempt'], ref)
        self.assertEqual(history.list_tasks()[0]['status'], 'declined')
        updated = review['gaps'][0]['token']
        self.assertNotEqual(updated, token)
        approved = self.task(approve=[updated], out=self.out)
        self.assertEqual(approved['status'], 'exported')
        self.assertNotEqual(approved['attempt'], ref)

    def test_new_instance_and_judge_are_real_retries(self):
        self.row['selection']['task'] = self.row['task']
        self.row['params'] = dict(title='one')
        first = self.task()
        self.row['params']['title'] = 'two'
        second = self.task()
        self.judge.write_text(RULE.replace('done', 'other'), encoding='utf-8')
        third = self.task()
        data, = history.list_tasks()
        self.assertEqual([a['id'] for a in data['attempts']], [i['attempt'] for i in (first, second, third)])
        self.assertEqual([a['status'] for a in data['attempts']], ['superseded', 'superseded', 'building'])
        self.row['selection']['task'] = 'Silently changed task'
        self.assertEqual(self.task(out=self.out)['status'], 'invalid')
        self.assertFalse(self.out.exists())

    def test_bad_params_and_lock_conflicts_do_not_write(self):
        for params in [None, {}, {'count': []}, {'title': ' '}, {'count': float('nan')}]:
            self.row['params'] = params
            with self.subTest(params=params), self.assertRaises(ValueError):
                self.task(out=self.out)
        self.assertEqual(history.list_tasks(), [])
        self.row.pop('params')
        key = self.task()['attempt'].split('-')[0]
        before = history.read(key)
        with history._edit(key):
            with self.assertRaisesRegex(ValueError, 'being updated'):
                self.task(out=self.out)
        self.assertEqual(history.read(key), before)
        self.assertFalse(self.out.exists())
