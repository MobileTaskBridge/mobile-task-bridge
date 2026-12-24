"""Initialize and inspect a version-locked Android test episode."""
from __future__ import annotations
from .gma_android import is_gma_driver

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import time

from .android import Device
from .local_web import check_local_snapshot
from .patches import extension_info
from .initializer import run_initializer
from .assets import atomic_bytes, digest, get_asset, note
from .mai import grade_mai, read_mai_task
from .probes import database_summary, digi_restore, snapshot
from .rules import cart_counts, chat_messages, one_playlist, searched
from .webbuild import build_web
from .phoneworld import build_phoneworld


def runtime_flags(parser):
    parser.add_argument('--serial', default=os.getenv('ANDROID_SERIAL'), help='adb serial, or set ANDROID_SERIAL')
    parser.add_argument('--test-device', action='store_true', help='Explicitly allow a dedicated physical test device')
    parser.add_argument('--cache', type=Path, default=Path(os.environ.get(
        'MTB_CACHE', Path.home() / '.cache' / 'mobile-task-bridge')), help='Shared host cache for locked inputs')
    parser.add_argument('--state-dir', type=Path, default=Path(__file__).resolve().parent / '.mtb-runs',
                        help='Private host directory for baselines and current database copies')


def dump_json(obj):
    print(json.dumps(obj, ensure_ascii=False, allow_nan=False), flush=True)


def host_files(plan, cache):
    return {role: cache / 'blobs' / info['sha256'] for role, info in plan['files'].items()}


def native_artifact(plan, abi):
    if abi in plan.get('variants', {}):
        return plan['variants'][abi]
    if abi and plan.get('abis') and abi not in plan['abis']:
        raise ValueError(f"{plan['id']} has no locked APK for {abi}")
    return plan['files']['apk']


def prepare(args, spec, templates, device_abi=None):
    cache = args.cache.expanduser().resolve()
    packages, files = {}, {}
    if {'gma_mall', 'gma_xiaoshiliu'}.issubset(p['driver'] for p in spec['apps']):  # gma_mall
        from .gma_media import gma_preload_media
        gma_preload_media(cache, ['mall', 'xiaoshiliu'], args.offline)  # gma_mall
    for plan in spec['apps']:
        key, pkg = plan['id'], plan['package']
        assets = files[key] = {}
        inputs = dict(plan['files'])
        if plan['driver'] == 'native':
            abi = device_abi or getattr(args, 'abi', None)
            inputs['apk'] = native_artifact(plan, abi)
            if not abi:
                # A portable offline cache should cover every locked architecture.
                inputs.update({'apk-' + arch: info for arch, info in plan.get('variants', {}).items()})
        if plan.get('restore'):
            inputs.update(plan['seed'])
        for role, meta in inputs.items():
            assets[role] = get_asset(meta, cache, args.offline)
        if plan.get('mai_task'):
            read_mai_task(plan, assets, plan['mai_task'])
        if pkg not in packages:
            if plan['driver'] == 'phoneworld':
                path = build_phoneworld(plan, cache, templates, args.offline, args.phoneworld_src)
            elif is_gma_driver(plan['driver']):  # gma
                from .gma_android import gma_build
                path = gma_build(plan, cache, assets['wrapper'], args.offline)  # gma
            elif plan['driver'] == 'taodian':  # taodian
                from .taodian import build_taodian
                path = build_taodian(plan, cache, templates, args.offline)  # taodian
            else:
                source = args.scalewob_dir if plan['driver'] == 'scale_web' else args.mobilegym_src
                if plan.get('gym_family') == 'mobilegym':
                    source = args.original_src
                if plan.get('gym_family') == 'foldmobilegym':
                    source = Path(args.foldmobilegym_src) / 'foldmobilegym' if args.foldmobilegym_src else None
                path = assets.get('apk') or build_web(plan, assets, cache, templates, args.offline, source,
                                                      getattr(args, 'scalewob_cert_sha256', None))
            packages[pkg] = {'path': path, 'sha256': digest(path), 'native': plan['driver'] in ('native', 'phoneworld')}
            if plan['driver'] == 'mw_mail':  # mw_mail
                packages[pkg]['native'] = True  # mw_mail
            if is_gma_driver(plan['driver']):  # gma
                packages[pkg]['native'] = True  # gma
    return packages, files


