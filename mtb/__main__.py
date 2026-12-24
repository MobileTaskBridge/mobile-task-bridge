"""Mobile Task Bridge, runnable from a checkout with Python 3.10+."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from . import artifacts, audit, batch, community, emulator, extensions, history, local_web, share
from .initializer import read_initializer
from .compare import compare
from .runtime.assets import adb_path, sdk_root
from .catalog import APP_TYPES, EXAMPLES, LANGUAGES, TASKS, VERSION, agent_prompt, records, search, suggest
from .export import choose, ensure_ids, scripts, write_scripts
from .samples import sample_index, sample_inputs, tested_tasks


def print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False))


def export_args(parser):
    parser.allow_abbrev = False
    parser.add_argument('--selection', type=Path, help='Use a JSON selection downloaded from the local catalog')
    parser.add_argument('--sample', metavar='ID', help='Fixed tested selection and judge from "mtb samples"')
    parser.add_argument('--app', action='append', dest='apps', help='Exact ID, repeat to combine apps')
    parser.add_argument('--task', help='Free-text goal for an editable evaluator')
    parser.add_argument('--example', choices=EXAMPLES, help='An explicit, reviewed task template')
    parser.add_argument('--instruction-lang', choices=('en', 'zh'), help='Instruction language for a reviewed example')
    parser.add_argument('--parameter', help='Playlist title or search term')
    parser.add_argument('--mai-task', help='Original task ID for one selected MAI app')
    parser.add_argument('--focus', help='ID to launch last')
    parser.add_argument('--initializer', type=Path, help='Embed a trusted local Python initializer for setup.py init')
    parser.add_argument('--local-app', action='append', default=[], metavar='local/NAME[@SHA256]',
                        help='Embed a trusted local L4 WebView. Repeat to combine.')
    parser.add_argument('--extension', action='append', default=[], metavar='ID[@SHA256]',
                        help='Apply a trusted checkout-local extension to a custom task. Repeat to combine.')


def selection(args):
    raw = {}
    if args.selection:
        raw = json.loads(args.selection.read_text(encoding='utf-8'))
        if not isinstance(raw, dict):
            raise ValueError('Selection must be a JSON object')
    for field in ('apps', 'task', 'example', 'parameter', 'instruction_lang', 'mai_task', 'focus'):
        value = getattr(args, field)
        if value is not None:
            if field in raw and raw[field] not in (None, '', value):
                raise ValueError(f'Conflicting override of {field}. Edit your JSON selection.')
            raw[field] = value
    return raw


def export_inputs(args):
    override = getattr(args, 'judge', None)
    if args.sample is not None:
        if args.initializer or args.local_app or args.extension or override is not None or any(getattr(args, field) is not None for field in
                                      ('selection', 'apps', 'task', 'example', 'parameter',
                                       'instruction_lang', 'mai_task', 'focus')):
            raise ValueError('Use --sample on its own. For edits use --selection and an explicit --judge.')
        return sample_inputs(args.sample)
    return selection(args), override.read_text(encoding='utf-8') if override else None


def parser():
    root = argparse.ArgumentParser(prog='python3 -m mtb', description=__doc__)
    root.add_argument('--version', action='version', version=VERSION)
    subs = root.add_subparsers(dest='cmd', required=True)
    share.configure(subs.add_parser('share', allow_abbrev=False, help='Inspect or stage one private export for review'))
    community.configure(subs.add_parser('community', allow_abbrev=False, help='Check, retrieve or rebuild shared tasks'))
    browse = subs.add_parser('browse', help='Start the local catalog. Never runs adb or model calls.')
    browse.add_argument('--port', type=int, default=0, help='Loopback port, default one assigned by the OS')
    browse.add_argument('--no-open', action='store_true')
    browse.add_argument('--selection', type=Path, help='Reopen an existing selection file')
    browse.add_argument('--task', default='', help='Prefill a task in memory')
    browse.add_argument('--app', action='append', default=[], help='Preselect an implementation ID')
    browse.add_argument('--lang', choices=['en', 'zh'], default='en', help='Language of the local catalog')
    review = subs.add_parser('choose', help='Ask a person to review app candidates. Print the JSON selection once.')
    review.add_argument('--task', required=True, help='Original task. Shown locally and preserved as given.')
    review.add_argument('--app', action='append', default=[], help='Recommended implementation, preselected')
    review.add_argument('--candidate', action='append', default=[], help='Another implementation to consider')
    review.add_argument('--note', action='append', nargs=2, metavar=('ID', 'TEXT'), default=[],
                        help='Optional explanation or limitation beside a proposed version')
    review.add_argument('--port', type=int, default=0)
    review.add_argument('--no-open', action='store_true')
    review.add_argument('--lang', choices=['en', 'zh'], default='en')
    review.add_argument('--timeout', type=int, help='Optional waiting limit in seconds. No automatic acceptance.')
    lookup = subs.add_parser('search', help='Find app implementations and capability hints')
    lookup.add_argument('query', nargs='?', default='')
    lookup.add_argument('--source')
    lookup.add_argument('--type', dest='app_type', default='', choices=APP_TYPES)
    lookup.add_argument('--language', choices=LANGUAGES, default='', help='Language of app controls')
    lookup.add_argument('--observed', action='store_true', help='Only language labels from UI or screenshot review')
    lookup.add_argument('--used-by', default='', help='Exact benchmark reuse by package, e.g. AndroidWorld')
    lookup.add_argument('--distribution', default='', help='APK provider for an independent app, e.g. F-Droid')
    lookup.add_argument('--category', default='', help='App category, e.g. shopping or travel')
    lookup.add_argument('--intent', action='store_true', help='Use task terms for the coding agent to investigate')
    lookup.add_argument('--public-only', action='store_true', help='Android plans without privately supplied inputs')
    lookup.add_argument('--deployable', action='store_true', help='Only implementations with an installation plan')
    lookup.add_argument('--verified', action='store_true', help='Only apps with task-level Android evidence')
    lookup.add_argument('--json', action='store_true')
    info = subs.add_parser('show', help='Inspect one implementation and upstream evidence')
    info.add_argument('app')
    local = subs.add_parser('extensions', help='Find private patches and registered local projects')
    local.add_argument('query', nargs='?', default='')
    local.add_argument('--app', help='Exact base app ID')
    jobs = subs.add_parser('batch', allow_abbrev=False, help='Group agent-identified gaps, then optionally export ready custom tasks')
    history.configure(subs.add_parser('history', help='Record requests, alternatives, decisions and outcomes locally'))
    audit.configure(subs.add_parser('audit', help='Review a completed evaluator against independent expectations'))
    history.add_policy(jobs)
    jobs.add_argument('input', type=Path, help='Trusted local batch JSON')
    jobs.add_argument('--on-unresolved', choices=batch.MODES, default='collect')
    jobs.add_argument('--approve', action='append', default=[], metavar='TOKEN',
                      help='Approve one reviewed gap token for this run, repeat as needed')
    jobs.add_argument('--out', type=Path, help='Export complete pairs only. Omit to write only local history.')
    subs.add_parser('examples', help='List the reviewed examples')
    samples = subs.add_parser('samples', help='List tested, fixed tasks and their app versions')
    samples.add_argument('--public-only', action='store_true', help='Exclude tasks requiring private inputs')
    p = subs.add_parser('prompt', help='Prepare a task request for your coding agent')
    p.add_argument('task')
    p.add_argument('--app', action='append', default=[])
    p.add_argument('--locked', action='store_true', help='Require all specified app versions')
    p.add_argument('--lang', choices=['en', 'zh'], default='en', help='Language of prompt instructions')
    plan = subs.add_parser('plan', help='Print the locked plan without downloading anything')
    export_args(plan)
    plan.add_argument('--attempt', help='Include the registered instance parameters in this preview')
    export = subs.add_parser('export', allow_abbrev=False, help='Write a portable setup.py and evaluator.py')
    export_args(export)
    history.add_policy(export)
    export.add_argument('--attempt', help='Use the attempt and authorization from mtb history start')
    export.add_argument('--out', type=Path, required=True)
    export.add_argument('--judge', type=Path, help='Embed a trusted local judge function for a custom task')
    diff = subs.add_parser('compare', help='Compare one task before/after, or two runs at initialization')
    diff.add_argument('first', type=Path)
    diff.add_argument('second', nargs='?', type=Path)
    diff.add_argument('--after', action='store_true', help='Compare the final states of two episodes')
    subs.add_parser('doctor', help='Check local dependencies without touching a device')
    emulator.configure(subs.add_parser('emulator', help='Start a disposable, offline test emulator'))
    return root


def export_task(args):
    rules, source, review = history.parse_policy(args)
    if args.attempt and (source != 'default' or review):
        raise ValueError('An existing attempt uses its original authorizations and review preference')
    raw, custom = export_inputs(args)
    ref = args.attempt
    task = raw.get('task') or ''
    if not isinstance(task, str):
        raise ValueError('Expected a text task')
    use_bundled = (custom is not None and isinstance(raw.get('apps'), list) and
                   any(key in raw['apps'] for key in local_web.BUNDLED))
    if not ref and (review or not args.sample and (task or args.extension or args.local_app or args.initializer or use_bundled)):
        if not task and (raw.get('example') or raw.get('mai_task')):
            task = choose(raw)['task']
        ref = history.register_task(task or 'App setup', rules, source, new=not task,
                                    review_mode=review or 'ask')['attempt']
    resolved = history.task_for_export(ref, raw) if ref else raw
    try:
        initializer = read_initializer(args.initializer) if args.initializer else None
        spec = choose(resolved, local_apps=args.local_app, extensions=args.extension, initializer=initializer)
        pins = [e['id'] + '@' + e['digest'] for p in spec['apps'] for e in p.get('extensions', [])]
        local = [p['local_pin'] for p in spec['apps'] if 'local_pin' in p]
        pair = scripts(resolved, judge=custom, extensions=pins, local_apps=local, initializer=initializer)
    except (ValueError, OSError, RuntimeError, SyntaxError) as exc:
        if ref and not args.attempt:
            history.log(ref, 'plan', 'failed', note=str(exc))
        raise
    action = None
    if ref:
        try:
            event = history.deliver(
                ref, raw, spec, bool(args.attempt),
                {name: sha256(text.encode('utf-8')).hexdigest() for name, text in pair.items()},
                [str(f) for f in (args.selection, args.initializer, args.judge) if f],
                custom is None and not spec['example'], lambda: write_scripts(pair, args.out),
                artifacts.snapshot(resolved, spec, pair, judge=custom, initializer=initializer))
        except (ValueError, OSError, RuntimeError) as exc:
            if not args.attempt:
                history.log(ref, 'export', 'failed', note=str(exc))
            raise
        if event['action'] == 'review':
            print_json(event)
            return 3
        paths, action = event['files'], event['action']
    else:
        paths = write_scripts(pair, args.out)
    print_json({'files': paths, 'extensions': pins, 'apps': [a['id'] for a in spec['apps']],
                **({'attempt': ref, 'action': action, 'artifact': event['artifact'],
                    'review_mode': event['review_mode']} if ref else {}),
                'evaluator': args.sample or spec['example'] or ('user-supplied judge' if args.judge else
                                                              'custom: implement judge() before scoring')})
    return 0


def main():
    args = parser().parse_args()
    try:
        if args.cmd == 'browse':
            from .server import serve
            selected = json.loads(args.selection.read_text(encoding='utf-8')) if args.selection else None
            if args.selection and not isinstance(selected, dict):
                raise ValueError('Expected a JSON selection file')
            serve(args.port, not args.no_open, args.task, ensure_ids(args.app), selected, args.lang)
        elif args.cmd == 'choose':
            from .server import serve_choice
            result = serve_choice(args.port, not args.no_open, args.task, args.app, args.candidate, args.lang,
                                  args.timeout, args.note)
            print_json(result)
            if result.get('cancelled'):
                return 3
        elif args.cmd == 'search':
            filters = dict(source=args.source or '', deployable=args.deployable, verified=args.verified,
                           public_only=args.public_only, app_type=args.app_type, language=args.language,
                           observed=args.observed, used_by=args.used_by, category=args.category,
                           distribution=args.distribution)
            groups = search(args.query, intent=args.intent, **filters)
            found = [] if args.verified else extensions.listings(args.query)
            if found and any(filters.values()):
                eligible = {k for g in search('', **filters) for k in g['ids']}
                found = [x for x in found if x.get('app') in eligible]
            if args.json:
                print_json({'groups': groups, 'local_extensions': found, 'examples': suggest(args.query, public_only=args.public_only),
                            'records': {k: records()[k] for g in groups for k in g['ids']}})
            else:
                print(f"{len(groups)} app groups · {sum(len(g['ids']) for g in groups)} listings")
                for g in groups:
                    primary = records()[g['ids'][0]]
                    print(primary['english_name'] + (' · ' + g['name'] if primary['english_name'] != g['name'] else ''))
                    for key in g['ids']:
                        a = records()[key]
                        languages = ','.join(a['languages']) or 'unknown'
                        print(f"  {key:40} {a['app_type']:12} {a['stage_en']:18} {languages} ({a['language_basis']})")
                for x in found:
                    print('  Local', x['id'], x['status'], x.get('summary', x.get('reason', '')))
        elif args.cmd == 'share':
            print_json(share.execute(args))
        elif args.cmd == 'community':
            print_json(community.execute(args))
        elif args.cmd == 'history':
            print_json(history.execute(args))
        elif args.cmd == 'audit':
            print_json(audit.execute(args))
        elif args.cmd == 'batch':
            rules, source, review = history.parse_policy(args)
            result = batch.review_batch(args.input, mode=args.on_unresolved, approve=args.approve,
                                        out=args.out, allow=rules['allowed'], forbid=rules['forbidden'],
                                        allow_design=rules['allow_design'], design_mode=rules.get('design_mode'),
                                        review_mode=review, policy_source=source, record=True)
            print_json(result)
            if result['counts'].get('invalid'):
                return 2
        elif args.cmd == 'extensions':
            if args.app:
                ensure_ids([args.app])
            print_json(extensions.listings(args.query, args.app))
        elif args.cmd == 'show':
            ensure_ids([args.app])
            print_json(dict(records()[args.app], local_extensions=extensions.listings(app=args.app),
                            mai_tasks=TASKS.get(args.app), tested_tasks=tested_tasks(args.app)))
        elif args.cmd == 'examples':
            print_json(EXAMPLES)
        elif args.cmd == 'samples':
            print_json(sample_index(public_only=args.public_only))
        elif args.cmd == 'prompt':
            print(agent_prompt(args.task, ensure_ids(args.app), args.locked, lang=args.lang))
        elif args.cmd == 'plan':
            raw, _ = export_inputs(args)
            if args.attempt:
                raw = history.task_for_export(args.attempt, raw)
            plan = choose(raw, local_apps=args.local_app, extensions=args.extension,
                          initializer=read_initializer(args.initializer) if args.initializer else None)
            if args.sample:
                plan['sample'] = args.sample
            print_json(plan)
        elif args.cmd == 'export':
            return export_task(args)
        elif args.cmd == 'compare':
            print_json(compare(args.first, args.second, after=args.after))
        elif args.cmd == 'doctor':
            sdk = sdk_root()
            from .runtime.assets import run_command
            node = shutil.which('node')
            node_version = run_command([node, '--version'], check=False, timeout=5).decode().strip() if node else None
            print_json({'version': VERSION, 'python': sys.version.split()[0], 'node': node_version,
                        'android_sdk': str(sdk),
                        'binaries': {'adb': bool(shutil.which(adb_path())),
                                     **{k: bool(shutil.which(k)) for k in ('javac', 'keytool', 'node', 'npm')}},
                        'sdk_build_tools': sorted(p.name for p in (sdk / 'build-tools').glob('*') if p.is_dir()),
                        'sdk_platforms': sorted(p.name for p in (sdk / 'platforms').glob('*') if p.is_dir()),
                        'emulator_images': [p.parent.relative_to(sdk).as_posix() for p in
                                            (sdk / 'system-images').glob('*/*/*/system.img')]})
        elif args.cmd == 'emulator':
            return emulator.start(args)
        return 0
    except KeyboardInterrupt:
        return 130
    except (ValueError, RuntimeError, OSError, KeyError, SyntaxError, RecursionError) as exc:
        print(f'mtb: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
