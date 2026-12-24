"""Compile a reviewed selection into a portable pair of readable Python scripts."""
from __future__ import annotations

import ast
import copy
import io
import json
import hashlib
from pathlib import Path
from pprint import pformat
import re
import zipfile

from . import local_web
from .extensions import attach
from .initializer import attach_initializer
from .runtime.mobilegym import validate_theme_files
from .catalog import AMAZON, DRIVERS, EXAMPLES, MAIL, MUSIC, NETEASE, ROOT, SONORA, TASKS, VERSION, WECHAT, read, records, sha

MODULES = ('assets', 'mobilegym', 'scale_freeze', 'scale_web', 'webbuild', 'android', 'phoneworld', 'probes', 'mai', 'rules', 'session')
ALLOWED_KEYS = {'schema', 'task', 'instruction_lang', 'apps', 'focus', 'example', 'parameter', 'mai_task', 'observe',
                'login', 'restore', 'fingerprints', 'locked'}


def ensure_ids(ids):
    if not isinstance(ids, list) or any(not isinstance(i, str) or i not in records() for i in ids):
        raise ValueError('Unknown implementation. Use exact IDs from the catalog.')
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate implementation ID')
    return ids


def string(value, limit=4000):
    if not isinstance(value, str) or len(value) > limit or '\x00' in value:
        raise ValueError(f'Expected text no longer than {limit} characters')
    value.encode('utf-8')
    return value.strip()