def describe(spec, files=None):
    text = spec['task']
    if files:
        for p in spec['apps']:
            if p.get('mai_task') and spec['example'] == 'mai-task':
                text = read_mai_task(p, files[p['id']], p['mai_task'])['instruction']
    return dict(task=text, example=spec['example'], focus=spec['focus'],
                apps=[dict(id=p['id'], package=p['package'], version=p['version'],
                           **({'local_pin': p['local_pin']} if 'local_pin' in p else {}),  # local-web
                           **({'extensions': extension_info(p)} if p.get('extensions') else {}),  # local-extension
                           **({'initializer': p['initializer']} if 'initializer' in p else {}),  # initializer
                           observe=p['observe'], restore=p.get('restore'), acquisition={'phoneworld': 'research_source', 'scale_web': 'official_freeze'}.get(p['driver']),
                           requires_local=False)
                      for p in spec['apps']],
                evaluator='user-supplied' if spec.get('custom_rule') else (
                    'custom' if spec['example'] is None else 'included'))


def run_dir(args, identifier):
    machine = hashlib.sha256((args.serial or '').encode('utf-8')).hexdigest()[:16]
    return args.state_dir.expanduser().resolve() / identifier / machine


def validate_initial(spec, before, files):
    kind = spec['example']
    for plan in spec['apps']:
        key = plan['id']
        state = before[key]
        if plan['driver'] == 'taodian':  # taodian
            from .taodian import check_taodian_initial
            check_taodian_initial(state)  # taodian
        if plan.get('mai_task'):
            if state['actions'] or state['events']:
                raise ValueError('Unexpected MAI event history at initialization')
            initial = grade_mai(plan, files[key], plan['mai_task'], state)
            if initial['passed']:
                raise ValueError('Task is already solved in the initial MAI state')
        if plan.get('restore'):
            original = database_summary(files[key]['default.db'], key == 'digiworld/music', plan['observe'])
            if any(state[k] != v for k, v in original.items()):
                raise ValueError('Restored data does not match the selected table baseline: ' + key)
    if kind in ('create-playlist', 'music-handoff'):
        music = before['digiworld/music']
        name = (before['maigym/sonora_music']['state']['derived']['nowPlaying']
                if kind == 'music-handoff' else spec['parameter'])
        one_playlist(music, music, name)
    if kind == 'bill-search':
        initial = before['mobilegym-plusplus/alipay']
        if initial['active'] != 'alipay' or not initial['app']['transferRecords']:
            raise ValueError('Alipay not initialized')
        searched(initial, initial, spec['parameter'])
    if kind == 'add-ball':
        qty = cart_counts(before['appsim/amazon'])
        if (len(qty), sum(qty.values()), qty['prod_012']) != (12, 13, 0):
            raise ValueError('Unexpected Amazon starting cart')
    if kind == 'price-note':
        chat_messages(before['scalewob/wechat'])


def require_record(args, identifier, device):
    folder = run_dir(args, identifier)
    path = folder / 'initial.json'
    if not path.is_file():
        raise ValueError('No initialized episode for this script and serial. Run setup.py first.')
    record = json.loads(path.read_bytes())
    if record['id'] != identifier or record['serial'] != device.serial:
        raise ValueError('Different task or Android device')
    device.verify_run(record)
    for state in record['before'].values():
        if 'database' in state and digest(folder / state['database']) != state['sha256']:
            raise ValueError('The initial database changed')
    return folder, record


