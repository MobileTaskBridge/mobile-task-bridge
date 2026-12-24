"""Inspect one immutable history event and stage its sources for private review."""
import ast
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil

from . import artifacts, extensions, history, local_web
from .catalog import EXAMPLES, sha

SLUG = re.compile('[a-z0-9][a-z0-9-]{0,62}')
KINDS = {'L1': 'initializers', 'L2': 'patches', 'L3': 'patches', 'L4': 'apps'}
BUNDLED = {local_web.SMS_TABLES: 'sms-tables'}
WARNINGS = {
    'en': [
        'Local draft only. Review all text, code and assets for personal data, secrets and redistribution rights.',
        'Fill in the bilingual metadata, author, license and validation notes. Re-test after edits. Nothing is uploaded.',
    ],
    'zh': [
        '草稿只保存在本地。请逐项检查任务、代码和资源，移除个人信息和密钥，确认有权分享。',
        '请补全中英文说明、作者、许可和验证记录，修改后重新测试。此操作不会上传文件。',
    ],
}
README = """# Private draft / 本地草稿

Document the goal, prerequisites, reset procedure, expected outcomes and limits.
Explain how to reproduce the positive and negative checks with synthetic data.
Review every file before sharing. Remove private data and verify asset licenses.

请写清任务目标、环境要求、重置方法、预期结果和已知限制。
请用合成数据说明如何复现正反例。分享前逐一检查文件，移除隐私信息并核实授权。
"""


@dataclass
class Component:
    id: str
    level: str
    apps: list
    files: dict
    dependencies: list
    registration: str = ''

    def summary(self):
        return dict(id=self.id, level=self.level, apps=self.apps, files=list(self.files),
                    dependencies=self.dependencies)


def _registration(files, pin, local, known):
    """Extract registered inputs only, in pinned recipe order. Never consult the live registry."""
    name, _, digest = pin.partition('@')
    path = ('local' if local else extensions.SLUG + '/' + extensions.SLUG) + '/' + extensions.SLUG
    if not re.fullmatch(path, name) or name in known or not artifacts.HASH.fullmatch(digest):
        raise ValueError('Bad registration')
    prefix = 'inputs/extensions/' + name + '/'
    raw = files[prefix + 'manifest.json']
    meta = json.loads(raw)
    level = meta['level']
    assets = {'manifest.json': raw}
    dependencies = []
    if local:
        app = name
        project = meta['project']
        if level != 'L4' or '..' in project or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', project):
            raise ValueError('Bad local app')
        names = meta['web']['files']
        local_web.check_local_names(names)
        for filename in names:
            asset = project + '/' + filename
            assets[asset] = files[prefix + asset]
    else:
        app = name.rsplit('/', 1)[0]
        if level not in ('L2', 'L3'):
            raise ValueError('Bad patch')
        dependencies = [known[app + '/' + req].id for req in meta.get('requires', [])]
        assets['changes.json'] = files[prefix + 'changes.json']
    slug = name.replace('/', '-').replace('_', '-')[:50] + '-' + digest[:12]
    sources = {'registry/' + name + '/' + key: data for key, data in assets.items()}
    return Component(slug, level, [app], sources, dependencies, name)


