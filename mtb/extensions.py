"""Private, checkout-local extensions. Only explicit CLI flags activate a build."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
import json
from pathlib import Path
import re

from .catalog import DRIVERS, ROOT, normalized, read, records, sha
from .runtime.patches import extension_info

REGISTRY = ROOT.parent / 'extensions'
SLUG = r'[a-z0-9][a-z0-9_-]{0,63}'


_archive = ContextVar('archived_extensions', default=None)


def registry():
    return _archive.get() or REGISTRY


@contextmanager
def archived_registry(root):
    """Resolve this rebuild only against its snapshot, never live fallbacks."""
    token = _archive.set(root)
    try:
        yield
    finally:
        _archive.reset(token)


def _load(name, file):
    if not re.fullmatch(rf'(?:local|{SLUG}/{SLUG})/{SLUG}', name):
        raise ValueError('Invalid local extension ID: ' + name)
    path = registry() / name / file
    if path.resolve() != path or not path.is_file() or path.stat().st_size > 512 * 1024:
        raise ValueError(f'{name}: expected a regular local {file} up to 512 KiB')
    return json.loads(path.read_text(encoding='utf-8'))


def _text(value):
    return isinstance(value, str) and value.strip() and '\x00' not in value


def _metadata(name):
    meta = _load(name, 'manifest.json')
    if not isinstance(meta, dict) or not _text(meta.get('summary')):
        raise ValueError(name + ': expected a summary')
    local = name.startswith('local/')
    fields = {'level', 'summary', 'capabilities', 'observations'}
    fields.update({'revision', 'project', 'web'} if local else {'base', 'requires', 'conflicts'})
    if set(meta) - fields:
        raise ValueError(name + ': unknown manifest fields')
    for key in ('capabilities', 'observations', 'requires', 'conflicts'):
        values = meta.get(key, [])
        if (not isinstance(values, list) or not all(map(_text, values)) or
                len(set(values)) != len(values) or (key == 'capabilities' and not values)):
            raise ValueError(f'{name}: expected distinct strings for {key}')
        if key in ('requires', 'conflicts') and not all(re.fullmatch(SLUG, x) for x in values):
            raise ValueError(name + ': dependencies and conflicts must be sibling names')
    if local:
        if meta.get('level') != 'L4' or not all(_text(meta.get(k)) for k in ('revision', 'project')):
            raise ValueError(name + ': local projects require L4, revision and project')
        return dict(meta, id=name, status='registered-only')
    app = name.rsplit('/', 1)[0]
    if app not in DRIVERS or meta.get('level') not in ('L2', 'L3'):
        raise ValueError(name + ': expected L2 or L3 on a supported app')
    if meta.get('base') != records()[app]['fingerprint']:
        raise ValueError(name + ': missing or outdated base fingerprint')
    return dict(meta, id=name, app=app)


@lru_cache(maxsize=32)
def _targets(app):
    driver = DRIVERS[app]['driver']
    ref = records()[app]['ref']
    if driver == 'maigym':
        return {'index.html'}
    if driver == 'scale_web':
        return set(read('scale-pages.json')[app]['inventory']['files'])
    if driver == 'phoneworld':
        return set(read('phoneworld-files.json')['apps'][ref]['files']) - {'AndroidManifest.xml'}
    if driver == 'mobilegym':
        family = DRIVERS[app].get('gym_family')
        if not family and ref == 'alipay':
            return {f for f in read('alipay-files.json')['blobs'] if f.startswith('apps/Alipay/')}
        inventory = read(family + '-extra.json' if family else 'mobilegym-files.json')['apps'][ref]
        return {f for f in inventory['blobs'] if f.startswith(inventory['directory'] + '/')}
    raise ValueError(app + ': prebuilt APKs have no editable build inputs')


def _check_creation(app, path, targets):
    """Only create siblings of the selected implementation's reviewed app files."""
    parent, _, name = path.rpartition('/')
    suffixes = {
        'maigym': {'.js', '.css', '.json', '.html'},
        'scale_web': {'.js', '.css', '.json', '.html'},
        'mobilegym': {'.js', '.ts', '.jsx', '.tsx', '.css', '.json'},
        'phoneworld': {'.kt', '.xml', '.json', '.html', '.css', '.js'},
    }
    driver = DRIVERS[app]['driver']
    if (not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,95}\.[a-z]+', name)
            or re.fullmatch(r'(?:aux|nul|prn|con|com[0-9]|lpt[0-9])\..+', name, re.IGNORECASE)
            or name.split('.')[0].lower() in {'package', 'package-lock', 'tsconfig', 'jsconfig',
                                             'manifest', 'androidmanifest', 'build', 'gradle'}
            or Path(name).suffix not in suffixes[driver]
            or not any(p.rpartition('/')[0] == parent for p in targets)
            or any(path.casefold() == p.casefold() for p in targets)):
        raise ValueError('Unsupported new app file ' + path)


