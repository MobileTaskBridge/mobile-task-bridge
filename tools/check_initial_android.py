"""Exercise both L1 tasks on an offline disposable MTB emulator. Resets selected test packages."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtb.batch import review_batch
from mtb.catalog import DRIVERS
from tools.check_examples_android import Replay

CAL, NOTES, MAIL, SMS = ['mobilegym-plusplus/' + k for k in ('calendar', 'notes', 'mail', 'sms')]


class InitialReplay(Replay):
    def tap(self, app, x, y):
        self.action(app, 'tap', [x, y])

    def action(self, app, op, values):
        if self.device.adb('emu', 'avd', 'name').splitlines()[0].decode() != self.name:
            raise RuntimeError('AVD changed')
        window = self.device.shell('dumpsys', 'window')
        if not any('mCurrentFocus=' in l and DRIVERS[app]['package'] + '.customseed/' in l for l in window.splitlines()):
            raise RuntimeError('Wrong foreground for ' + app)
        self.device.input(op, values)
        time.sleep(.7 if op == 'tap' else .32)

    def todo(self, text):
        self.tap(NOTES, 886, 1965)
        for char in text:
            self.action(NOTES, 'text', [char])
        self.tap(NOTES, 207, 351)

    def classes(self):
        for i, y in enumerate([1437, 1700, 1950]):
            self.tap(CAL, 302, y)
            self.shot('event-' + str(i))
            self.tap(CAL, 105, 176)
        self.focus(NOTES)
        self.tap(NOTES, 798, 2255)
        self.todo('Physics')
        self.check('partial', False)
        self.todo('Art')
        self.shot('tasks')
        self.check('positive', True)
        self.tap(NOTES, 154, 710)
        self.check('one-checked', False)
        data = json.loads((self.folder / 'one-checked.json').read_bytes())
        done = [t['text'] for t in data['after'][NOTES]['app']['todos'] if t['completed']]
        if done != ['Art']:
            raise RuntimeError('Expected a single selected task')
        self.tap(NOTES, 154, 710)
        self.todo('Staff')
        self.check('extra-task', False)

    def receipt(self):
        self.tap(MAIL, 300, 678)
        self.tap(MAIL, 378, 702)
        self.shot('mail')
        self.check('mail-only', False)
        self.focus(SMS)
        self.tap(SMS, 403, 737)
        self.shot('text')
        self.check('read-only', False)
        self.focus(NOTES)
        self.tap(NOTES, 884, 1964)
        self.tap(NOTES, 561, 1468)
        self.action(NOTES, 'text', ['28.45 USD'])
        time.sleep(2.2)  # wait for Notes to commit its debounced editor
        self.check('missing-title', False)
        self.tap(NOTES, 200, 482)
        self.action(NOTES, 'text', ['Receipt'])
        time.sleep(2.2)  # wait for Notes to commit its debounced editor
        self.shot('saved')
        self.check('positive', True)
        self.tap(NOTES, 244, 482)
        self.action(NOTES, 'text', ['X'])
        self.tap(NOTES, 983, 195)
        time.sleep(2.2)  # wait for Notes to commit its debounced editor
        self.check('wrong-title', False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--case', choices=['c05', 'receipt'])
    args = cli.parse_args()
    if args.output.exists() or args.output.resolve().is_relative_to(ROOT):
        cli.error('Use a new private output directory outside the checkout')
    args.reset = args.offline = True
    run = InitialReplay(args)
    if run.device.shell('settings', 'get', 'global', 'wifi_on') == '1':
        raise RuntimeError('Expected Wi-Fi off')
    result = review_batch(ROOT / 'examples/initial-state/batch.json', out=run.root, allow=('L1',))
    if result['counts'] != {'exported': 2}:
        raise RuntimeError(result)
    for case in ([args.case] if args.case else ['c05', 'receipt']):
        run.folder = run.root / case
        run.invoke('setup.py', 'init', *run.options)
        run.check('no-op', False)
        if case == 'c05':
            run.classes()
        else:
            run.receipt()
        run.invoke('setup.py', 'init', *run.options)
        run.check('reset', False)


if __name__ == '__main__':
    main()
