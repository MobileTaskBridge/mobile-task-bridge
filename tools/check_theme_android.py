"""Replay whole-theme and component-only GUI actions on a fresh, offline test AVD."""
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

EXAMPLE = ROOT / 'examples/apply-theme'
FAMILIES = ('mobilegym-plusplus', 'mobilegym', 'foldmobilegym')


def tap(run, app, label):
    for turn in range(4):
        # The first dump can expose only the WebView. A card's accessible
        # name combines its title with the image description and author.
        targets = []
        for text, bounds in run.labels().items():
            if text != label and not text.startswith(label + ' '):
                continue
            left, top, right, bottom = map(int, re.findall(r'-?\d+', bounds))
            if 0 <= left < right <= 1080 and 0 <= top < bottom <= 2400:
                targets.append((text != label, -top, (left + right) // 2, (top + bottom) // 2))
        if targets:
            _, _, x, y = min(targets)
            run.ui(app, 'tap', x, y)
            return
        if turn < 3:
            time.sleep(.6)
    run.shot('unexpected')
    raise ValueError('Visible control not found: ' + label)


def exercise(run, family):
    spec = json.loads((EXAMPLE / (family + '.json')).read_bytes())
    app, = spec['apps']
    if run.device.installed_digest(DRIVERS[app]['package']) is not None:
        raise ValueError('Use a clean disposable test AVD')
    run.folder = run.root / family
    write_pair(spec, run.folder, judge=(EXAMPLE / 'judge.py').read_text(encoding='utf-8'))
    run.invoke('setup.py', 'init', *run.options)
    run.check('no-op', False)
    tap(run, app, '冰山')
    run.shot('detail')
    run.check('detail-only', False)
    tap(run, app, '只应用壁纸')
    run.check('wallpaper-only', False)
    tap(run, app, '只应用图标')
    run.check('wallpaper-and-icons', False)
    tap(run, app, '应用整套主题')
    run.shot('applied')
    run.check('positive', True)
    run.invoke('setup.py', 'init', *run.options, '--reset')
    run.check('reset-after-success', False)
    tap(run, app, '冰山')
    tap(run, app, '只应用图标')
    run.check('icons-only', False)
    run.invoke('setup.py', 'init', *run.options, '--reset')
    tap(run, app, '纷紫')
    tap(run, app, '应用整套主题')
    run.check('wrong-theme', False)
    run.invoke('setup.py', 'init', *run.options, '--reset')
    tap(run, app, '冰山')
    tap(run, app, '应用整套主题')
    run.check('direct', True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--family', action='append', choices=FAMILIES)
    cli.add_argument('--output', type=Path, required=True, help='New private folder for the trial')
    cli.add_argument('--offline', action='store_true')
    args = cli.parse_args()
    args.reset = False
    run = Replay(args)
    if run.device.shell('settings', 'get', 'global', 'wifi_on') == '1':
        raise ValueError('The disposable AVD must be offline')
    if args.output.exists():
        raise ValueError('Use an unused output path')
    for family in args.family or FAMILIES:
        exercise(run, family)


if __name__ == '__main__':
    main()