def choose(raw, *, extensions=(), local_apps=(), initializer=None):
    if (not isinstance(raw, dict) or set(raw) - ALLOWED_KEYS or
            type(raw.get('schema', 1)) is not int or raw.get('schema', 1) != 1):
        raise ValueError('Expected a schema 1 selection with documented fields only')
    if type(raw.get('locked', False)) is not bool:
        raise ValueError('locked expects true or false')
    example = string(raw.get('example', ''), 80) or None
    local = local_web.plans(local_apps)
    if local and (example or raw.get('mai_task')):
        raise ValueError('Use local apps only with a custom task')
    ids = local_web.merge_ids(raw.get('apps', []), local) if local else list(ensure_ids(raw.get('apps', [])))
    if (example or raw.get('mai_task')) and any(key in local_web.BUNDLED for key in ids):
        raise ValueError('Use a custom task for a bundled app or export its reviewed case directly.')
    if local and raw.get('locked') and ids != raw.get('apps'):
        raise ValueError('Cannot add an app to a locked selection')
    parameter = string(raw.get('parameter', ''), 80)
    title = string(raw.get('task', ''))
    mai_task = string(raw.get('mai_task', ''), 120)
    language = raw.get('instruction_lang', 'zh')
    if language not in ('zh', 'en') or ('instruction_lang' in raw and not example):
        raise ValueError('Instruction language applies to reviewed examples only')
    if example:
        if example not in EXAMPLES:
            raise ValueError('Unknown example ID')
        if mai_task:
            raise ValueError('Pick either an example or a MAI task')
        recipe = EXAMPLES[example]
        needed = recipe['apps']
        ids = ids or list(needed)
        if any(k not in ids for k in needed):
            raise ValueError('Missing required implementation for ' + example + ': ' + ', '.join(needed))
        if recipe.get('parameter'):
            parameter = parameter or recipe['parameter']['default']
        elif parameter:
            raise ValueError('This example takes no parameter')
        expected = recipe['task_en' if language == 'en' else 'task'].format(value=parameter)
        if title and title != expected:
            raise ValueError('The supplied task differs from the example. Use a custom evaluator.')
        title = expected
        mai_task = recipe.get('mai_task', '')
        focus_default = needed[0]
    elif mai_task:
        ids_mai = [k for k in ids if k in TASKS]
        if len(ids_mai) != 1 or mai_task not in TASKS[ids_mai[0]]:
            raise ValueError('Select exactly one MAI app and one of its original task IDs')
        if title or parameter:
            raise ValueError('The MAI task instruction is locked by its task ID.')
        focus_default = ids_mai[0]
        title = f'{focus_default} · {mai_task}'
        example = 'mai-task'
    else:
        if parameter:
            raise ValueError('Use a parameterized example with --parameter')
        focus_default = ids[0] if ids else None
    if not ids:
        raise ValueError('Choose at least one implementation, or use an example')
    focus = string(raw.get('focus', ''), 150) or focus_default
    if focus not in ids:
        raise ValueError('Start app must be selected')
    versions = raw.get('fingerprints')
    if versions is not None:
        if versions != {k: local[k]['local_digest'] if k in local else records()[k]['fingerprint'] for k in ids}:
            raise ValueError('Stale or incomplete selection. Review current versions before exporting.')
    blocks = [key for key in ids if key not in DRIVERS and key not in local]
    if blocks:
        raise ValueError('Catalog only. No Android installation plan yet: ' + ', '.join(blocks))
    options = {}
    for field in ('observe', 'login', 'restore'):
        value = raw.get(field, {})
        if not isinstance(value, dict) or set(value) - set(ids):
            raise ValueError(f'{field} must be a mapping for selected IDs')
        options[field] = value
    plans = []
    for key in ids:
        if key in local:
            plan = local[key]
        else:
            info = records()[key]
            plan = copy.deepcopy(DRIVERS[key])
            plan.update(id=key, ref=info['ref'], name=info['name'])
        driver = plan['driver']
        if driver == 'maigym' and mai_task and (key == SONORA if example != 'mai-task' else key == focus_default):
            plan['mai_task'] = mai_task
        if key in options['login']:
            raise ValueError('No login profile for ' + key)
        if driver == 'digiworld':
            needs_mail = key == MAIL and example == 'day-brief'
            restore = options['restore'].get(key, key == MUSIC or needs_mail)
            if type(restore) is not bool:
                raise ValueError('restore expects true or false')
            if needs_mail and not restore:
                raise ValueError('This example needs the Email seed.')
            if key == MUSIC and example in ('create-playlist', 'music-handoff', 'music-mirror') and not restore:
                raise ValueError('This example needs the Music seed.')
            plan['restore'] = restore
        elif key in options['restore']:
            raise ValueError('restore applies only to DigiWorld')
        observe = options['observe'].get(key, [])
        if (not isinstance(observe, list) or len(observe) > (128 if driver == 'scale_web' else 64) or
                any(not isinstance(x, str) or len(x) > 500 for x in observe)):
            raise ValueError('Observations must be lists of strings')
        if key == MAIL and example == 'day-brief':
            observe = ['rows:emails:id,subject,unread,read,folder', *observe]
        if key == NETEASE and example == 'music-mirror':
            observe = ['files/playlists.json', *observe]
        if key == AMAZON and example == 'add-ball':
            observe = ['files/cart_data.json', *observe]
        if key == WECHAT and example == 'price-note':
            plan['wechat_fixture'] = True
            observe = ['state:currentUser', 'state:contacts', 'state:chats', 'state:isLoggedIn', *observe]
        for query in observe:
            if driver == 'native' and query == 'ui:visible':
                continue
            if driver == 'scale_web' and query in plan['queries']:
                continue
            if driver == 'appsim' and re.fullmatch(r'files/[\w/-]+\.json', query, flags=re.ASCII):
                continue
            if (driver in ('digiworld', 'phoneworld') and
                    re.fullmatch(r'rows:[A-Za-z_]\w*:[A-Za-z_]\w*(?:,[A-Za-z_]\w*){0,31}', query, re.ASCII)):
                continue
            raise ValueError('Unsupported observation for ' + key)
        plan['observe'] = list(dict.fromkeys(observe))
        plans.append(plan)
    if sum('ui:visible' in p['observe'] for p in plans) > 1:
        raise ValueError('Only one visible UI can be graded at a time')
    seen = {}
    for plan in plans:
        pkg = plan['package']
        if pkg in seen:
            raise ValueError('Incompatible package collision: ' + pkg)
        seen[pkg] = plan['files']
    if initializer is not None:
        if example:
            raise ValueError('A custom initializer requires a custom task')
        attach_initializer(plans, initializer)
    if extensions:
        if example:
            raise ValueError('Extensions require a custom task. Keep examples and upstream graders unchanged.')
        attach(plans, extensions)
    return dict(schema=1, version=VERSION, task=title, example=example, apps=plans,
                focus=focus, parameter=parameter or None)