def initialize(args, identifier, spec, templates):
    if any(is_gma_driver(p['driver']) for p in spec['apps']) and not hasattr(args, '_gma_cleanup'):  # gma
        from .gma_android import gma_backend_init
        return gma_backend_init(initialize, args, identifier, spec, templates, run_dir(args, identifier))  # gma
    device = Device(args.serial, args.test_device)
    apps = spec['apps']
    for plan in apps:
        if plan.get('min_sdk', 0) > device.sdk:
            raise ValueError(f"{plan['id']} needs Android API {plan['min_sdk']} or higher")
    abi = None
    if any(p['driver'] == 'native' for p in apps):
        abi = device.shell('getprop', 'ro.product.cpu.abi')
        if not abi or (args.abi and args.abi != abi):
            raise ValueError('Device ABI missing or different from --abi')
    packages, files = prepare(args, spec, templates, abi)
    directory = run_dir(args, identifier)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    run = secrets.token_hex(16)
    if hasattr(args, '_gma_cleanup'):  # gma
        from .gma_android import gma_preflight
        gma_preflight(device, args, directory)  # gma
    device.provision(packages, args.reset)
    for pkg in packages:
        device.mark(pkg, run)
    if hasattr(args, '_gma_cleanup'):  # gma
        from .gma_android import gma_connect
        gma_connect(device, args, directory, run)  # gma
    before = {}
    ordered = sorted(apps, key=lambda p: p['id'] == spec['focus'])
    for plan in ordered:
        key = plan['id']
        note('Initializing ' + key)
        initial = None
        if plan['driver'] == 'mw_mail':  # mw_mail
            from .mw_mail import mw_mail_write
            mw_mail_write(device, plan)  # mw_mail
        device.launch(plan)
        if is_gma_driver(plan['driver']):  # gma
            from .gma_android import gma_ready
            gma_ready(device, plan)  # gma
        time.sleep(2.2)
        if plan.get('restore'):
            digi_restore(device, plan, files[key])
        if plan.get('mai_task'):
            t = read_mai_task(plan, files[key], plan['mai_task'])
            if t.get('init'):
                initial = {'seed': t['seed'], **t['init']}
        before[key] = snapshot(device, plan, directory, 'initial', initial)
        if is_gma_driver(plan['driver']):  # gma
            from .gma_android import gma_pair
            gma_pair(before[key], before[key], plan)  # gma
            if before[key]['epoch'] != run:  # gma
                raise RuntimeError('GMA backend belongs to a different run')  # gma
        if 'initializer' in plan:  # initializer
            before[key] = run_initializer(device, plan, directory, before[key], templates['initializer'])  # initializer
    validate_initial(spec, before, files)
    record = dict(id=identifier, serial=device.serial, run=run, before=before,
                  packages={p: v['sha256'] for p, v in packages.items()})
    device.verify_run(record, check_apk=False)
    atomic_bytes(directory / 'initial.json', json.dumps(record, ensure_ascii=False).encode())
    return dict(status='ready', serial=device.serial, run=run, **describe(spec, files))


def taodian_pair(plan, previous, current):  # taodian
    for data in (previous, current):  # taodian
        from .taodian import check_taodian_snapshot
        check_taodian_snapshot(plan, data)  # taodian
    from .taodian import check_taodian_initial
    check_taodian_initial(previous)  # taodian
    if previous['profile'] != current['profile']:  # taodian
        raise ValueError('Taodian profile changed. Initialize again.')  # taodian
def capture(args, identifier, spec):
    device = Device(args.serial, args.test_device)
    folder, record = require_record(args, identifier, device)
    if set(record['packages']) != {p['package'] for p in spec['apps']}:
        raise ValueError('Inconsistent package list in saved run')
    current = {}
    # Check UI focus before any probe that might switch apps. Read volatile WebViews next.
    def order(plan):
        if 'ui:visible' in plan.get('observe', ()):
            return 0
        return 2 if plan['driver'] == 'digiworld' else 1

    for plan in sorted(spec['apps'], key=order):
        key = plan['id']
        if plan['driver'] == 'mw_mail':  # mw_mail
            current[key] = snapshot(device, plan, folder, 'current')  # mw_mail
            previous = record['before'][key]  # mw_mail
            from .mw_mail import mw_mail_check
            mw_mail_check(plan, previous, current[key])  # mw_mail
            continue  # mw_mail
        if plan['driver'] == 'taodian':  # taodian
            if not device.shell('pidof', plan['package'], check=False):  # taodian
                device.launch(plan)  # taodian
            current[key] = snapshot(device, plan, folder, 'current')  # taodian
            previous = record['before'][key]  # taodian
            taodian_pair(plan, previous, current[key])  # taodian
            continue  # taodian
        if is_gma_driver(plan['driver']):  # gma
            current[key] = snapshot(device, plan, folder, 'current')  # gma
            previous = record['before'][key]  # gma
            from .gma_android import gma_pair
            gma_pair(previous, current[key], plan)  # gma
            continue  # gma
        if plan['driver'] == 'local_web':  # local-web
            current[key] = snapshot(device, plan, folder, 'current')  # local-web
            previous = record['before'][key]  # local-web
            check_local_snapshot(plan, previous)  # local-web
            if any(previous[k] != current[key][k] for k in ('epoch', 'pageStart')):  # local-web
                raise RuntimeError('Local WebView changed during this episode: ' + key)  # local-web
            continue  # local-web
        if plan.get('observe') or plan.get('restore') or plan['driver'] in ('maigym', 'mobilegym', 'phoneworld', 'scale_web'):
            current[key] = snapshot(device, plan, folder, 'current')
        else:
            current[key] = {}
        previous = record['before'][key]
        if plan['driver'] == 'scale_web' and previous.get('pageStart') != current[key].get('pageStart'):
            raise RuntimeError('WebView document reloaded during this episode: ' + key)
        if previous.get('epoch') and previous['epoch'] != current[key].get('epoch'):
            raise RuntimeError('WebView restarted during this episode: ' + key)
    device.verify_run(record, check_apk=False)
    return {'id': identifier, 'before': record['before'], 'after': current}


