"""Versioned community sources. Only the maintainer registry grants download visibility."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import extensions, local_web, share
from .cases import EXAMPLES, PATCHES
from .catalog import ROOT, sha
from .export import choose, scripts, write_scripts, zip_scripts

COMMUNITY = ROOT.parent / 'community'
SOURCE_NOTICES = ('LICENSE', 'NOTICE.md')
INVALID = (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, SyntaxError, IndexError)
CHECKS = {'reproducible', 'author_tested', 'maintainer_tested', 'independent_review'}
VERSION = r'[1-9][0-9]{0,7}'
COMMON = {'schema', 'id', 'version', 'title', 'summary', 'author', 'license', 'validation', 'apps'}
PRIVATE = re.compile(rb'(?i)(?:/Users/|/home/|[a-z]:[\\/]Users[\\/]|-----BEGIN [A-Z ]*PRIVATE KEY-----'
                     rb'|(?:ghp_|github_pat_|sk-)[a-z0-9_-]{20,}|authorization:\s*bearer\s+\S+)')

# The starter collection shares the exact source of the published cases. There is no
# user-controlled path mapping. A downloaded source tree contains these files in full.
STARTERS = {
    'tasks/diary/1': ('cases/diary', {'selection.json': 'selection.json', 'judge.py': 'judge.py'}),
    'tasks/prices/1': ('cases/prices', {'selection.json': 'selection.json', 'judge.py': 'judge.py'}),
    'tasks/sms/1': ('cases/sms', {'selection.json': 'selection.json', 'judge.py': 'judge.py'}),
    'tasks/classes/1': ('initial-state', {'selection.json': 'classes-selection.json', 'judge.py': 'classes.py'}),
    'initializers/class-schedule/1': ('initial-state', {'initializer.py': 'classes-initializer.py'}),
    'initializers/matching-phones/1': ('cases/prices', {'initializer.py': 'initializer.py'}),
}
for registration in PATCHES['prices']:
    STARTERS['patches/' + registration.split('/')[-1] + '/1'] = (
        'cases/prices', {f'registry/{registration}/{n}': f'registry/{registration}/{n}'
                         for n in ('manifest.json', 'changes.json')})
STARTERS['apps/sms-tables/1'] = ('cases/sms', {
    'registry/local/sms-tables/' + n: 'registry/local/sms-tables/' + n
    for n in ('manifest.json', 'site/index.html', 'site/app.js', 'site/style.css')})


def _strings(items):
    return (isinstance(items, list) and all(isinstance(s, str) and s.strip() for s in items)
            and len(set(items)) == len(items))


def _file(path):
    if (path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1
            or not 0 < path.stat().st_size <= local_web.MAX_BYTES):
        raise ValueError('Use nonempty regular files up to 8 MiB')
    data = path.read_bytes()
    if PRIVATE.search(data):
        raise ValueError('Review possible private paths or credentials in ' + path.name)
    if path.name == 'LICENSE' or path.suffix.lower() in ('.md', '.py', '.json', '.html', '.js', '.css', '.svg'):
        if '\x00' in data.decode('utf-8'):
            raise ValueError('Unexpected binary content')
    return data


def _tree(directory):
    for child in sorted(directory.iterdir()):
        if child.is_symlink() or not child.is_dir() or child.resolve() != child:
            raise ValueError('Unexpected entry ' + child.name)
        yield child


def _sources(folder):
    files = {}
    for path in folder.rglob('*'):
        if path.is_symlink():
            raise ValueError('Links are not allowed')
        if not path.is_dir():
            if len(files) >= 262:
                raise ValueError('Too many files')
            files[path.relative_to(folder).as_posix()] = _file(path)
    return files


def _layout(meta, files, task):
    expected = {'manifest.json'}
    if 'README.md' in files:
        expected.add('README.md')
    if task:
        expected.update(('selection.json', 'README.md'))
        selection = json.loads(files['selection.json'])
        if not any(selection.get(k, '').strip() for k in ('example', 'mai_task')):
            expected.add('judge.py')
    elif meta['level'] == 'L1':
        expected.add('initializer.py')
        if 'options.json' in files:
            expected.add('options.json')
    else:
        local = meta['level'] == 'L4'
        pattern = ('local' if local else extensions.SLUG + '/' + extensions.SLUG) + '/' + extensions.SLUG
        name = meta['registration']
        if not re.fullmatch(pattern, name):
            raise ValueError('Invalid registration')
        target = name if local else name.rsplit('/', 1)[0]
        prefix = 'registry/' + name + '/'
        manifest = prefix + 'manifest.json'
        expected.add(manifest)
        registered = json.loads(files[manifest])
        if registered['level'] != meta['level'] or meta['apps'] != [target]:
            raise ValueError('Registration does not match component')
        if local:
            assets = registered['web']['files']
            local_web.check_local_names(assets)
            if any(Path(f).suffix not in {'.html', '.js', '.css', '.json', '.svg'} for f in assets):
                raise ValueError('Public WebViews currently require text assets (HTML, JS, CSS, JSON, SVG)')
            project = registered['project']
            if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', project) or '..' in project:
                raise ValueError('Invalid WebView directory')
            expected.update(prefix + project + '/' + f for f in assets)
        else:
            expected.add(prefix + 'changes.json')
    if set(files) != expected:
        raise ValueError('Unexpected or missing source files: ' + ', '.join(sorted(set(files) ^ expected)))


@dataclass
class Item:
    path: str
    meta: dict
    files: dict
    refs: list
    revision: str = ''

    @property
    def task(self):
        return self.path.startswith('tasks/')

    @property
    def key(self):
        return self.meta['id'] + '@' + self.meta['version']


def _item(root, path):
    kind, slug, version = path.split('/')
    if (kind not in {'tasks', *share.KINDS.values()} or not share.SLUG.fullmatch(slug)
            or not re.fullmatch(VERSION, version)):
        raise ValueError('Expected a collection, lowercase slug and positive version')
    files = _sources(root / path)
    if root == COMMUNITY and path in STARTERS:
        folder, originals = STARTERS[path]
        if originals.keys() & files.keys():
            raise ValueError('Starter files must come from the original case')
        files.update({name: _file(EXAMPLES / folder / src) for name, src in originals.items()})
    meta = json.loads(files['manifest.json'])
    task = kind == 'tasks'
    fields = {'components'} if task else {'level', 'dependencies'}
    if not task:
        if share.KINDS.get(meta['level']) != kind:
            raise ValueError('Wrong component folder')
        if meta['level'] != 'L1':
            fields.add('registration')
    if (set(meta) != COMMON | fields or type(meta['schema']) is not int or meta['schema'] != 1
            or meta['id'] != slug or meta['version'] != version):
        raise ValueError('Check manifest keys, schema, slug and version')
    for key in ('title', 'summary', 'validation', 'author', 'license'):
        texts = meta[key] if key in ('title', 'summary', 'validation') else [meta[key], meta[key]]
        if (not isinstance(texts, list) or len(texts) != 2 or any(
                not isinstance(s, str) or not s.strip() or len(s) > 1200 for s in texts)):
            raise ValueError('Complete the ' + key + ' field')
    refs = meta['components' if task else 'dependencies']
    if not _strings(refs) or not _strings(meta['apps']) or not meta['apps']:
        raise ValueError('Expected unique apps and versioned references')
    _layout(meta, files, task)
    return Item(path, meta, files, refs)


class Collection:
    """Resolve dependencies within one snapshot. Never use the developer's extensions."""
    def __init__(self, root=None):
        self.pins = json.loads(_file(COMMUNITY / 'registry.json'))
        self.items = {}
        self.submitted = []
        for path in self.pins:
            self.add(COMMUNITY, path)
        if root is not None:
            root = Path(root).absolute()
            if root.is_symlink():
                raise ValueError('Choose an unlinked collection')
            root = root.resolve()
            notices = set()
            for kind in sorted(root.iterdir()):
                if root == COMMUNITY and kind.name == 'registry.json':
                    continue
                # Drafts and older downloads have neither file. A source bundle
                # must carry both unchanged notices from the matching checkout.
                if root != COMMUNITY and kind.name in SOURCE_NOTICES:
                    if _file(kind) != _file(ROOT.parent / kind.name):
                        raise ValueError('Unexpected source notice ' + kind.name)
                    notices.add(kind.name)
                    continue
                if kind.name not in {'tasks', *share.KINDS.values()} or kind.is_symlink():
                    raise ValueError('Unexpected collection entry ' + kind.name)
                for slug in _tree(kind):
                    for version in _tree(slug):
                        path = version.relative_to(root).as_posix()
                        item = self.add(root, path)
                        self.submitted.append(item)
            if notices and notices != set(SOURCE_NOTICES):
                raise ValueError('Expected both LICENSE and NOTICE.md')
            if not self.submitted:
                raise ValueError('No tasks or components')
        for item in self.items.values():
            self.resolve(item, set())
            if item.path in self.pins:
                pin = self.pins[item.path]
                if (set(pin) != ({'revision', 'origin', 'checks', 'scripts'} if item.task
                                else {'revision', 'origin', 'checks'})
                        or pin['origin'] != ('project' if item.path in STARTERS else 'community')
                        or not _strings(pin['checks']) or not set(pin['checks']) <= CHECKS
                        or self.version_digest(item) != pin['revision']):
                    raise ValueError('Check registry pin for ' + item.path)

    def add(self, root, path):
        try:
            item = _item(root, path)
        except INVALID as exc:
            raise ValueError(f'{path}: {exc}') from exc
        key = (item.task, item.key)
        previous = self.items.setdefault(key, item)
        if previous.path != path or previous.files != item.files:
            raise ValueError('Already registered. Choose a new ID or version for ' + path)
        return previous

    def get(self, key, task=False):
        try:
            return self.items[task, key]
        except KeyError:
            raise ValueError('Unknown version ' + key) from None

    def version_digest(self, item):
        if not item.task:
            return item.revision
        pin = self.pins[item.path]['scripts']
        if not re.fullmatch('[0-9a-f]{64}', pin):
            raise ValueError('Invalid script pin')
        return sha([item.revision, pin])

    def resolve(self, item, pending):
        if item.revision:
            return item.revision
        if item.path in pending:
            raise ValueError('Circular dependency at ' + item.path)
        inputs = {k: sha256(v).hexdigest() for k, v in item.files.items()}
        deps = [self.resolve(self.get(k), pending | {item.path}) for k in item.refs]
        item.revision = sha([item.path, inputs, deps])
        return item.revision

    def closure(self, item):
        result = {}

        def visit(current):
            if current.path not in result:
                for ref in current.refs:
                    visit(self.get(ref))
                result[current.path] = current

        visit(item)
        return list(result.values())

    def row(self, item):
        pin = self.pins[item.path]
        fields = dict(origin=pin['origin'], checks=pin['checks'], revision=self.version_digest(item),
                      resolved_components=[c.key for c in self.closure(item) if c is not item],
                      files=sorted(item.files))
        if item.task:
            fields['levels'] = sorted({c.meta['level'] for c in self.closure(item) if not c.task} or {'L0'})
            raw = json.loads(item.files['selection.json'])
            fields['instruction'] = raw.get('task') or choose(raw)['task']
        else:
            fields.update(levels=[item.meta['level']], targets=item.meta['apps'])
        return dict(item.meta, **fields)

    def sources(self, item):
        # Distribution notices belong to the archive, outside the pinned item trees.
        files = {name: _file(ROOT.parent / name) for name in SOURCE_NOTICES}
        files.update({c.path + '/' + name: data for c in self.closure(item) for name, data in c.files.items()})
        return files

    def build(self, item):
        with TemporaryDirectory() as tmp, extensions.archived_registry(Path(tmp).resolve()):
            parts = [c for c in self.closure(item) if not c.task]
            seen = set()
            for c in parts:
                for name, data in c.files.items():
                    if not name.startswith('registry/'):
                        continue
                    if name in seen:
                        raise ValueError('Conflicting registrations at ' + name)
                    seen.add(name)
                    target = extensions.registry() / name.removeprefix('registry/')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open('xb') as stream:
                        stream.write(data)
            return self.compile(item, parts)

    def compile(self, item, parts):
        by_level = {level: [c for c in parts if c.meta['level'] == level] for level in share.KINDS}
        apps = item.meta['apps']
        bundled = {local_web.BUNDLED[k][1] for k in apps if k in local_web.BUNDLED}
        local = [c.meta['registration'] for c in by_level['L4']]
        if not bundled <= set(local):
            raise ValueError('Include the bundled app dependency')
        for key in set(apps) & local_web.BUNDLED.keys():
            name = local_web.BUNDLED[key][1]
            if (self.get(share.BUNDLED[key] + '@1') not in parts or
                    local_web.plans([name])[name]['local_digest'] != local_web.bundled(key)[0]['local_digest']):
                raise ValueError('Use the reviewed bundled app')
        local = [name for name in local if name not in bundled]
        patches = [c.meta['registration'] for c in parts if c.meta['level'] in ('L2', 'L3')]
        seeds = by_level['L1']
        if len(seeds) > 1:
            raise ValueError('Only one initializer per task')
        seed = seeds[0].files['initializer.py'].decode() if seeds else None
        if not item.task:
            level = item.meta['level']
            regs = [self.get(ref).meta.get('registration') for ref in item.refs]
            if level == 'L4':
                if regs:
                    raise ValueError('A standalone WebView cannot require other components')
                local_web.plans(local)
            elif level in ('L2', 'L3'):
                root = item.meta['registration']
                required = extensions.resolve([root])[-1]['dependencies']
                if set(regs) != {apps[0] + '/' + name for name in required}:
                    raise ValueError('Declare exactly the required patch dependencies')
            else:
                options = json.loads(item.files.get('options.json', b'{}'))
                if (not isinstance(options, dict) or set(options) - {'observe', 'restore'}
                        or not set(local) <= set(apps)):
                    raise ValueError('Check initializer options and dependencies')
                plan = choose(dict(apps=apps, **options), local_apps=local, initializer=seed)
                if patches or [p['id'] for p in plan['apps'] if 'initializer' in p] != apps:
                    raise ValueError('Check initializer targets and dependencies')
            return
        raw = json.loads(item.files['selection.json'])
        options = dict(extensions=patches, local_apps=local, initializer=seed)
        plan = choose(raw, **options)
        if not plan['task'] or not (plan['example'] or 'judge.py' in item.files):
            raise ValueError('Provide a task instruction and a grading rule')
        if [p['id'] for p in plan['apps']] != apps:
            raise ValueError('Check the task app IDs and order')
        pair = scripts(raw, judge=item.files.get('judge.py', b'').decode() or None, **options)
        if item.path in self.pins and sha(pair) != self.pins[item.path]['scripts']:
            raise ValueError('Task rebuild does not match its registered scripts: ' + item.path)
        return pair


    def report(self):
        report = {}
        for item in self.submitted or self.items.values():
            pair = self.build(item)
            if pair:
                digest = sha(pair)
                report[item.path] = dict(revision=sha([item.revision, digest]), scripts=digest)
            else:
                report[item.path] = dict(revision=item.revision)
        return report


