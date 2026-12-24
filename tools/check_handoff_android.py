"""Exercise an exported music-handoff pair in isolation on an empty disposable Android emulator."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb.compare import compare
from mtb.export import scripts
from mtb.runtime.android import Device


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--instruction-lang', choices=['zh', 'en'], default='zh',
                     help='Match the instruction language of the exported script pair')
    cli.add_argument('--pair', required=True, type=Path, help='The two unmodified music-handoff files')
    cli.add_argument('--output', required=True, type=Path, help='New private folder for local screenshots and captures')
    cli.add_argument('--reset', required=True, action='store_true', help='Allow reset of these two apps at the end')
    args = cli.parse_args()
    device = Device(args.serial)
    name = device.adb('emu', 'avd', 'name').splitlines()[0].decode()
    if (not re.fullmatch('MTB_[a-f0-9]{10}', name)
            or '1080x2400' not in device.shell('wm', 'size').splitlines()[-1]
            or '480' not in device.shell('wm', 'density').splitlines()[-1]):
        raise RuntimeError('Use a new AVD from python3 -m mtb emulator at 1080x2400, 480 dpi')
    env = dict(os.environ, ANDROID_SERIAL=args.serial)
    results = {'example': 'music-handoff', 'files': {}, 'verdicts': []}
    folder = args.output.resolve()
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    selection = {'example': 'music-handoff', 'instruction_lang': args.instruction_lang}
    for filename, expected in scripts(selection).items():
        raw = (args.pair / filename).read_bytes()
        if raw != expected.encode('utf-8'):
            raise ValueError('Export from this checkout, without editing ' + filename)
        (folder / filename).write_bytes(raw)
        results['files'][filename] = hashlib.sha256(raw).hexdigest()

    def call(*args_, code=0):
        if (device.adb('emu', 'avd', 'name').splitlines()[0].decode() != name
                or device.shell('settings', 'get', 'global', 'airplane_mode_on') != '1'
                or device.shell('settings', 'get', 'global', 'wifi_on') == '1'):
            raise RuntimeError('AVD identity or network setting changed')
        proc = subprocess.run([sys.executable, '-I', '-B', *args_], env=env, cwd=folder,
                              stdout=subprocess.PIPE, timeout=240)
        if proc.returncode != code:
            raise RuntimeError(proc.stdout.decode('utf-8', 'replace')[:300])
        return json.loads(proc.stdout)

    def check(stage, expected):
        dest = stage + '.json'
        actual = call('evaluator.py', '--save', dest, code=int(not all(expected)))
        replay = call('evaluator.py', '--replay', dest, code=int(not all(expected)))
        checks = dict(zip(('liked_only_current', 'one_playlist_named_after_initial_song'), expected))
        if (actual['checks'] != checks or actual['score'] != int(all(expected)) or
                replay != dict(actual, mode='replay')):
            raise RuntimeError('Unexpected result at ' + stage)
        results['verdicts'].append(dict(actual, stage=stage, replay_agrees=True))
        print(stage, actual['status'], file=sys.stderr, flush=True)

    def ui(op, *args_):
        call('setup.py', op, *map(str, args_))
        time.sleep(1.4 if op == 'open' else .8)

    # No reset at the start. A previous installation must not be silently overwritten.
    call('setup.py', 'prepare', '--offline')
    call('setup.py', 'init', '--offline')
    check('no-op', [False, False])
    ui('open', 'maigym/sonora_music')
    ui('tap', 343, 2103)
    ui('screen', 'source.png')
    text = subprocess.check_output(['tesseract', 'source.png', 'stdout', '--psm', '11', '-l', 'eng', 'tsv'],
                                   cwd=folder, text=True, timeout=30)
    rows = csv.DictReader(io.StringIO(text), delimiter='\t')
    title = ' '.join(r['text'] for r in rows if r['level'] == '5' and 925 < int(r['top']) < 1030)
    if not re.fullmatch('[A-Za-z0-9 ]{2,60}', title):
        raise RuntimeError('Check source.png for an overlay or a changed layout.')
    ui('tap', 322, 1790)
    check('only-like', [True, False])
    ui('open', 'digiworld/music')
    ui('tap', 675, 2214)
    ui('tap', 243, 608)
    ui('text', title)
    ui('tap', 723, 1401)
    ui('screen', 'destination.png')
    check('both', [True, True])
    call('setup.py', 'init', '--offline', '--reset')
    check('reset', [False, False])
    results['initial_vs_reset'] = compare(folder / 'no-op.json', folder / 'reset.json')
    results.update(api=device.sdk, init_offline=True, python_isolated=True, title_from='GUI OCR')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    run()
