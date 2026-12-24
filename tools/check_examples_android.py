"""Run the portable examples on a new mtb test AVD. No external accounts or online services."""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb.catalog import AMAZON, DRIVERS, MUSIC, SONORA, WECHAT
from mtb.export import write_pair
from mtb.runtime.android import Device

MAIL = 'maigym/marlin_mail'
GRID = 'maigym/grid_puzzle'
EMAIL = 'digiworld/email'
ORIGINALS = {'answer': (SONORA, 'T08_query_album_length'), 'archive': (MAIL, 'T12_undo_archive'),
             'grid': (GRID, 'T11_check')}


class Replay:
    def __init__(self, args):
        self.root = args.output.resolve()
        self.device = Device(args.serial)
        self.name = self.device.adb('emu', 'avd', 'name').splitlines()[0].decode()
        if not re.fullmatch('MTB_[a-f0-9]{10}', self.name):
            raise ValueError('Expected a disposable AVD from python3 -m mtb emulator')
        if self.device.shell('settings', 'get', 'global', 'airplane_mode_on') != '1':
            raise ValueError('Expected the test AVD to be offline')
        if ('1080x2400' not in self.device.shell('wm', 'size').splitlines()[-1] or
                '480' not in self.device.shell('wm', 'density').splitlines()[-1]):
            raise ValueError('These sample coordinates require 1080x2400 @ 480 dpi')
        self.env = dict(os.environ, ANDROID_SERIAL=args.serial, PYTHONDONTWRITEBYTECODE='1')
        self.options = (['--offline'] if args.offline else []) + (['--reset'] if args.reset else [])
        self.folder = None

    def invoke(self, *cmd, code=0):
        if self.device.adb('emu', 'avd', 'name').splitlines()[0].decode() != self.name:
            raise RuntimeError('Emulator changed')
        proc = subprocess.run([sys.executable, '-B', *cmd], cwd=self.folder, env=self.env,
                              stdout=subprocess.PIPE, timeout=540)
        if proc.returncode != code:
            raise RuntimeError(f'Unexpected status for {cmd}: {proc.stdout.decode()[:330]}')
        return json.loads(proc.stdout)

    def check(self, stage, passed, *extra):
        result = self.invoke('evaluator.py', '--save', stage + '.json', *extra, code=0 if passed else 1)
        if result['passed'] != passed:
            raise RuntimeError('Inconsistent verdict')
        replay = self.invoke('evaluator.py', '--replay', stage + '.json', *extra, code=0 if passed else 1)
        if replay['checks'] != result['checks'] or replay['status'] != result['status']:
            raise RuntimeError('Offline replay disagrees')
        print(json.dumps(dict(case=self.folder.name, stage=stage, checks=result['checks'],
                              passed=passed, replay=True)), flush=True)

    def focus(self, app):
        self.invoke('setup.py', 'open', app)
        time.sleep(1.2)

    def ui(self, app, *cmd):
        window = self.device.shell('dumpsys', 'window')
        if not any('mCurrentFocus=' in l and DRIVERS[app]['package'] + '/' in l for l in window.splitlines()):
            raise RuntimeError('Unexpected foreground while operating ' + app)
        self.device.input(cmd[0], list(cmd[1:]))
        time.sleep(.9)

    def labels(self):
        # A dump can be killed after writing some XML. Read a new stream each
        # time, without leaving a shared file or repeating the preceding tap.
        for attempt in range(3):
            try:
                stream = self.device.adb('shell', '-tt', 'uiautomator', 'dump', '/dev/tty')
                xml = stream[stream.index(b'<?xml'):stream.index(b'</hierarchy>') + len(b'</hierarchy>')]
                if len(xml) > 4 << 20 or b'<!' in xml:
                    raise ValueError('Unexpected UI hierarchy')
                tree = ElementTree.fromstring(xml)
                if tree.tag != 'hierarchy':
                    raise ValueError('Expected a UI hierarchy')
                return {n.get('text'): n.get('bounds') for n in tree.iter('node') if n.get('text')}
            except (RuntimeError, ValueError, ElementTree.ParseError) as exc:
                if attempt == 2:
                    raise RuntimeError('Could not read a fresh UI hierarchy') from exc
                time.sleep(.75)

    def shot(self, name):
        self.invoke('setup.py', 'screen', name + '.png')
        return self.folder / (name + '.png')

    def create(self, name):
        self.ui(MUSIC, 'tap', 675, 2214)
        self.ui(MUSIC, 'tap', 243, 608)
        self.ui(MUSIC, 'text', name)
        self.ui(MUSIC, 'tap', 723, 1401)

    def like(self, transfer):
        self.ui(SONORA, 'tap', 343, 2103)
        if transfer:
            data = subprocess.check_output(['tesseract', self.shot('source'), 'stdout', '--psm',
                                            '11', '-l', 'eng', 'tsv'], text=True)
            rows = csv.DictReader(io.StringIO(data), delimiter='\t')
            title = ' '.join(r['text'] for r in rows if r['level'] == '5' and 925 < int(r['top']) < 1030)
        self.ui(SONORA, 'tap', 322, 1790)
        if transfer:
            self.focus(MUSIC)
            self.create(title)
        self.shot('positive')
        self.check('positive', True)
        if transfer:
            self.focus(SONORA)
        self.ui(SONORA, 'tap', 322, 1790)
        self.check('undone', False)

    def shopping(self, note):
        self.ui(AMAZON, 'tap', 385, 219)
        self.ui(AMAZON, 'text', 'Sony' if note else 'ball')
        self.ui(AMAZON, 'enter')
        time.sleep(.6)
        if not note:
            self.ui(AMAZON, 'tap', 90, 842)
            if 'Under Development...' not in self.labels():
                raise RuntimeError('List shortcut changed. Recheck expected behavior.')
            self.check('shortcut', False)
            self.ui(AMAZON, 'back')
            self.ui(AMAZON, 'tap', 740, 520)
            self.ui(AMAZON, 'swipe', 520, 2095, 520, 555, 640)
            box = self.labels()['Add to Cart']
            x, y, x2, y2 = map(int, re.findall(r'\d+', box))
            self.ui(AMAZON, 'tap', (x + x2) // 2, (y + y2) // 2)
        else:
            labels = self.labels()
            if 'Color: Black' not in labels or not any('Sony WH-1000XM5' in t for t in labels):
                raise RuntimeError('Cannot identify Sony product in the UI')
            prices = [k[1:] for k in labels if re.fullmatch(r'\$\d+\.\d\d', k)]
            if len(prices) != 1:
                raise RuntimeError('Ambiguous price')
            self.shot('source')
            self.focus(WECHAT)
            def tap_label(text):
                for _ in range(4):
                    labels = self.labels()
                    if text in labels:
                        break
                    time.sleep(1)
                if text not in labels:
                    self.shot('unexpected-ui')
                    raise RuntimeError('Missing button or chat ' + text)
                x, y, x2, y2 = map(int, re.findall(r'\d+', labels[text]))
                self.ui(WECHAT, 'tap', (x + x2) // 2, (y + y2) // 2)
            self.ui(WECHAT, 'swipe', 541, 1812, 556, 640, 592)
            tap_label('文件传输助手')
            self.ui(WECHAT, 'tap', 356, 2300)
            self.ui(WECHAT, 'text', 'Sony WH-1000XM5 ' + prices[0] + ' USD')
            # The offline WebView keeps the send button underneath the on-screen keyboard.
            if 'mInputShown=true' in self.device.shell('dumpsys', 'input_method'):
                self.ui(WECHAT, 'back')
            tap_label('发送')
        self.shot('positive')
        self.check('positive', True)

    def run(self, key, instruction_lang='zh'):
        self.folder = self.root / key
        if key in ORIGINALS:
            app, task = ORIGINALS[key]
            write_pair({'apps': [app], 'mai_task': task}, self.folder)
        elif key == 'email':
            root = Path(__file__).resolve().parents[1] / 'examples/mark-email-read'
            raw = json.loads((root / 'selection.json').read_bytes())
            write_pair(raw, self.folder, judge=(root / 'judge.py').read_text(encoding='utf-8'))
        else:
            write_pair({'example': key, 'instruction_lang': instruction_lang}, self.folder)
        self.invoke('setup.py', *self.options)
        self.check('no-op', False)
        if key in ('music-handoff', 'like-current'):
            if key == 'music-handoff':
                self.focus(SONORA)
            self.like(key == 'music-handoff')
        elif key in ('price-note', 'add-ball'):
            if key == 'price-note':
                self.focus(AMAZON)
            self.shopping(key == 'price-note')
        elif key == 'bill-search':
            app = 'mobilegym-plusplus/alipay'
            for x, y in [(968, 2299), (227, 726), (408, 218)]:
                self.ui(app, 'tap', x, y)
            self.ui(app, 'text', 'GitHub')
            self.ui(app, 'enter')
            self.shot('positive')
            self.check('positive', True)
        elif key == 'create-playlist':
            self.create('MTBTrial')
            self.shot('positive')
            self.check('positive', True)
        elif key == 'archive':
            self.ui(MAIL, 'tap', 540, 1294)
            self.ui(MAIL, 'tap', 559, 224)
            self.ui(MAIL, 'tap', 705, 1974)
            self.shot('positive')
            self.check('positive', True)
        elif key == 'grid':
            answer = '3 r1c3 r2c2 r2c6'
            self.check('answer-without-check', False, '--answer', answer)
            self.ui(GRID, 'tap', 666, 1932)
            self.check('no-answer', False)
            self.shot('positive')
            self.check('reference-answer', True, '--answer', answer)
        elif key == 'email':
            self.ui(EMAIL, 'tap', 510, 1190)
            self.shot('positive')
            self.check('positive', True)
        elif key == 'answer':
            self.check('wrong-answer', False, '--answer', '18')
            self.check('reference-answer', True, '--answer', '27')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--output', type=Path, required=True, help='A new folder outside the checkout')
    cli.add_argument('--offline', action='store_true')
    cli.add_argument('--instruction-lang', choices=('zh', 'en'), default='zh', help='Instruction for the six built-in examples')
    cli.add_argument('--reset', action='store_true', help='Clear only the listed test apps in this disposable AVD')
    supported = ['music-handoff', 'like-current', 'price-note', 'add-ball', 'bill-search', 'create-playlist']
    cli.add_argument('cases', choices=[*supported, *ORIGINALS, 'email'], nargs='+',
                     help='For the four newer cross-source examples use tools/check_showcase_android.py')
    args = cli.parse_args()
    replay = Replay(args)
    for key in args.cases:
        replay.run(key, args.instruction_lang)


if __name__ == '__main__':
    main()
