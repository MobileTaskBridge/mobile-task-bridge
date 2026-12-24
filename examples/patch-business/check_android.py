"""Run from the exported pair on an empty or dedicated mtb emulator at 1080x2400."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


APP = 'mobilegym-plusplus/notes'
PACKAGE = 'org.mtb.mobilegym.notes.customseed'


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def adb(*args):
    return subprocess.check_output(['adb', '-s', os.environ['ANDROID_SERIAL'], *args],
                                   timeout=20, encoding='utf-8').strip()


def run(script, *args, expected=0):
    result = subprocess.run([sys.executable, script, *map(str, args)], stdout=subprocess.PIPE,
                            encoding='utf-8', timeout=240)
    require(result.returncode == expected, result.stdout[:500])
    return json.loads(result.stdout)


def sha(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def main():
    require(re.fullmatch(r'emulator-\d+', os.environ.get('ANDROID_SERIAL', '')),
            'Set ANDROID_SERIAL to the disposable mtb emulator')
    require(re.fullmatch(r'MTB_[0-9a-f]{10}', adb('emu', 'avd', 'name').splitlines()[0])
            and adb('shell', 'settings', 'get', 'global', 'airplane_mode_on') == '1'
            and adb('shell', 'pm', 'list', 'packages', '-3') in ('', 'package:' + PACKAGE),
            'Expected a dedicated offline mtb emulator')
    require(adb('shell', 'wm', 'size') == 'Physical size: 1080x2400'
            and adb('shell', 'wm', 'density') == 'Physical density: 480',
            'Run the manual procedure for other displays')
    apps = run('setup.py', 'describe')['apps']
    require(len(apps) == 1 and apps[0]['id'] == APP and apps[0]['package'] == PACKAGE
            and [e['id'] for e in apps[0]['extensions']] == [APP + '/duplicate-text'],
            'Check the example export')
    traces = Path('copy-evidence')
    traces.mkdir()
    report = dict(api=adb('shell', 'getprop', 'ro.build.version.sdk'), version=apps[0]['version'],
                  extension=apps[0]['extensions'][0]['digest'], initializer=apps[0]['initializer']['sha256'],
                  scripts={k: sha(k) for k in ('setup.py', 'evaluator.py')}, checks=[])

    def reset():
        run('setup.py', 'init', '--offline', '--reset')
        time.sleep(1)

    def check(stage, copies, goal=False):
        snapshot = traces / (stage + '.json')
        live = run('evaluator.py', '--save', snapshot, expected=int(not goal))
        replay = run('evaluator.py', '--replay', snapshot, expected=int(not goal))
        require(live.pop('mode') == 'device' and replay.pop('mode') == 'replay'
                and live == replay and live['passed'] is goal, f'Unexpected grade for {stage}')
        data = json.loads(snapshot.read_text(encoding='utf-8'))
        start = data['before'][APP]['app']['notes']
        end = data['after'][APP]['app']['notes']
        old = {n['id'] for n in start}
        added = sorted(n['title'] for n in end if n['id'] not in old)
        require(added == sorted(name + ' (copy)' for name in copies)
                and live['checks']['originals_unchanged'] and live['checks']['todos_unchanged'],
                f'Wrong operation at {stage}')
        report['checks'].append(dict(stage=stage, added=added, score=live['score'],
                                     checks=live['checks'], replay_equal=True, snapshot_sha256=sha(snapshot)))

    def gesture(*args):
        run('setup.py', *args)
        time.sleep(.65)

    def duplicate(*selection):
        first = {'park': (260, 900), 'rain': (760, 900), 'old': (260, 1340)}
        selected = {'park': (260, 430), 'rain': (760, 430), 'old': (260, 860)}
        x, y = first[selection[0]]
        gesture('swipe', x, y, x, y, 850)
        for key in selection[1:]:
            gesture('tap', *selected[key])
        gesture('tap', 110, 2275)

    reset()
    check('untouched', [])
    duplicate('park')
    check('partial', ['Park day'])
    reset()
    duplicate('park', 'old')
    check('wrong-target', ['Park day', 'Park day old'])
    reset()
    duplicate('park', 'rain')
    check('correct', ['Park day', 'Rain plan'], True)
    reset()
    duplicate('rain', 'park')
    check('reverse', ['Park day', 'Rain plan'], True)
    reset()
    check('reset', [])
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