def review_selection(raw):
    """Normalize an editable UI selection. Catalog-only candidates may be retained, never deployed."""
    if (not isinstance(raw, dict) or set(raw) - ALLOWED_KEYS or
            type(raw.get('schema', 1)) is not int or raw.get('schema', 1) != 1 or
            type(raw.get('locked', False)) is not bool):
        raise ValueError('Expected a valid schema 1 selection')
    ids = ensure_ids(raw.get('apps', []))
    if not ids:
        ids = [p['id'] for p in choose(raw)['apps']]
    ready = [key for key in ids if key in DRIVERS]
    stamps = {key: records()[key]['fingerprint'] for key in ids}
    if raw.get('fingerprints', stamps) != stamps:
        raise ValueError('Stale or incomplete selection. Review current versions first.')
    focus = string(raw.get('focus', ''), 150)
    if focus and focus not in ids:
        raise ValueError('Start app must be selected')
    result = dict(schema=1, apps=list(ids), locked=raw.get('locked', False), fingerprints=stamps)
    if ready:
        subset = {k: v for k, v in raw.items() if k not in ('focus', 'fingerprints', 'apps')}
        spec = choose(dict(subset, apps=ready))
        if spec['example'] == 'mai-task':
            result['mai_task'] = raw['mai_task'].strip()
        elif spec['example']:
            result['example'] = spec['example']
            if 'instruction_lang' in raw:
                result['instruction_lang'] = raw['instruction_lang']
            if spec['parameter']:
                result['parameter'] = spec['parameter']
        else:
            result['task'] = spec['task']
        for field in ('login', 'restore', 'observe'):
            if raw.get(field):
                result[field] = raw[field]
        result['focus'] = focus or spec['focus']
    else:
        if set(raw) - {'schema', 'apps', 'task', 'locked', 'fingerprints', 'focus'}:
            raise ValueError('Catalog-only selection cannot set Android options')
        result.update(task=string(raw.get('task', '')), focus=focus or ids[0])
    return result


def template(name):
    return (ROOT / 'templates' / name).read_text(encoding='utf-8')


def single_templates(*, themes=False):
    root = '<SingleApp />'
    store = 'state.apps[id] ?? {};'
    provider = ''
    if themes:
        provider = template('theme-provider.tsx')
        root = '<ThemeProvider>' + root + '</ThemeProvider>'
        store = "window.__mtbTheme;\n  if (!app) return {error: 'not ready'};"
    return {'entry.tsx': provider + template('single-app.tsx').replace('__MTB_ROOT__', root),
            'probe': template('single-app.js').replace('__MTB_STORE__', store)}


