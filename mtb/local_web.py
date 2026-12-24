"""Compile an explicitly selected L4 WebView project from this checkout."""
import base64
import hashlib
import re

from . import extensions
from .catalog import ROOT, records, sha
from .runtime.local_web import check_local_names

MAX_BYTES = 8 * 1024 * 1024
SMS_TABLES = 'mtb/sms-tables'
# Only explicitly reviewed projects belong in the public catalog. No discovery in extensions/.
BUNDLED = {SMS_TABLES: ('sms', 'local/sms-tables')}


def _read(ref):
    if not isinstance(ref, str) or not re.fullmatch(rf'local/{extensions.SLUG}(?:@[0-9a-f]{{64}})?', ref):
        raise ValueError('Expected local/slug or local/slug@sha256')
    name, _, pin = ref.partition('@')
    meta = extensions._metadata(name)
    web = meta.get('web')
    if not isinstance(web, dict) or set(web) != {'label', 'files'}:
        raise ValueError(name + ': expected web.label and web.files for an L4 WebView')
    label = web['label']
    if not isinstance(label, str) or not re.fullmatch(r'[\w][\w .-]{0,63}', label):
        raise ValueError(name + ': invalid launcher label')
    project = meta['project']
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', project) or '..' in project:
        raise ValueError(name + ': project must be one child directory of the local registration')
    root = extensions.registry() / name / project
    check_local_names(web['files'])
    remaining = MAX_BYTES
    site = {}
    for path in sorted(web['files']):
        file = root / path
        if file.resolve() != file or not file.is_file() or file.stat().st_nlink != 1:
            raise ValueError(name + ': expected an unlinked file at ' + path)
        with file.open('rb') as stream:
            data = stream.read(remaining + 1)
        remaining -= len(data)
        if remaining < 0 or not data:
            raise ValueError(name + ': use nonempty assets up to 8 MiB combined')
        if path.endswith(('.js', '.json', '.css', '.html', '.svg')):
            data.decode('utf-8')
        site[path] = data
    hashes = {key: hashlib.sha256(data).hexdigest() for key, data in site.items()}
    digest = sha([meta, hashes])
    if pin and digest != pin:
        raise ValueError(name + ': local WebView changed since review')
    plan = dict(id=name, ref=name.split('/')[1], name=label, driver='local_web',
                package='org.mtb.local.p' + digest[:24], activity='org.mtb.probe.Sample',
                min_sdk=33, version=meta['revision'], files={}, observe=[],
                local_pin=name + '@' + digest, local_digest=digest, local_files=hashes)
    return plan, site


def bundled(key):
    """Load the same immutable source as the original case, even during history replay."""
    case, name = BUNDLED[key]
    with extensions.archived_registry(ROOT.parent / 'examples' / 'cases' / case / 'registry'):
        plan, site = _read(name)
    for field in ('id', 'ref', 'name', 'observe', 'local_pin'):
        del plan[field]
    plan['bundled_pin'] = key + '@' + plan['local_digest']
    return plan, site


def bundled_site(key, plan):
    expected, site = bundled(key)
    if 'initializer' in plan:
        expected['package'] += '.customseed'
    if any(plan.get(field) != value for field, value in expected.items()):
        raise ValueError('Bundled WebView changed since review: ' + key)
    return site


def plans(refs):
    if not isinstance(refs, (list, tuple)):
        raise ValueError('Expected a list of local project IDs')
    result = {}
    for ref in refs:
        plan, _ = _read(ref)
        if plan['id'] in result:
            raise ValueError('Duplicate local app ' + plan['id'])
        result[plan['id']] = plan
    return result


def merge_ids(ids, local):
    if not isinstance(ids, list) or any(not isinstance(k, str) or k not in records() and k not in local for k in ids):
        raise ValueError('Unknown implementation. Use a catalog ID or authorize a local app with --local-app.')
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate implementation ID')
    return [*ids, *(key for key in local if key not in ids)]


def assets(apps):
    """Recheck the pin at packaging, embedding only reviewed project files."""
    result = {}
    for plan in apps:
        if plan['driver'] == 'local_web':
            if plan['id'] in BUNDLED:
                site = bundled_site(plan['id'], plan)
            else:
                _, site = _read(plan['local_pin'])
            result[plan['id']] = {key: base64.b64encode(data).decode('ascii') for key, data in site.items()}
    return result


def evaluator(source):
    marker = "        if app['driver'] == 'scale_web':"
    if source.count(marker) != 1:
        raise ValueError('Missing local WebView validation hook')
    return source.replace(marker, """        if app['driver'] == 'local_web':
            bridge.check_local_snapshot(app, before[key])
            bridge.check_local_snapshot(app, after[key])
            if before[key]['pageStart'] != after[key]['pageStart']:
                raise ValueError('Local WebView was reloaded. Reinitialize and rerun the task.')
""" + marker)
