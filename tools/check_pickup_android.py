"""Exercise the same requested count on two Cainiao builds, with a separate one-code control."""
import argparse
import json
from pathlib import Path
import re
import sys
import time
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.check_examples_android import Replay
from mtb.catalog import DRIVERS
from mtb.export import write_pair

EXAMPLE = ROOT / 'examples/pickup-note'
CASES = ('plus-two', 'scale-two', 'plus-one', 'scale-one')


def visible_codes(run, source, count):
    """Read only visible text on the phone. Never open the evaluator's private snapshot."""
    package = DRIVERS[source]['package']
    pattern = (r'(?<![\d-])\d{1,2}-\d{3,5}(?![\d-])' if source.startswith('scalewob/')
               else r'(?<![\d-])\d{6}(?![\d-])')
    for attempt in range(3):
        path = f'/sdcard/mtb-pickup-{time.time_ns()}.xml'
        run.device.shell('uiautomator', 'dump', path, check=False)
        data = run.device.adb('exec-out', 'cat', path, check=False)
        if not data.startswith(b'<?xml') or len(data) > 4 << 20 or b'<!' in data:
            time.sleep(1)
            continue
        seen = []
        for item in ElementTree.fromstring(data).iter('node'):
            if item.get('package') != package:
                continue
            x, y, right, bottom = map(int, re.findall(r'-?\d+', item.get('bounds')))
            if not (0 <= x < right <= 1080 and 0 <= y < bottom <= 2400):
                continue
            for i, match in enumerate(re.finditer(pattern, item.get('text', ''))):
                seen.append((y, x, i, match[0]))
        codes = [c for _, _, _, c in sorted(seen)]
        if len(codes) >= count and len(set(codes[:count])) == count:
            return codes[:count]
        time.sleep(1)
    raise ValueError('Cannot read enough distinct pickup codes from the displayed app')


def note(run, app, body, partial):
    run.focus(app)
    run.ui(app, 'tap', 884, 1964)
    run.ui(app, 'tap', 561, 1468)
    run.ui(app, 'text', body)
    if partial:
        run.check('no-title', False)
    run.ui(app, 'tap', 200, 482)
    run.ui(app, 'text', 'Pickup')


def case(run, name, initialized):
    spec = json.loads((EXAMPLE / (name + '.json')).read_bytes())
    source, dest = spec['apps']
    run.folder = run.root / name
    write_pair(spec, run.folder, judge=(EXAMPLE / 'judge.py').read_text(encoding='utf-8'))
    for app in spec['apps']:
        if app not in initialized and run.device.installed_digest(DRIVERS[app]['package']) is not None:
            raise ValueError('Use a clean test AVD')
    flags = ['--reset'] if initialized.intersection(spec['apps']) else []
    run.invoke('setup.py', 'init', *run.options, *flags)
    initialized.update(spec['apps'])
    run.shot('source')
    if name == 'plus-two':
        # A missing second parcel makes the original request invalid before any GUI attempt.
        for mode in ['--save', '--replay']:
            result = run.invoke('evaluator.py', mode, 'baseline.json', code=2)
            if (result.get('error') != 'Insufficient pending pickups for this instruction'
                    or result['status'] != 'invalid' or result['passed'] is not None):
                raise ValueError('Expected an explicitly ineligible control')
        print(json.dumps(dict(case=name, stage='insufficient-initial-data', passed=None,
                              status='invalid', replay=True)), flush=True)
        return
    run.check('no-op', False)
    count = 2 if name == 'scale-two' else 1
    codes = visible_codes(run, source, count)
    note(run, dest, ' '.join(codes), True)
    run.shot('complete')
    run.check('positive', True)
    run.ui(dest, 'tap', 260, 482)
    run.ui(dest, 'text', 'X')
    run.check('wrong-title', False)
    run.invoke('setup.py', 'init', *run.options, '--reset')
    run.check('reset', False)
    if count == 2:
        codes = visible_codes(run, source, count)
        note(run, dest, ' '.join(reversed(codes)), False)
        run.check('wrong-order', False)
        run.invoke('setup.py', 'init', *run.options, '--reset')
        codes = visible_codes(run, source, count)
        note(run, dest, codes[0], False)
        run.check('one-code', False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--case', action='append', choices=CASES)
    cli.add_argument('--output', type=Path, required=True, help='New local directory. Never publish raw evidence.')
    cli.add_argument('--offline', action='store_true')
    args = cli.parse_args()
    args.reset = False
    run = Replay(args)
    if run.device.shell('settings', 'get', 'global', 'wifi_on') == '1':
        raise ValueError('The disposable AVD must be offline')
    if args.output.exists():
        raise ValueError('Use an unused output path')
    initialized = set()
    for name in args.case or CASES:
        case(run, name, initialized)


if __name__ == '__main__':
    main()