def assets_for(spec):
    drivers = {p['driver'] for p in spec['apps']}
    assets = {}
    if 'taodian' in drivers:
        assets.update(java=template('Sample.java'), taodian=template('taodian.js'),
                      taodian_lock=template('taodian/package-lock.json'))
    if 'scale_web' in drivers:
        pages = read('scale-pages.json')
        media = read('scale-media.json')
        assets['scale_pages'] = {p['ref']: pages[p['id']]['inventory']
                                 for p in spec['apps'] if p['driver'] == 'scale_web'}
        assets['scale_media'] = {ref: media.get(ref, {}) for ref in assets['scale_pages']}
    if 'local_web' in drivers:
        assets['local_sites'] = local_web.assets(spec['apps'])
    if drivers & {'maigym', 'mobilegym', 'scale_web', 'local_web'}:
        assets['java'] = template('Sample.java')
        for key in ('maigym', 'mobilegym', 'scale_web', 'local_web'):
            if key in drivers:
                assets[key] = template(key + '.js')
    gym = [p for p in spec['apps'] if p['driver'] == 'mobilegym' and not p.get('gym_family')]
    if gym:
        shared = {f: template('alipay/' + f) for f in ('package.json', 'package-lock.json', 'build.mjs')}
        if any(p['ref'] == 'alipay' for p in gym):
            assets['alipay'] = {**shared, 'entry.tsx': template('alipay/entry.tsx'),
                                'inventory': read('alipay-files.json')}
        selected = [p for p in gym if p['ref'] != 'alipay']
        if selected:
            inventory = read('mobilegym-files.json')
            apps = {}
            for plan in selected:
                ref = plan['ref']
                app = inventory['apps'][ref]
                inputs = [inventory['base'], inventory['common'], app]
                if hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest() != plan['inventory_sha256']:
                    raise ValueError('Unexpected MobileGym++ inventory for ' + ref)
                apps[ref] = app
            assets['single'] = {**shared, **single_templates(), 'base': inventory['base'],
                                'common': inventory['common'], 'apps': apps}
    for family in ('mobilegym', 'foldmobilegym'):
        chosen = [p for p in spec['apps'] if p.get('gym_family') == family]
        if not chosen:
            continue
        inventory = read(family + '-extra.json')
        apps = {}
        for plan in chosen:
            ref = plan['ref']
            app = inventory['apps'][ref]
            locked = [inventory['base'], inventory['common'], app]
            if hashlib.sha256(json.dumps(locked, sort_keys=True).encode()).hexdigest() != plan['inventory_sha256']:
                raise ValueError('Unexpected inventory for ' + plan['id'])
            apps[ref] = app
        if 'gyms' not in assets:
            assets['gyms'] = {f: template('gyms/' + f) for f in ('package.json', 'package-lock.json', 'build.mjs')}
            assets['gyms'].update(single_templates())
        assets['gyms'][family] = {'base': inventory['base'], 'common': inventory['common'], 'apps': apps}
    themed = [p for p in spec['apps'] if p['driver'] == 'mobilegym' and p['ref'] == 'theme_store']
    if themed:
        files = read('theme-files.json')
        validate_theme_files(files)
        lock = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        if any(p.get('theme_sha256') != lock for p in themed):
            raise ValueError('Unexpected Theme Store asset inventory')
        assets['themes'] = {'files': files, **single_templates(themes=True)}
    if 'phoneworld' in drivers:
        inventory = read('phoneworld-files.json')['apps']
        project = {f: template('phoneworld/' + f) for f in (
            'gradle.properties', 'settings.gradle', 'app/build.gradle', 'gradle/verification-metadata.xml')}
        apps = {}
        for plan in spec['apps']:
            if plan['driver'] != 'phoneworld':
                continue
            ref = plan['ref']
            files = inventory[ref]['files']
            if hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest() != plan['inventory_sha256']:
                raise ValueError('Unexpected PhoneWorld inventory for ' + ref)
            apps[ref] = files
        assets['phoneworld'] = dict(project=project, apps=apps)
    if any('initializer' in p and p['driver'] in ('mobilegym', 'local_web') for p in spec['apps']):
        marker = '            String init = request.getStringExtra("initial");'
        if assets['java'].count(marker) != 1:
            raise ValueError('Missing initializer WebView hook')
        assets['initializer_java'] = assets['java'].replace(marker, template('initializer.java.txt') + marker)
    return assets


OPTIONAL_ADAPTERS = {'mw_mail': ('mw_mail',), 'taodian': ('taodian',),
                     'gma': ('gma_stack', 'gma_android'), 'meituan': ('meituan',),
                     **{name: (name,) for name in ('gma_hmdp', 'gma_mall', 'gma_travel', 'gma_xiaoshiliu')}}


