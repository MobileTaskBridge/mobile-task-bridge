"""Verify fixed variants and their exported judges. --write records reviewed changes."""
import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtb.catalog import DATA, EXAMPLES, records
from mtb.export import choose, scripts
from mtb.local_web import BUNDLED
from mtb.samples import GROUPS, SAMPLES, TESTED_MAI, inspect_sample, sample_index, tested_tasks


def export_report():
    """Compare physical CLI exports with the explicit selection + judge, without a device."""
    def run(*args):
        result = subprocess.run(
            [sys.executable, '-B', '-X', 'utf8', *args], cwd=ROOT, timeout=45,
            check=True, stdout=subprocess.PIPE,
        )
        return json.loads(result.stdout)

    visible = sample_index()
    if [s['id'] for s in visible] != list(SAMPLES):
        raise ValueError('One or more samples are not visible')
    def check(key, args, raw, judge=None):
        spec = choose(raw)
        ids = [app['id'] for app in spec['apps']]
        requires_local = any(records()[app]['requires_local'] for app in ids)
        expected = scripts(raw, judge=judge)
        folder = Path(tmp) / key
        result = run('-m', 'mtb', 'export', *args, '--out', str(folder))
        if result['evaluator'] != (key if judge else spec['example']) or result['apps'] != ids:
            raise ValueError('Incorrect export metadata: ' + key)
        if {p.name for p in folder.iterdir()} != {'setup.py', 'evaluator.py'}:
            raise ValueError('Unexpected files: ' + key)
        hashes = {}
        for name, text in expected.items():
            data = (folder / name).read_bytes()
            if data != text.encode('utf-8'):
                raise ValueError('Export does not match the explicit inputs: ' + key)
            hashes[name] = hashlib.sha256(data).hexdigest()
        brief = run(str(folder / 'setup.py'), 'describe')
        if (brief['task'] != spec['task'] or brief['evaluator'] != ('user-supplied' if judge else 'included')
                or [app['id'] for app in brief['apps']] != ids
                or any(app['requires_local'] for app in brief['apps']) != requires_local):
            raise ValueError('Unexpected setup description: ' + key)
        return dict(id=key, apps=ids, export_args=args, requires_local=requires_local, sha256=hashes)

    results, shortcuts = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for key in SAMPLES:
            info, raw, rule = inspect_sample(key)
            row = check(key, ['--sample', key], raw, rule)
            results.append(dict(row, fingerprint=info['fingerprint']))
        for key in EXAMPLES:
            shortcuts.append(check('example/' + key, ['--example', key, '--instruction-lang', 'en'],
                                   {'example': key, 'instruction_lang': 'en'}))
        for item in TESTED_MAI:
            app, task = item['app'], item['id']
            shortcuts.append(check('mai/' + task, ['--app', app, '--mai-task', task],
                                   {'apps': [app], 'mai_task': task}))
    versions = {app for row in results + shortcuts for app in row['apps']}
    # Case-only downloads use mtb.cases and do not change this report's fixed configurations.
    cases = {key for key in BUNDLED if any(t['kind'] == 'case' for t in tested_tasks(key))}
    if versions | cases != {key for key, row in records().items() if row['stage'] == 'verified'}:
        raise ValueError('Check version links and Android test coverage')
    return dict(python=platform.python_version(), selections=len(results),
                instructions=len({s['task'] for s in visible}), public=len(sample_index(public_only=True)),
                versions=len({a for s in results for a in s['apps']}), exports=results,
                shortcuts=shortcuts, all_versions=len(versions))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--report', action='store_true', help='Check actual CLI exports and print their hashes as JSON')
    mode.add_argument('--write', action='store_true', help='Update the pin file after reviewing and testing the changes')
    args = parser.parse_args()
    pins, instructions = {}, {}
    pairs = set()
    for key in SAMPLES:
        info, raw, rule = inspect_sample(key)
        group = info['group']
        if instructions.setdefault(group, info['task']) != info['task']:
            raise ValueError('Variants have different instructions: ' + group)
        identity = (info['task'], tuple(info['apps']))
        if identity in pairs:
            raise ValueError('Duplicate sample: ' + key)
        pairs.add(identity)
        scripts(raw, judge=rule)
        pins[key] = info['fingerprint']
    if set(instructions) != set(GROUPS):
        raise ValueError('Missing fixed task')
    path = DATA / 'sample-lock.json'
    if args.write:
        path.write_text(json.dumps(pins, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    if json.loads(path.read_bytes()) != pins:
        raise ValueError('Verify the changed examples, judges and app versions before updating sample-lock.json')
    if args.report:
        print(json.dumps(export_report(), indent=2))
        return
    print(f'{len(instructions)} fixed instructions, {len(pairs)} tested selections, all inputs match.')


if __name__ == '__main__':
    main()