def _ingredients(files):
    raw = json.loads(files['inputs/selection.json'])
    recipe = json.loads(files['inputs/recipe.json'])
    if set(recipe) != {'extensions', 'local_apps'}:
        raise ValueError('Unsupported recipe')
    known = {}
    for field in ('extensions', 'local_apps'):
        for pin in recipe[field]:
            part = _registration(files, pin, field == 'local_apps', known)
            known[part.registration] = part
    local = {name: part.id for name, part in known.items() if part.level == 'L4'}
    ids = raw.get('apps', [])
    if not ids and raw.get('example'):
        ids = EXAMPLES[raw['example']]['apps']
    apps = local_web.merge_ids(ids, local)
    if not apps or any(p.apps[0] not in apps for p in known.values()):
        raise ValueError('Missing app')
    parts = list(known.values())
    if 'inputs/initializer.py' in files:
        source = files['inputs/initializer.py']
        # TARGETS is a literal in the L1 contract. Never import submitted code.
        tree = ast.parse(source)
        assignment = tree.body[1 if ast.get_docstring(tree) is not None else 0]
        targets = ast.literal_eval(assignment.value)
        if not isinstance(targets, dict) or not targets or not targets.keys() <= set(apps):
            raise ValueError('Bad initializer')
        required = {**BUNDLED, **local}
        deps = [required[app] for app in targets if app in required]
        inputs = {'initializer.py': source}
        options = {}
        for key in ('observe', 'restore'):
            scoped = {k: v for k, v in raw.get(key, {}).items() if k in targets}
            if scoped:
                options[key] = scoped
        if options:
            inputs['options.json'] = (json.dumps(options, sort_keys=True, indent=2) + '\n').encode()
        parts.append(Component('initializer-' + sha([sha256(source).hexdigest(), options])[:12],
                               'L1', list(targets), inputs, deps))
    if len({p.id for p in parts}) != len(parts):
        raise ValueError('Ambiguous component ID')
    task = {'selection.json': files['inputs/selection.json']}
    if 'inputs/judge.py' in files:
        task['judge.py'] = files['inputs/judge.py']
    elif not (raw.get('example') or raw.get('mai_task')):
        raise ValueError('Missing custom judge')
    task['README.md'] = README.encode()
    return apps, task, parts


def _source_id(files, registration):
    # History serializes registry JSON compactly. Ignore JSON formatting in
    # registration metadata, but compare all WebView assets and code byte for byte.
    prefix = 'registry/' + registration + '/'
    metadata = {'options.json', prefix + 'manifest.json', prefix + 'changes.json'}
    return {k: sha(json.loads(v)) if k in metadata else sha256(v).hexdigest()
            for k, v in files.items() if k not in ('manifest.json', 'README.md')}


def _inspect(attempt, event, lang):
    if (lang not in ('en', 'zh') or not isinstance(attempt, str) or not artifacts.ATTEMPT.fullmatch(attempt)
            or type(event) is not int or event < 1):
        raise ValueError('Expected an exact attempt ID, positive event number and en or zh')
    try:
        root = artifacts._root(attempt)
        row = artifacts._attempts(attempt)[0]
        _, entry = artifacts._select(artifacts._versions(row), event)
        if entry['action'] not in ('export', 'batch') or entry['status'] != 'exported':
            raise ValueError('Not a formal export')
        key = entry['artifact']
        snap = artifacts._load(root, key, entry['digests'])
        apps, task, parts = _ingredients(snap.files)
    except (OSError, AttributeError, KeyError, IndexError, RuntimeError, TypeError, ValueError, SyntaxError):
        # Web callers must not receive private paths, task text or source snippets.
        raise ValueError('请选择归档完整、包含构建输入的正式导出记录。自定义任务还需包含 judge.py。'
                         if lang == 'zh' else
                         'Choose a formal export with intact archived inputs and a judge.py for custom tasks.') from None
    levels = {part.level for part in parts}
    if any(app in BUNDLED for app in apps):
        levels.add('L4')
    info = dict(attempt=attempt, event=event, revision=sha([attempt, event, key]), apps=apps,
                levels=sorted(levels or {'L0'}), task_files=list(task),
                components=[p.summary() for p in parts], warnings=list(WARNINGS[lang]))
    # Advisory matches only. Keep the exact private inputs until a human or agent
    # reviews each proposed reference and verifies the resulting rebuild.
    from . import community
    try:
        library = community.Collection()
        script_id = sha({name: snap.files[name].decode() for name in artifacts.PAIR})
        info['matching_tasks'] = [item.key for item in library.items.values()
                                  if item.task and library.pins[item.path]['scripts'] == script_id]
        for part, summary in zip(parts, info['components']):
            source_id = _source_id(part.files, part.registration)
            summary['matching_sources'] = [
                item.key for item in library.items.values() if not item.task and item.meta['level'] == part.level
                and _source_id(item.files, part.registration) == source_id]
    except community.INVALID:
        info['warnings'].append('社区版本暂时无法核对。' if lang == 'zh' else 'Community versions could not be checked.')
    return info, task, parts