def standalone_runtime(with_extensions=False, with_local=False, with_initializer=False, drivers=()):
    # Keep the reviewed module bodies readable, and share one import block in setup.py.
    imports, parts = set(), []
    modules = (('patches',) if with_extensions else ()) + MODULES
    if with_local:
        modules = ('local_web', *modules)
    if with_initializer:
        modules = ('initializer', *modules)
    adapters = {key: key in drivers for key in OPTIONAL_ADAPTERS}
    adapters['gma'] = any(d == 'meituan' or d.startswith('gma_') for d in drivers)
    if {'gma_xiaoshiliu', 'gma_mall'}.intersection(drivers):
        modules = (*modules, 'gma_media')
    modules = (*modules, *(name for key in adapters if adapters[key] for name in OPTIONAL_ADAPTERS[key]))
    for name in modules:
        code = (ROOT / 'runtime' / (name + '.py')).read_text(encoding='utf-8')
        lines = []
        for line in code.splitlines():
            if line.lstrip().startswith('from .') or line.startswith('from __future__'):
                continue
            if line.startswith(('from ', 'import ')):
                imports.add(line)
                continue
            # Omit optional build hooks to preserve the bytes of previously tested exports.
            for tag, enabled in (('local-web', with_local),
                                 ('local-extension', with_extensions), ('initializer', with_initializer),
                                 *adapters.items()):
                suffix = '  # ' + tag
                if line.endswith(suffix):
                    if enabled:
                        lines.append(line.removesuffix(suffix))
                    break
            else:
                lines.append(line)
        parts.append('# --- ' + name + ' ---\n' + '\n'.join(lines).strip())
    return '\n'.join(sorted(imports)) + '\n\n\n' + '\n\n\n'.join(parts)


def checked_rule(source):
    """Validate the shape of a trusted CLI rule or a pinned sample. This does not isolate Python."""
    message = 'Provide exactly one def judge(before, after, answer, bridge, cache) in the local Python file.'
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError(f'Invalid judge source at line {exc.lineno}: {exc.msg}') from exc
    body = tree.body
    if ast.get_docstring(tree) is not None:
        body = body[1:]
    if len(body) != 1 or not isinstance(body[0], ast.FunctionDef):
        raise ValueError(message)
    fn = body[0]
    arg = fn.args
    if (fn.name != 'judge' or fn.decorator_list or arg.vararg or arg.kwarg or arg.defaults or
            arg.posonlyargs or arg.kwonlyargs or
            [a.arg for a in arg.args] != ['before', 'after', 'answer', 'bridge', 'cache']):
        raise ValueError(message)
    return source.strip() + '\n'


