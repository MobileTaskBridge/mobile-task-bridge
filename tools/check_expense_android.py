"""Run Pro Expense's visible-UI exercise on a dedicated offline Android 13 AVD."""
import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb.export import write_pair
from tools.check_examples_android import Replay


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--output', type=Path, required=True, help='Fresh private folder for this check')
    cli.add_argument('--offline', action='store_true')
    cli.add_argument('--reset', action='store_true', help='Allow resetting a matching test install')
    args = cli.parse_args()
    run = Replay(args)
    folder = Path(__file__).resolve().parents[1] / 'examples/expense-ui'
    case = json.loads((folder / 'selection.json').read_bytes())
    run.folder = run.root / 'expense-ui'
    write_pair(case, run.folder, judge=(folder / 'judge.py').read_text(encoding='utf-8'))
    key, = case['apps']
    options = list(run.options)

    def init():
        if run.invoke('setup.py', 'init', *options)['status'] != 'ready':
            raise ValueError('Episode did not initialize')
        if '--reset' not in options:
            options.append('--reset')

    def tap(x, y):
        run.ui(key, 'tap', x, y)

    for stage, euro, amount in [('wrong_currency', False, '12'), ('wrong_amount', True, '15'),
                                ('positive', True, '12')]:
        init()
        if not euro:
            run.check('noop', False)
        tap(550, 2185)
        if euro:
            tap(550, 1300)
        tap(550, 2190)
        time.sleep(1.7)
        tap(948, 2150)
        run.ui(key, 'text', 'Lunch')
        tap(360, 712)
        run.ui(key, 'text', amount)
        if stage == 'positive':
            run.check('draft', False)
        tap(451, 1470)
        time.sleep(1.0)
        run.check(stage, stage == 'positive')
    init()
    run.check('reset_after_success', False)


if __name__ == '__main__':
    main()
