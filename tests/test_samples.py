"""Fixed downloads may select an approved example, never a file path or arbitrary judge."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mtb.catalog import ROOT, read, records
from mtb.export import scripts
from mtb.samples import GROUPS, SAMPLES, TESTED_MAI, sample_index, sample_inputs, tested_tasks


class FixedExamplesTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-B', '-m', 'mtb', *args], cwd=ROOT.parent, capture_output=True,
                              encoding='utf-8', timeout=18)

    def test_list_and_positive_scope(self):
        rows = sample_index()
        self.assertEqual(len(rows), 30)
        self.assertEqual({r['id']: r['apps'] for r in rows if r.get('adapter')}, {
            'mobileworld-mail/selection': ['mobileworld/mail'],
            'mobileworld-mall/selection': ['mobileworld/mall'],
            'gma-meituan/selection': ['gma/meituan'],
            'gma-hmdp/selection': ['gma/hmdp'],
            'gma-mall/selection': ['gma/mall'],
            'gma-travel/selection': ['gma/travel'],
            'gma-xiaoshiliu/selection': ['gma/xiaoshiliu'],
        })
        self.assertEqual(len(set(r['task'] for r in rows)), 18)
        self.assertEqual({r['group'] for r in rows}, set(GROUPS))
        self.assertEqual({r['id']: r['fingerprint'] for r in rows}, read('sample-lock.json'))
        self.assertEqual(sample_index(public_only=True), rows)
        self.assertFalse(any(row['requires_local'] for row in rows))
        for control in ('pickup-note/plus-two', 'venue-calendar/plus-control', 'day-brief/plus-control'):
            self.assertNotIn(control, SAMPLES)
            with self.assertRaises(ValueError):
                sample_inputs(control)
        self.assertEqual(sum(r['group'] == 'refund' for r in rows), 9)
        self.assertEqual([r['id'] for r in rows if r['answer']], ['reorder-jd/selection'])
        for row in rows:
            with self.subTest(key=row['id']):
                raw, judge = sample_inputs(row['id'], row['fingerprint'])
                self.assertEqual(raw['task'], row['task'])
                self.assertEqual(raw['apps'], row['apps'])
                self.assertEqual(row['requires_local'], any(records()[app]['requires_local'] for app in raw['apps']))
                self.assertTrue(all(records()[app]['stage'] == 'verified' for app in raw['apps']))
                self.assertIn('def judge(before, after, answer, bridge, cache):', judge)
                self.assertNotIn('judge', row)
        self.assertEqual(json.loads(self.run_cli('samples').stdout), rows)
        self.assertEqual(json.loads(self.run_cli('samples', '--public-only').stdout), sample_index(public_only=True))

    def test_no_stale_or_unrecognized_downloads(self):
        for key in ['pickup-note/plus-two', '../README', 'apply-theme/../judge', 'unknown', None, {}]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                sample_inputs(key)
        with self.assertRaises(ValueError):
            sample_inputs('apply-theme/mobilegym', 'stale')
        first = sample_index()[0]
        folder, stem = first['id'].split('/')
        raw, judge = sample_inputs(first['id'])
        with TemporaryDirectory() as tmp, patch('mtb.samples.EXAMPLES_DIR', Path(tmp)):
            base = Path(tmp) / folder
            base.mkdir()
            task = base / (stem + '.json')
            task.write_text(json.dumps(raw), encoding='utf-8')
            script = base / 'judge.py'
            script.write_text(judge, encoding='utf-8')
            self.assertEqual(sample_index(), [first])
            script.write_text(judge + '    # local edit\n', encoding='utf-8')
            self.assertFalse(sample_index())
            with self.assertRaisesRegex(ValueError, 'changed'):
                sample_inputs(first['id'])
            script.write_text(judge, encoding='utf-8')
            task.write_text(json.dumps(dict(raw, task='different goal')), encoding='utf-8')
            self.assertFalse(sample_index())
            with self.assertRaisesRegex(ValueError, 'changed'):
                sample_inputs(first['id'])
            task.write_text('[', encoding='utf-8')
            self.assertFalse(sample_index())

    def test_cli_matches_explicit_judge(self):
        with TemporaryDirectory() as folder:
            for key in ('refund-note/plus-fold', 'apply-theme/mobilegym', 'pickup-note/scale-two',
                        'expense-ui/selection', 'reorder-jd/selection'):
                with self.subTest(key=key):
                    out = Path(folder) / key
                    raw, judge = sample_inputs(key)
                    plan = self.run_cli('plan', '--sample', key)
                    self.assertEqual(plan.returncode, 0, plan.stderr)
                    self.assertEqual(json.loads(plan.stdout)['task'], raw['task'])
                    result = self.run_cli('export', '--sample', key, '--out', str(out))
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(json.loads(result.stdout)['evaluator'], key)
                    for filename, content in scripts(raw, judge=judge).items():
                        self.assertEqual((out / filename).read_bytes(), content.encode())

    def test_show_points_to_actual_tested_versions(self):
        active = {key for key in records() if tested_tasks(key)}
        self.assertEqual(active, {k for k, v in records().items() if v['stage'] == 'verified'})
        self.assertEqual(len(active), 31)
        bundled, = tested_tasks('mtb/sms-tables')
        self.assertEqual(bundled['export_module'], 'mtb.cases')
        self.assertEqual(bundled['export_args'], ['sms'])
        self.assertEqual(bundled['archived_apps'], ['local/sms-tables'])
        for key in active:
            for entry in tested_tasks(key):
                self.assertIn(key, entry['apps'])
                self.assertTrue(entry['description'] and entry['export_args'])
                self.assertEqual(entry['required_local_flags'], [])
                self.assertFalse(any(records()[a]['requires_local'] for a in entry['apps']))
        plus = json.loads(self.run_cli('show', 'mobilegym-plusplus/cainiao').stdout)
        self.assertCountEqual([r['id'] for r in plus['tested_tasks']],
                              ['pickup-note/plus-one', 'day-brief/two-source', 'day-brief', 'pickup-log'])
        for item in TESTED_MAI:
            entry, = [r for r in tested_tasks(item['app']) if r['kind'] == 'mai']
            self.assertEqual(item['id'], entry['id'])
            self.assertEqual(entry['answer'], item['id'] != 'T12_undo_archive')
            self.assertEqual(self.run_cli('plan', *entry['export_args']).returncode, 0)
        with patch('mtb.samples.read', side_effect=FileNotFoundError):
            self.assertEqual(sample_index(), [])
            with self.assertRaises(ValueError):
                sample_inputs('apply-theme/mobilegym')

    def test_unambiguous_cli(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / 'untouched'
            for opt in ['--selection', '--judge', '--task', '--app', '--instruction-lang',
                        '--focus', '--parameter', '--example', '--mai-task']:
                override = 'add-ball' if opt == '--example' else 'en'
                result = self.run_cli('export', '--sample', 'pickup-note/plus-one', opt, override, '--out', str(out))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Use --sample on its own', result.stderr)
                self.assertFalse(out.exists())
