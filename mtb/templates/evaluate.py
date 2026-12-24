"""Evaluate the *current* state. No initialization is performed by this file."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys


def paired_setup():
    path = Path(__file__).resolve().with_name('setup.py')
    spec = importlib.util.spec_from_file_location('_mtb_local_setup', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if module.EXPORT_ID != EXPORT_ID:
        raise ValueError('Wrong setup.py. Keep the two files from the same export together.')
    return module


def evaluate(args, bridge):
    if args.capture_only and (not args.save or args.replay or args.answer is not None):
        raise ValueError('Use --capture-only together with --save FILE on the device.')
    if args.replay:
        evidence = json.loads(args.replay.read_bytes())
        if evidence.get('id') != EXPORT_ID:
            raise ValueError('Captured evidence belongs to a different task')
    else:
        evidence = bridge.capture(args, EXPORT_ID, bridge.SPEC)
    if args.save:
        with args.save.open('x', encoding='utf-8') as f:
            json.dump(evidence, f, ensure_ascii=False)
    before, after = evidence['before'], evidence['after']
    for app in bridge.SPEC['apps']:
        key = app['id']
        if not isinstance(before[key], dict) or not isinstance(after[key], dict):
            raise ValueError('Invalid snapshot for ' + key)
        if app['driver'] == 'scale_web':
            bridge.check_scale_web_snapshot(app, before[key])
            bridge.check_scale_web_snapshot(app, after[key])
            if before[key]['pageStart'] != after[key]['pageStart']:
                raise ValueError('ScaleWoB document changed. Reinitialize and rerun the task.')
        if app['driver'] in ('maigym', 'mobilegym') and not before[key].get('epoch'):
            raise ValueError('Missing WebView epoch for ' + key)
        if before[key].get('epoch') and before[key]['epoch'] != after[key].get('epoch'):
            raise ValueError('WebView process changed. Reinitialize and rerun the task.')
    if args.capture_only:
        return {'status': 'captured', 'mode': 'device', 'passed': None, 'score': None}
    checks = judge(before, after, args.answer, bridge, args.cache.expanduser().resolve())
    if not isinstance(checks, dict) or not checks or any(
            not isinstance(k, str) or not k.strip() or type(ok) is not bool for k, ok in checks.items()):
        raise ValueError('judge must return a nonempty dictionary of named boolean checks')
    passed = all(checks.values())
    return {'status': 'pass' if passed else 'fail', 'passed': passed, 'score': int(passed),
            'checks': checks, 'mode': 'replay' if args.replay else 'device'}


def main():
    try:
        bridge = paired_setup()
        parser = argparse.ArgumentParser(description=__doc__)
        bridge.runtime_flags(parser)
        parser.add_argument('--capture-only', action='store_true', help='Collect a snapshot without a score')
        parser.add_argument('--answer', help='Optional final answer for an answer-based task')
        parser.add_argument('--save', type=Path, help='Save private before/after JSON for local debugging')
        parser.add_argument('--replay', type=Path, help='Offline scoring of saved evidence. Does not use adb.')
        args = parser.parse_args()
        result = evaluate(args, bridge)
    except Exception as exc:
        result = {'status': 'invalid', 'passed': None, 'score': None,
                  'error': str(exc) or type(exc).__name__}
    print(json.dumps(result, ensure_ascii=False))
    return {'pass': 0, 'fail': 1, 'invalid': 2, 'captured': 0}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