def _edits(item):
    name = item['id']
    targets = _targets(item['app'])
    edits = _load(name, 'changes.json')
    if not isinstance(edits, list) or not edits:
        raise ValueError(name + ': changes.json needs at least one edit')
    for edit in edits:
        if (not isinstance(edit, dict) or not _text(edit.get('path'))
                or not all(isinstance(v, str) and '\x00' not in v for v in edit.values())):
            raise ValueError(name + ': expected text edits with a path')
        path = edit['path']
        if set(path.split('/')) & {'.', '..', ''} or '\\' in path or ':' in path:
            raise ValueError(name + ': unsupported target ' + path)
        if set(edit) == {'path', 'create'}:
            if not _text(edit['create']) or len(edit['create'].encode('utf-8')) > 256 * 1024:
                raise ValueError(name + ': supply non-empty UTF-8 content up to 256 KiB')
            _check_creation(item['app'], path, targets)
            continue
        if (set(edit) != {'path', 'before', 'after'} or not _text(edit['before'])
                or edit['before'] == edit['after']):
            raise ValueError(name + ': expected create or distinct before/after strings')
        if path not in targets or Path(path).suffix not in {
                '.html', '.js', '.jsx', '.ts', '.tsx', '.css', '.kt', '.xml', '.json'}:
            raise ValueError(name + ': unsupported target ' + path)
    return edits


def resolve(names):
    """Bind the complete dependency closure to each requested digest."""
    ordered = {}
    pending = set()
    edits = set()

    def visit(name):
        if name in pending:
            raise ValueError('Circular extension dependency at ' + name)
        if name in ordered:
            return ordered[name]['digest']
        pending.add(name)
        entry = _metadata(name)
        if entry['level'] == 'L4':
            raise ValueError(name + ': registered project only. Add a reviewed Android adapter first.')
        app = entry['app']
        entry['dependencies'] = {slug: visit(app + '/' + slug) for slug in entry.get('requires', [])}
        entry['changes'] = _edits(entry)
        for change in entry['changes']:
            target = (app, change['path'].casefold(), change.get('before'))
            if target in edits:
                raise ValueError('Conflicting edits to ' + change['path'])
            edits.add(target)
        entry['digest'] = sha(entry)
        ordered[name] = entry
        pending.remove(name)
        return entry['digest']

    for ref in names:
        name, sep, pin = ref.partition('@')
        actual = visit(name)
        if sep and actual != pin:
            raise ValueError('Extension changed since review: ' + name)
    for entry in ordered.values():
        for conflict in entry.get('conflicts', []):
            if entry['app'] + '/' + conflict in ordered:
                raise ValueError(f"{entry['id']} conflicts with {conflict}")
    return list(ordered.values())


def attach(plans, names):
    selected = {p['id']: p for p in plans}
    for entry in resolve(names):
        if entry['app'] not in selected:
            raise ValueError('Extension target is not selected: ' + entry['app'])
        selected[entry['app']].setdefault('extensions', []).append(entry)


def listings(query='', app=None):
    """Return searchable hints. A broken local folder cannot disable the base catalog."""
    paths = sorted([*REGISTRY.glob('*/*/*/manifest.json'), *REGISTRY.glob('local/*/manifest.json')])
    result = []
    for path in paths:
        name = path.parent.relative_to(REGISTRY).as_posix()
        if name.startswith('local/') and name.count('/') != 1:
            continue
        if app and name.rsplit('/', 1)[0] != app:
            continue
        try:
            if name.startswith('local/'):
                row = _metadata(name)
                if 'web' in row:
                    from .local_web import plans
                    plan = plans([name])[name]
                    row.update(status='local-web', pin=plan['local_pin'], package=plan['package'])
            else:
                items = resolve([name])
                row = extension_info({'extensions': items})[-1]
                row['pin'] = name + '@' + row['digest']
                row['status'] = 'unverified'
                test = path.with_name('validation.json')
                if test.exists():
                    note = _load(name, test.name)
                    if not isinstance(note, dict) or not _text(note.get('evidence')):
                        raise ValueError('Expected validation.json with an evidence note')
                    if note.get('digest') == row['digest']:
                        row.update(status='local-evidence', evidence=note['evidence'])
        except (ValueError, OSError, RuntimeError) as exc:
            row = dict(id=name, status='invalid', reason=str(exc))
        terms = [name, row.get('summary', ''), *row.get('capabilities', []), *row.get('observations', [])]
        if row.get('app'):
            base = records()[row['app']]
            terms.extend([base['name'], base['english_name']])
        q = normalized(query)
        if not q or any(q in normalized(t) or (len(normalized(t)) >= 2 and normalized(t) in q) for t in terms):
            result.append(row)
    return result