def gui(args, identifier, spec):
    device = Device(args.serial, args.test_device)
    require_record(args, identifier, device)
    op, values = args.operation, args.values
    if op == 'open':
        target = next((p for p in spec['apps'] if [p['id']] == values), None)
        if not target:
            raise ValueError('Use open with one selected implementation ID')
        device.launch(target)
    elif op == 'screen':
        if len(values) != 1:
            raise ValueError('Pass a new PNG filename to screen')
        device.screenshot(values[0])
    else:
        if op in ('tap', 'swipe', 'text', 'enter', 'back'):
            windows = device.shell('dumpsys', 'window')
            if not any('mCurrentFocus=' in line and any(p['package'] + '/' in line for p in spec['apps'])
                       for line in windows.splitlines()):
                raise ValueError('Open a selected test app before sending input.')
        device.input(op, values)
    return dict(status='ok', operation=op)


def setup_main(identifier, spec, templates):
    cli = argparse.ArgumentParser(description='Prepare a locked task or operate its dedicated Android test device.')
    cli.add_argument('operation', nargs='?', default='init',
                     choices=['describe', 'prepare', 'init', 'open', 'screen', 'tap', 'swipe', 'text',
                              'stop',  # gma
                              'back', 'enter', 'home'])
    cli.add_argument('values', nargs='*', help='Implementation ID, screenshot path, or input arguments')
    runtime_flags(cli)
    cli.add_argument('--offline', action='store_true', help='Use cached or explicitly supplied inputs only')
    cli.add_argument('--reset', action='store_true', help='Clear data for matching installed test packages.')
    cli.add_argument('--scalewob-dir', default=os.getenv('MTB_SCALEWOB_DIR'),
                     help='Optional authorized local root of official ScaleWoB page directories')
    cli.add_argument('--scalewob-cert-sha256',
                     help='Independently trusted ScaleWoB leaf certificate digest for expiration only. '
                          'All page hashes are still mandatory.')
    cli.add_argument('--abi', choices=['arm64-v8a', 'x86_64', 'armeabi-v7a', 'x86'],
                     help='Prepare only this native ABI. Init detects the device ABI automatically.')
    cli.add_argument('--phoneworld-src', default=os.getenv('MTB_PHONEWORLD_SRC'),
                     help='Optional pinned PhoneWorld source directory (non-commercial academic research only)')
    cli.add_argument('--mobilegym-src', default=os.getenv('MTB_MOBILEGYM_SRC'),
                     help='Optional local MobileGym++ source tree at the locked revision')
    cli.add_argument('--original-src', default=os.getenv('MTB_ORIGINAL_SRC'),
                     help='Optional pinned source checkout of the original Purewhiter/mobilegym')
    cli.add_argument('--foldmobilegym-src', default=os.getenv('MTB_FOLDMOBILEGYM_SRC'),
                     help='Optional pinned FoldMobileGym checkout containing the foldmobilegym directory')
    args = cli.parse_args()
    try:
        if args.operation in ('describe', 'prepare', 'init') and args.values:
            raise ValueError('Unexpected positional arguments')
        if args.operation == 'describe':
            result = describe(spec)
        elif args.operation == 'prepare':
            _, files = prepare(args, spec, templates)
            result = dict(status='prepared', **describe(spec, files))
        elif args.operation == 'stop':  # gma
            if args.values or not args.serial:  # gma
                raise ValueError('Use stop with the initialized --serial')  # gma
            from .gma_android import gma_stop
            result = gma_stop(args, run_dir(args, identifier), spec)  # gma
        elif args.operation == 'init':
            result = initialize(args, identifier, spec, templates)
        else:
            result = gui(args, identifier, spec)
        dump_json(result)
        return 0
    except Exception as exc:
        dump_json(dict(status='invalid', error=str(exc) or type(exc).__name__))
        return 2
