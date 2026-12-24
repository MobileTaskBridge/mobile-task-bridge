"""Replay the same request on two NetEase mock apps with independent resets."""
import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb.export import write_pair
from tools.check_examples_android import Replay


def create(run, key, name, partial=False):
    def tap(x, y):
        run.ui(key, 'tap', x, y)

    gym = key.startswith('mobilegym-plusplus/')
    if gym:
        tap(943, 2265)
        tap(222, 536)
        tap(180, 1015)
    else:
        tap(954, 2185)
        run.ui(key, 'swipe', 682, 1940, 700, 480, 680)
        tap(300, 1483)
        tap(330, 1342)
    run.ui(key, 'text', name)
    run.ui(key, 'back')
    if partial:
        run.check('draft', False)
    tap(991, 1961) if gym else tap(952, 948)
    time.sleep(.8)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--output', type=Path, required=True, help='Fresh private folder, contains local mock state')
    cli.add_argument('--offline', action='store_true')
    cli.add_argument('--reset', action='store_true', help='Allow resetting matching test installs from a previous trial')
    cli.add_argument('--variant', action='append', choices=['appsim', 'mobilegym'])
    args = cli.parse_args()
    run = Replay(args)
    folder = Path(__file__).resolve().parents[1] / 'examples/playlist-variants'
    for variant in args.variant or ('mobilegym', 'appsim'):
        case = json.loads((folder / (variant + '.json')).read_bytes())
        run.folder = run.root / variant
        write_pair(case, run.folder, judge=(folder / 'judge.py').read_text(encoding='utf-8'))
        key, = case['apps']
        options = list(run.options)
        for name, correct in [('MTBWrong', False), ('MTBTrial', True)]:
            init = run.invoke('setup.py', 'init', *options)
            if init['status'] != 'ready':
                raise ValueError('Episode did not initialize')
            if '--reset' not in options:
                options.append('--reset')
            time.sleep(1.2)
            run.check('reset' if correct else 'noop', False)
            create(run, key, name, correct)
            run.check('positive' if correct else 'wrong_title', correct)
        run.invoke('setup.py', 'init', *options)
        run.check('reset_after_success', False)


if __name__ == '__main__':
    main()