def preview(attempt, event, lang='en'):
    """Return metadata only. No writes, Python execution or reads of the original output directory."""
    return _inspect(attempt, event, lang)[0]


def _manifest(slug, apps, **fields):
    data = dict(schema=1, id=slug, version='1', title=['', ''], summary=['', ''], author='', license='',
                validation=['', ''], apps=apps, **fields)
    return (json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode()


def _stage(slug, only, apps, task, parts):
    if not SLUG.fullmatch(slug):
        raise ValueError('Use a lowercase task slug with digits or hyphens, up to 63 characters')
    chosen = set(only)
    if chosen - {p.id for p in parts}:
        raise ValueError('Use only component IDs listed by share inspect')
    # The archive recipe is dependency-first. Expand in reverse, then preserve its original order.
    for part in reversed(parts):
        if part.id in chosen:
            chosen.update(part.dependencies)
    files = {}
    if not only:
        refs = [BUNDLED[app] + '@1' for app in apps if app in BUNDLED] + [p.id + '@1' for p in parts]
        prefix = f'tasks/{slug}/1/'
        files[prefix + 'manifest.json'] = _manifest(slug, apps, components=refs)
        files.update({prefix + path: data for path, data in task.items()})
    for part in parts:
        if only and part.id not in chosen:
            continue
        prefix = f'{KINDS[part.level]}/{part.id}/1/'
        fields = dict(level=part.level, dependencies=[dep + '@1' for dep in part.dependencies])
        if part.registration:
            fields['registration'] = part.registration
        files[prefix + 'manifest.json'] = _manifest(part.id, part.apps, **fields)
        files.update({prefix + path: data for path, data in part.files.items()})
    return files


def write_sources(folder, files):
    target = Path(os.path.abspath(folder))
    if ('..' in folder.parts or target.resolve() != target or target.is_symlink() or target.exists()
            or target.is_relative_to(history.directory())):
        raise ValueError('Choose a new, unlinked draft directory outside task history')
    target.mkdir(mode=0o700, parents=True)
    try:
        for name, data in files.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(data)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise


def configure(parser):
    sub = parser.add_subparsers(dest='share_action', required=True)
    for action in ('inspect', 'draft'):
        cmd = sub.add_parser(action, allow_abbrev=False)
        cmd.add_argument('attempt')
        cmd.add_argument('--event', type=int, required=True)
        cmd.add_argument('--lang', choices=('en', 'zh'), default='en')
        if action == 'draft':
            cmd.add_argument('--revision', required=True, help='Revision from share inspect')
            cmd.add_argument('--id', required=True, help='New task slug')
            cmd.add_argument('--out', type=Path, required=True, help='New private review directory')
            cmd.add_argument('--only', default=[], action='append', metavar='ID',
                             help='Stage just this component and its dependencies. Repeat to combine.')


def execute(args):
    info, task, parts = _inspect(args.attempt, args.event, args.lang)
    if args.share_action == 'inspect':
        return info
    if args.revision != info['revision']:
        raise ValueError('Revision mismatch. Inspect this exact event again.')
    files = _stage(args.id, args.only, info['apps'], task, parts)
    write_sources(args.out, files)
    return dict(revision=info['revision'], files=list(files), warnings=info['warnings'],
                check=['python3', '-m', 'mtb', 'community', 'check', '--root', str(args.out)])
