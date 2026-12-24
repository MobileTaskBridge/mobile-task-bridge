"""Private, content-addressed copies of exported pairs and their effective build inputs."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from . import extensions, history, local_web
from .catalog import sha
from .export import choose, scripts

PAIR = ('setup.py', 'evaluator.py')
HASH = re.compile('[0-9a-f]{64}')
ATTEMPT = re.compile('[0-9a-f]{16}-[1-9][0-9]*')


def _json(value):
    # Preserve insertion order in the inputs. It affects the embedded Python literals.
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()


def _hash(data):
    return sha256(data).hexdigest()


def _check(digests):
    if (not isinstance(digests, dict) or set(digests) != set(PAIR)
            or not all(isinstance(d, str) and HASH.fullmatch(d) for d in digests.values())):
        raise ValueError('No verifiable pair of script digests for this event')
    return digests


def _root(ref):
    if not isinstance(ref, str) or not ATTEMPT.fullmatch(ref):
        raise ValueError('Expected an attempt ID')
    root = history.directory() / 'artifacts' / ref
    if root.resolve() != root:
        raise ValueError('History archives must not use links')
    return root


def _read(path):
    if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError('Missing or linked file in artifact: ' + path.name)
    return path.read_bytes()


def _valid(name):
    return name in PAIR or (name.startswith('inputs/') and not any(
        part in ('', '.', '..') or any(c in part for c in '\\:\0') for part in name.split('/')))


def _write(root, files):
    for name, data in files.items():
        if not _valid(name):
            raise ValueError('Invalid archive path')
        dest = root / name
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with dest.open('xb') as stream:
            stream.write(data)


@dataclass
class Snapshot:
    files: dict

    def manifest(self, digests):
        hashes = {name: _hash(data) for name, data in sorted(self.files.items())}
        if {name: hashes.get(name) for name in PAIR} != _check(digests):
            raise ValueError('Scripts do not match the original event digests')
        return _json(dict(schema=1, sha256=hashes))

    @property
    def inputs(self):
        return 'inputs/selection.json' in self.files


def snapshot(raw, plan, pair, *, judge=None, initializer=None):
    """Capture only what the renderer used, never neighboring user files or device state."""
    files = {name: pair[name].encode() for name in PAIR}
    files['inputs/selection.json'] = _json(raw)
    for name, source in [('judge.py', judge), ('initializer.py', initializer)]:
        if source is not None:
            files['inputs/' + name] = source.encode()
    pins, local = [], []
    for app in plan['apps']:
        for patch in app.get('extensions', []):
            pins.append(patch['id'] + '@' + patch['digest'])
            prefix = 'inputs/extensions/' + patch['id'] + '/'
            meta = {k: v for k, v in patch.items() if k not in
                    ('app', 'id', 'changes', 'dependencies', 'digest')}
            files[prefix + 'manifest.json'] = _json(meta)
            files[prefix + 'changes.json'] = _json(patch['changes'])
        if 'local_pin' in app:
            local.append(app['local_pin'])
            _, site = local_web._read(app['local_pin'])
            meta = extensions._metadata(app['id'])
            if sha([meta, app['local_files']]) != app['local_digest']:
                raise ValueError('Local project changed during export')
            prefix = 'inputs/extensions/' + app['id'] + '/'
            files[prefix + 'manifest.json'] = _json({k: v for k, v in meta.items() if k not in ('id', 'status')})
            for path, data in site.items():
                files[prefix + meta['project'] + '/' + path] = data
    files['inputs/recipe.json'] = _json(dict(extensions=pins, local_apps=local))
    return Snapshot(files)


def _load(root, key, digests):
    if not isinstance(key, str) or not HASH.fullmatch(key):
        raise ValueError('Invalid archive ID')
    folder = root / key
    if not folder.exists():
        raise FileNotFoundError('Missing artifact ' + key)
    raw = _read(folder / 'manifest.json')
    if _hash(raw) != key:
        raise ValueError('Damaged archive manifest')
    manifest = json.loads(raw)
    if not isinstance(manifest, dict) or not isinstance(manifest.get('sha256'), dict):
        raise ValueError('Invalid archive manifest')
    files = {}
    for name in manifest['sha256']:
        if not _valid(name):
            raise ValueError('Invalid archive path')
        files[name] = _read(folder / name)
    snap = Snapshot(files)
    if snap.manifest(digests) != raw:
        raise ValueError('Archived file failed integrity check')
    return snap


def save(ref, snap, digests, rollback):
    root = _root(ref)
    manifest = snap.manifest(digests)
    key = _hash(manifest)
    dest = root / key
    if dest.exists():
        _load(root, key, digests)
        return key
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as temp:
        folder = Path(temp)
        _write(folder, snap.files)
        (folder / 'manifest.json').write_bytes(manifest)
        folder.rename(dest)
    rollback.callback(shutil.rmtree, dest, ignore_errors=True)
    return key


def _legacy(root, digests):
    return root / ('import-' + sha(_check(digests)))


def _key(root, event):
    if 'artifact' in event:
        return event['artifact']
    link = _legacy(root, event['digests'])
    if not link.exists() and not link.is_symlink():
        return None
    return _read(link).decode()


def _output(event, base):
    """Only the explicit CLI checks original file paths. The web API reads archives only."""
    paths = event.get('files')
    if not isinstance(paths, list) or len(paths) != 2 or not all(isinstance(p, str) for p in paths):
        return 'unknown'
    files = [Path(p) for p in paths]
    if {f.name for f in files} != set(PAIR) or files[0].parent != files[1].parent:
        return 'unknown'
    folder = event.get('output_dir')
    if not folder and not files[0].is_absolute() and base is None:
        return 'unknown'
    parent = Path(folder) if folder else (base or Path.cwd()) / files[0].parent
    try:
        parent = Path(os.path.abspath(parent))
        if not all((parent / name).is_file() for name in PAIR):
            return 'missing'
        return 'match' if all(_hash(_read(parent / n)) == event['digests'][n] for n in PAIR) else 'changed'
    except (OSError, RuntimeError, ValueError):
        return 'unknown'


def inspect_event(ref, index, event, *, check_output=False, base=None):
    result = dict(event=index, action=event['action'], output='unknown', archive='damaged')
    if 'digests' not in event and 'artifact' not in event:
        return dict(result, archive='legacy')
    try:
        root = _root(ref)
        digests = _check(event.get('digests'))
        if check_output:
            result['output'] = _output(event, base)
        key = _key(root, event)
        if key is None and 'artifact' not in event:
            return dict(result, archive='legacy')
        snap = _load(root, key, digests)
        return dict(result, archive='verified', artifact=key, inputs=snap.inputs)
    except FileNotFoundError:
        result['archive'] = 'missing'
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        pass
    return result


def _versions(attempt):
    return [(i, e) for i, e in enumerate(attempt['events'], 1)
            if e['action'] in ('export', 'draft', 'rebuild', 'batch') and e.get('files')]


def _attempts(ref):
    record = history.read(ref.split('-')[0])
    if ref == record['id']:
        return record['attempts']
    for attempt in record['attempts']:
        if attempt['id'] == ref:
            return [attempt]
    raise ValueError('Unknown attempt ID')


def _select(events, number):
    if number is not None:
        for i, event in events:
            if i == number:
                return i, event
        raise ValueError('Choose an export, draft or rebuild event from history artifacts')
    for i, event in reversed(events):
        if event['action'] in ('export', 'batch') and event['status'] == 'exported':
            return i, event
    raise ValueError('No formal export. Choose the exact draft with --event N.')


def _render(source, recipe, *, params=None, original=None):
    def optional(name):
        path = source / name
        if path.exists() or path.is_symlink():
            return _read(path).decode()

    raw = json.loads(_read(source / 'selection.json'))
    if not isinstance(raw, dict):
        raise ValueError('Expected a JSON selection object')
    if params and raw.get('task', '') == original:
        raw['task'] = history.render_task(original, params)
    judge, init = optional('judge.py'), optional('initializer.py')
    with extensions.archived_registry(source / 'extensions'):
        plan = choose(raw, initializer=init, **recipe)
        pair = scripts(raw, judge=judge, initializer=init, **recipe)
        return snapshot(raw, plan, pair, judge=judge, initializer=init)


def _import(args, events, event, root):
    """Backfill an old pair only with an explicit source and two pre-existing hashes."""
    digests = _check(event.get('digests'))
    if 'artifact' in event:
        raise ValueError('An export with its own archive cannot be replaced')
    source = args.source.resolve(strict=True)
    pair = {name: _read(source / name) for name in PAIR}
    snap = Snapshot(pair)
    snap.manifest(digests)
    if args.inputs:
        original = next((e for _, e in events if e.get('digests') == digests and e['action'] != 'rebuild'), event)
        pins = [p for p in original.get('resources', []) if re.fullmatch(
            rf'(?:local|{extensions.SLUG}/{extensions.SLUG})/{extensions.SLUG}@[0-9a-f]{{64}}', p)]
        recipe = dict(extensions=[p for p in pins if not p.startswith('local/')],
                      local_apps=[p for p in pins if p.startswith('local/')])
        record = history.read(args.id.split('-')[0])
        attempt = next(a for a in record['attempts'] if a['id'] == args.id)
        number = attempt['events'].index(original)
        params = original.get('params') or next((e['params'] for e in reversed(attempt['events'][:number])
                                                if e['action'] == 'instance'), None)
        snap = _render(args.inputs.resolve(strict=True), recipe, params=params,
                       original=original.get('revised') or record['task'])
        snap.manifest(digests)
    with history._transaction() as rollback:
        key = save(args.id, snap, digests, rollback)
        link = _legacy(root, digests)
        if link.exists():
            if _read(link).decode() != key:
                raise ValueError('This pair already has a different archive')
        else:
            with link.open('xb') as stream:
                rollback.callback(link.unlink, missing_ok=True)
                stream.write(key.encode())


def _restore(args, root, event, number):
    digests = _check(event.get('digests'))
    key = _key(root, event)
    if key is None:
        raise ValueError('No archive. Use history archive with a matching original pair first.')
    snap = _load(root, key, digests)
    if (args.rebuild or args.with_inputs) and not snap.inputs:
        raise ValueError('Only the original script pair was archived')
    if args.rebuild:
        with TemporaryDirectory() as temp:
            stage = Path(temp).resolve()
            _write(stage, {k: v for k, v in snap.files.items() if k.startswith('inputs/')})
            recreated = _render(stage / 'inputs', json.loads(snap.files['inputs/recipe.json']))
            recreated.manifest(digests)
            for name in PAIR:
                snap.files[name] = recreated.files[name]
    if args.out.is_symlink():
        raise ValueError('Use a new directory for restoration')
    out = args.out.resolve()
    if out.is_relative_to(history.directory()):
        raise ValueError('Restore outside the history directory')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        _write(out, {k: v for k, v in snap.files.items() if args.with_inputs or k in PAIR})
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise
    return dict(attempt=args.id, event=number, action=event['action'], artifact=key, digests=digests,
                rebuilt=args.rebuild, files=[str(out / n) for n in PAIR])


def execute(args):
    ref = args.id
    if args.operation == 'artifacts':
        return [dict(inspect_event(a['id'], n, e, check_output=True, base=args.base),
                     attempt=a['id'], attempt_status=a['status'])
                for a in _attempts(ref) for n, e in _versions(a)]
    root = _root(ref)
    if args.operation == 'archive':
        with history._lock(history._file(ref.split('-')[0]).with_suffix('.lock')):
            events = _versions(_attempts(ref)[0])
            n, event = _select(events, args.event)
            _import(args, events, event, root)
            return inspect_event(ref, n, event)
    n, event = _select(_versions(_attempts(ref)[0]), args.event)
    return _restore(args, root, event, n)


def configure(sub):
    p = sub.add_parser('artifacts', help='Verify archived versions and original output paths')
    p.add_argument('id', help='Task or attempt ID')
    p.add_argument('--base', type=Path, help='Original working directory for legacy relative paths')
    for op in ('archive', 'restore'):
        p = sub.add_parser(op, allow_abbrev=False, help='Import a legacy pair' if op == 'archive'
                           else 'Recover a verified pair to a new directory')
        p.add_argument('id', help='Attempt ID, including superseded attempts')
        p.add_argument('--event', type=int, help='1-based event number. Defaults to the formal export.')
        if op == 'archive':
            p.add_argument('--from', dest='source', type=Path, required=True, help='Verified old script directory')
            p.add_argument('--inputs', type=Path, help='Optional trusted inputs, checked by recompiling both scripts')
        else:
            p.add_argument('--out', type=Path, required=True)
            p.add_argument('--with-inputs', action='store_true', help='Also restore the inputs/ tree')
            p.add_argument('--rebuild', action='store_true', help='Render from saved inputs and verify both hashes')