def check(root=None):
    """Return candidate digest pins without approving or running any submitted code."""
    try:
        return Collection(root).report()
    except INVALID as exc:
        raise ValueError('Community check failed: ' + str(exc)) from exc


def index():
    approved = Collection()
    return {key: [approved.row(i) for i in approved.items.values() if i.task == task]
            for key, task in (('tasks', True), ('components', False))}


def download(body):
    if (set(body) != {'id', 'version', 'kind', 'revision'} or not all(isinstance(v, str) for v in body.values())
            or body['kind'] not in ('task', 'source', 'component')):
        raise ValueError('Expected kind, id, version and revision')
    collection = Collection()
    item = collection.get(body['id'] + '@' + body['version'], body['kind'] != 'component')
    if collection.version_digest(item) != body['revision']:
        raise ValueError('Stale revision')
    if body['kind'] == 'task':
        payload = zip_scripts(collection.build(item))
    else:
        output = BytesIO()
        with ZipFile(output, 'w') as archive:
            for name, data in sorted(collection.sources(item).items()):
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
        payload = output.getvalue()
    return f"mtb-{body['kind']}-{item.meta['id']}-v{item.meta['version']}.zip", payload


def configure(parser):
    actions = parser.add_subparsers(dest='community_cmd', required=True)
    actions.add_parser('list', help='Browse the approved registry')
    validate = actions.add_parser('check', allow_abbrev=False, help='Validate pins or a private submission tree')
    validate.add_argument('--root', type=Path, help='Scan this submission without registering it')
    for command in ('get', 'export'):
        p = actions.add_parser(command, allow_abbrev=False)
        p.add_argument('key', help='Exact ID@version')
        p.add_argument('--revision', help='Require this exact SHA-256 revision from a shared command')
        p.add_argument('--out', required=True, type=Path, help='A new directory')
        if command == 'export':
            p.add_argument('--root', type=Path, help='Render a checked private submission without registering it')
        if command == 'get':
            p.add_argument('--task', action='store_true', help='Get the task inputs along with dependencies')


def execute(args):
    if args.community_cmd == 'list':
        return index()
    if args.community_cmd == 'check':
        return check(args.root)
    root = getattr(args, 'root', None)
    try:
        collection = Collection(root)
        item = collection.get(args.key, args.community_cmd == 'export' or args.task)
        if root is not None:
            if item not in collection.submitted:
                raise ValueError('Task missing from the submitted directory')
            digest = collection.report()[item.path]['revision']
        else:
            digest = collection.version_digest(item)
        if args.revision is not None and args.revision != digest:
            raise ValueError('Revision mismatch. Use the matching Mobile Task Bridge checkout and version.')
        if args.community_cmd == 'export':
            if args.out.exists() or args.out.is_symlink():
                raise ValueError('Choose a new output directory')
            files = write_scripts(collection.build(item), args.out)
        else:
            material = collection.sources(item)
            share.write_sources(args.out, material)
            files = sorted(material)
    except INVALID as exc:
        raise ValueError('Cannot retrieve community version: ' + str(exc)) from exc
    return dict(key=item.key, revision=digest, files=files)
