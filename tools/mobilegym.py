"""Derive the single-app source inventories from reviewed MobileGym, MobileGym++ and FoldMobileGym Git trees."""
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re

REV = '2a5d792f64fecec9b6321f23265a1bddf324fec0'
BASE = f'https://raw.githubusercontent.com/OpenMobile2/MobileGym-plusplus/{REV}/'
TREE_HASH = '6d5fa9e8cd58a85751126642225baddce67aca10e7bcb6dde4b78f38b373766b'
# The original Alipay export has its own smaller, backward-compatible input lock.
EXCLUDED = {'alipay'}
EXTRAS = {'calendar': {'app_tools/apps/calendar/draftRoute.ts'},
          'didi': {'apps/Map/manifest.ts'}}
SDCARD = {'gallery', 'file_manager'}
# The component imports support code from a sibling. Never add its manifest,
# top-level App component or additional launcher entry to the isolated build.
SUPPORT = {'didi': 'apps/Map/', 'weather': 'system/Settings/'}


def inventory(tree, catalog):
    files = {x['path']: x['sha'] for x in tree['tree'] if x['type'] == 'blob'}
    if (tree['truncated'] or tree['sha'] != REV or
            sha256(json.dumps(files, sort_keys=True).encode()).hexdigest() != TREE_HASH):
        raise ValueError('Unexpected MobileGym++ Git tree')
    shared = {k: v for k, v in files.items() if k.startswith(('os/', 'public/icons/', 'public/logos/'))
              or k in {'index.html', 'index.css', 'tsconfig.json', 'tsconfig.node.json'}}
    result = dict(base=BASE, common=shared, apps={})
    for key, row in catalog.items():
        if not key.startswith('mobilegym-plusplus/') or row['ref'] in EXCLUDED:
            continue
        ref = row['ref']
        directory = row['evidence'].split(REV + '/')[1].removesuffix('/manifest.ts')
        if not re.fullmatch(r'(apps|system)/[A-Za-z0-9_]+', directory) or not re.fullmatch(r'[a-z][a-z0-9_]*', ref):
            raise ValueError('Unexpected app reference ' + key)
        prefixes = (directory + '/', 'public/sdcard/') if ref in SDCARD else (directory + '/',)
        support = SUPPORT.get(ref)
        extra = {k for k in files if support and k.startswith(support)
                 and not k.endswith(('/manifest.ts', 'App.tsx'))}
        extra.update(EXTRAS.get(ref, set()))
        blobs = {p: h for p, h in files.items() if (p.startswith(prefixes) or p in extra)
                 and PurePosixPath(p).suffix not in {'.py', '.sh', '.pyc'}}
        entries = [f for f in blobs if f.endswith('App.tsx') and f.count('/') == 2]
        if len(entries) != 1 or directory + '/manifest.ts' not in blobs:
            raise ValueError('Expected one component and manifest for ' + key)
        result['apps'][ref] = dict(directory=directory, component=entries[0], blobs=blobs)
    return result


def theme_inputs(ref):
    if ref != 'theme_store':
        return {}
    files = json.loads((Path(__file__).resolve().parents[1] / 'mtb/data/theme-files.json').read_bytes())
    return {'theme_sha256': sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()}


def add_plans(deploy, inputs):
    for ref, app in inputs['apps'].items():
        lock = sha256(json.dumps([inputs['base'], inputs['common'], app], sort_keys=True).encode()).hexdigest()
        deploy['mobilegym-plusplus/' + ref] = dict(
            driver='mobilegym', package='org.mtb.mobilegym.' + ref, min_sdk=33,
            activity='org.mtb.probe.Sample', version=REV, files={}, inventory_sha256=lock,
            **theme_inputs(ref))


# Source-only modules are labeled separately in the catalog. Their isolated
# deployment removes the single upstream selection exclusion in the scratch
# copy. It never edits the checkout or registers additional apps.
FAMILIES = {
    'mobilegym': {
        'repo': 'Purewhiter/mobilegym', 'prefix': '', 'package': 'org.mtb.classic.',
        'revision': '5fbd3f34be0e9780ae4b1e9d5089963ddbd05d38',
        'tree': 'a04ccb3b0914b3ffc33486d215ba0e2dddc8e3d661b8d909072720e9e4b8f120',
    },
    'foldmobilegym': {
        'repo': 'NaiboWang/FoldMobileGym', 'prefix': 'foldmobilegym/', 'package': 'org.mtb.fold.',
        'revision': '4cdd31e69cadbea019159c918104810f07650691',
        'tree': '5a0bba45a7c0fd8a8a9dab54773a2cf740759e6afaf2ff2429bf56a1613bedc8',
    },
}


def family_inputs(tree, catalog, family):
    config = FAMILIES[family]
    revision, prefix = config['revision'], config['prefix']
    full = {x['path']: x['sha'] for x in tree['tree'] if x['type'] == 'blob'}
    if (tree['truncated'] or tree['sha'] != revision or
            sha256(json.dumps(full, sort_keys=True).encode()).hexdigest() != config['tree']):
        raise ValueError('Unexpected source tree for ' + family)
    files = {k.removeprefix(prefix): v for k, v in full.items() if k.startswith(prefix)}
    common = {k: v for k, v in files.items() if k.startswith(('os/', 'public/icons/', 'public/logos/'))
              or k in {'index.html', 'app.css', 'tsconfig.json', 'tsconfig.node.json'}}
    base = f"https://raw.githubusercontent.com/{config['repo']}/{revision}/{prefix}"
    result = dict(base=base, common=common, apps={})
    for key, row in catalog.items():
        if not key.startswith(family + '/'):
            continue
        ref = row['ref']
        directory = row['evidence'].split(revision + '/' + prefix)[1].removesuffix('/manifest.ts')
        if not re.fullmatch(r'(apps|system)/[A-Za-z0-9_]+', directory) or not re.fullmatch(r'[a-z][a-z0-9_]*', ref):
            raise ValueError('Unexpected app reference ' + key)
        prefixes = (directory + '/', 'public/sdcard/') if ref in SDCARD else (directory + '/',)
        support = 'system/Settings/' if ref == 'weather' else None
        if family == 'foldmobilegym' and ref == 'sms':
            support = 'system/Contacts/'
        extra = {k for k in files if support and k.startswith(support)
                 and not k.endswith(('/manifest.ts', 'App.tsx', '/boot.ts'))}
        blobs = {p: h for p, h in files.items() if (p.startswith(prefixes) or p in extra)
                 and PurePosixPath(p).suffix not in {'.py', '.sh', '.pyc'}}
        entries = [f for f in blobs if f.endswith('App.tsx') and f.count('/') == 2]
        if len(entries) != 1 or directory + '/manifest.ts' not in blobs:
            raise ValueError('Expected one component and manifest for ' + key)
        result['apps'][ref] = dict(directory=directory, component=entries[0], blobs=blobs,
                                   optional=bool(row.get('source_only')))
    return result


def add_family_plans(deploy, inputs, family):
    config = FAMILIES[family]
    for ref, app in inputs['apps'].items():
        lock = sha256(json.dumps([inputs['base'], inputs['common'], app], sort_keys=True).encode()).hexdigest()
        deploy[family + '/' + ref] = dict(
            driver='mobilegym', gym_family=family, package=config['package'] + ref, min_sdk=33,
            activity='org.mtb.probe.Sample', version=config['revision'], files={}, inventory_sha256=lock,
            **theme_inputs(ref))