def scripts(raw, *, judge=None, extensions=(), local_apps=(), initializer=None):
    spec = choose(raw, extensions=extensions, local_apps=local_apps, initializer=initializer)
    with_local = any(p['driver'] == 'local_web' for p in spec['apps'])
    drivers = {p['driver'] for p in spec['apps']}
    runtime = standalone_runtime(bool(extensions), with_local, initializer is not None, drivers)
    templates = assets_for(spec)
    evaluator = template('evaluate.py')
    if initializer is not None:
        templates['initializer'] = initializer
        marker = "        if app['driver'] == 'scale_web':"
        if evaluator.count(marker) != 1:
            raise ValueError('Missing initializer verification hook')
        evaluator = evaluator.replace(marker, """        if 'initializer' in app:
            if app['driver'] == 'mobilegym':
                bridge.check_mobilegym_snapshot(app, before[key])
                bridge.check_mobilegym_snapshot(app, after[key])
            bridge.verify_seed(app, before[key])
""" + marker)
    if with_local:
        evaluator = local_web.evaluator(evaluator)
    # Apply the same evidence checks to a live capture and a saved replay.
    checks = {
        'mw_mail': 'bridge.mw_mail_check(app, before[key], after[key])',
        'taodian': 'bridge.taodian_pair(app, before[key], after[key])',
        'meituan': 'bridge.gma_pair(before[key], after[key])',
        **{driver: 'bridge.gma_pair(before[key], after[key], app)' for driver in sorted(drivers) if driver.startswith('gma_')},
    }
    marker = "        if app['driver'] == 'scale_web':"
    for driver, check in checks.items():
        if driver in drivers:
            if evaluator.count(marker) != 1:
                raise ValueError('Missing adapter evidence hook')
            hook = f"        if app['driver'] == '{driver}':\n            {check}\n"
            if driver == 'taodian':
                hook += '            continue\n'  # Persistent profile survives a WebView restart.
            evaluator = evaluator.replace(marker, hook + marker)
    if judge is not None:
        if spec['example']:
            raise ValueError('Do not replace a fixed example or upstream evaluator with --judge.')
        rule = checked_rule(judge)
        spec['custom_rule'] = sha(rule)
    else:
        name = spec['example'] or 'custom'
        rule = template('rules/' + EXAMPLES.get(name, {}).get('rule', name) + '.py')
    stamp = sha([spec, runtime, templates, evaluator, rule])[:32]
    header = '#!/usr/bin/env python3\n# Mobile Task Bridge ' + VERSION + ' / export ' + stamp + '\n'
    setup = (header + '"""Portable mock Android setup. Run describe before init. No model or server required."""\n'
             'from __future__ import annotations\n\n'
             f'EXPORT_ID = {stamp!r}\nSPEC = {pformat(spec, width=105, sort_dicts=False)}\n\n'
             + runtime + '\n\n# Local build inputs. Official APKs and mock pages are acquired at runtime.\n'
             + f'TEMPLATES = {templates!r}\n\n'
             + "if __name__ == '__main__':\n    raise SystemExit(setup_main(EXPORT_ID, SPEC, TEMPLATES))\n")
    if any(d == 'meituan' or d.startswith('gma_') for d in drivers):
        setup = setup.replace('No model or server required.', 'Requires a local Docker engine for GMA.', 1)
    prefix, body = evaluator.split('def paired_setup():', 1)
    evaluate = (header + prefix.rstrip() + f'\n\nEXPORT_ID = {stamp!r}\nTASK = {spec["task"]!r}\n\n\n'
                + rule.rstrip() + '\n\n\ndef paired_setup():' + body)
    data = {'setup.py': setup, 'evaluator.py': evaluate}
    for name, source in data.items():
        compile(source, name, 'exec')
    return data


def zip_bytes(raw, *, judge=None):
    return zip_scripts(scripts(raw, judge=judge))


def zip_scripts(pair):
    if set(pair) != {'setup.py', 'evaluator.py'}:
        raise ValueError('Expected exactly two scripts')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as zipout:
        for name, text in pair.items():
            entry = zipfile.ZipInfo(name, (2026, 12, 16, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            zipout.writestr(entry, text.encode('utf-8'), compress_type=zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def write_pair(raw, output, *, judge=None, extensions=(), local_apps=(), initializer=None):
    data = scripts(raw, judge=judge, extensions=extensions, local_apps=local_apps, initializer=initializer)
    return write_scripts(data, output)


def write_scripts(data, output):
    """Write exactly the pair already rendered and checked by the caller."""
    if set(data) != {'setup.py', 'evaluator.py'}:
        raise ValueError('Expected exactly two scripts')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any((output / name).exists() for name in data):
        raise FileExistsError('Refusing to overwrite existing scripts. Choose a fresh directory.')
    written = []
    try:
        for name, source in data.items():
            file = output / name
            with file.open('x', encoding='utf-8', newline='\n') as f:
                written.append(file)
                f.write(source)
    except Exception:
        for file in written:
            file.unlink(missing_ok=True)
        raise
    return [str(p) for p in written]
