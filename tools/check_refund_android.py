"""Replay the same bill-to-note request across three providers and an in-provider control."""
import argparse
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.check_examples_android import Replay
from mtb.catalog import DRIVERS
from mtb.export import write_pair

EXAMPLE = ROOT / 'examples/refund-note'
CASES = ('classic-fold', 'fold-plus', 'plus-classic', 'control',
         'classic-classic', 'classic-plus', 'fold-classic', 'fold-fold', 'plus-fold')


def visible_amount(run):
    # Read a complete, visible refund row from UIAutomator, never from the judge's state.
    for attempt in range(3):
        try:
            labels = run.labels()
        except RuntimeError:
            if attempt == 2:
                raise
        else:
            matches = [re.fullmatch(r'退款-GitHub学生认证指导 .* \+(\d+\.\d{2}) 已全额退款', text)
                       for text in labels]
            amounts = [m[1] for m in matches if m]
            if len(amounts) == 1:
                return amounts[0]
        time.sleep(1)
    raise ValueError('Expected exactly one visible refund row')


def run_case(run, key, initialized):
    spec = json.loads((EXAMPLE / (key + '.json')).read_bytes())
    pay, notes = spec['apps']
    run.folder = run.root / key
    write_pair(spec, run.folder, judge=(EXAMPLE / 'judge.py').read_text(encoding='utf-8'))
    for app in spec['apps']:
        if app not in initialized and run.device.installed_digest(DRIVERS[app]['package']) is not None:
            raise ValueError('Start on a fresh test AVD')
    flags = ['--reset'] if initialized.intersection(spec['apps']) else []
    run.invoke('setup.py', 'init', *run.options, *flags)
    initialized.update(spec['apps'])
    run.check('no-op', False)
    folded = pay.startswith('foldmobilegym/')
    for x, y in [(970, 2110 if folded else 2299), (227, 1354 if folded else 726), (408, 348 if folded else 218)]:
        run.ui(pay, 'tap', x, y)
    run.ui(pay, 'text', 'GitHub')
    run.ui(pay, 'enter')
    run.shot('source')
    amount = visible_amount(run)
    run.check('search-only', False)
    run.focus(notes)
    folded = notes.startswith('foldmobilegym/')
    run.ui(notes, 'tap', 884, 1813 if folded else 1964)
    run.ui(notes, 'tap', 561, 1318 if folded else 1468)
    run.ui(notes, 'text', amount)
    run.check('amount-only', False)
    run.ui(notes, 'tap', 200, 482)
    run.ui(notes, 'text', 'GitHub')
    run.shot('positive')
    run.check('positive', True)
    run.ui(notes, 'tap', 253, 482)
    run.ui(notes, 'text', 'X')
    run.check('wrong-title', False)
    run.invoke('setup.py', 'init', *run.options, '--reset')
    run.check('reset', False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--output', type=Path, required=True, help='New local directory. Keep raw files private.')
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--case', action='append', choices=CASES)
    args = parser.parse_args()
    args.reset = False
    run = Replay(args)
    initialized = set()
    for key in args.case or CASES:
        run_case(run, key, initialized)


if __name__ == '__main__':
    main()
