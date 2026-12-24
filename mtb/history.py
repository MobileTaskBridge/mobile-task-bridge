"""Local authoring history. A task can have many attempts, each with ordered events.

Only the CLI writes history. Portable scripts, public pages and catalog lookups do not.
"""
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from hashlib import sha256
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import tempfile

from .catalog import ROOT, sha

LEVELS = ('L1', 'L2', 'L3', 'L4')
REVIEW_MODES = ('ask', 'standard', 'enhanced')
DESIGN_MODES = ('ask', 'allow', 'forbid')
CLOSED = {'superseded', 'reviewed', 'declined', 'deferred', 'completed', 'failed', 'skipped'}
DECISIONS = {'approve': 'building', 'accept-plan': 'reviewed', 'alternatives': 'alternatives',
             'reject': 'analyzing', 'revise': 'analyzing', 'defer': 'deferred', 'decline': 'declined'}
UPDATES = ('blocked', 'failed', 'validating', 'completed', 'deferred', 'declined', 'skipped')


def directory():
    location = Path(os.environ.get('MTB_HISTORY_DIR') or ROOT.parent / 'out' / 'history').absolute()
    return location.parent.resolve() / location.name


def _file(key):
    if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{16}', key):
        raise ValueError('Expected a task ID from mtb history')
    path = directory() / (key + '.json')
    if path.resolve() != path:
        raise ValueError('History must use a real local directory without links')
    return path


def read(key):
    data = json.loads(_file(key).read_bytes())
    if (not isinstance(data, dict) or data.get('id') != key or data.get('schema') != 1
            or not isinstance(data.get('attempts'), list)):
        raise ValueError('Invalid local history file ' + key)
    return data


def list_tasks():
    return sorted((read(p.stem) for p in directory().glob('????????????????.json')
                   if re.fullmatch('[a-f0-9]{16}', p.stem)), key=lambda row: row['updated'], reverse=True)


@contextmanager
def _lock(lock):
    lock.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError('Task is being updated. Retry after the other writer finishes.') from None
    os.close(fd)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


_rollback = ContextVar('artifact_rollback')


@contextmanager
def _transaction():
    """Undo new files on exceptions, including failure to commit the task JSON."""
    with ExitStack() as stack:
        token = _rollback.set(stack)
        try:
            yield stack
            stack.pop_all()
        finally:
            _rollback.reset(token)


@contextmanager
def _edit(key, task=None):
    """One atomic JSON document per task. Never overwrite a concurrent change."""
    path = _file(key)
    with _lock(path.with_suffix('.lock')), _transaction():
        if path.exists() or task is None:
            data = read(key)
            before = deepcopy(data)
            if task is not None and data['task'] != task:
                raise ValueError('Task identity changed')
        else:
            data = dict(schema=1, id=key, task=task, attempts=[])
            before = None
        yield data
        if data == before:
            return
        last = data['attempts'][-1]
        data.update(updated=last['events'][-1]['at'], status=last['status'])
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            tmp = Path(stream.name)
            stream.write((json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode())
        try:
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 4000 or '\x00' in value:
        raise ValueError('Provide nonempty text of at most 4000 characters')
    return value.strip()


def review_mode(attempt):
    """Legacy attempts ask after basic validation. Do not migrate the stored events."""
    first = (attempt.get('events') or [{}])[0]
    mode = attempt.get('review_mode', first.get('review_mode', 'ask'))
    return mode if mode in REVIEW_MODES else 'ask'


def design_mode(rules):
    if 'design_mode' in rules:
        return rules['design_mode']
    if 'L4' in rules['forbidden']:
        return 'forbid'
    return 'allow' if rules['allow_design'] else 'ask'


def policy(allow=(), forbid=(), allow_design=False, *, design=None):
    allowed, forbidden = set(allow), set(forbid)
    if type(allow_design) is not bool or design is not None and (
            design not in DESIGN_MODES or allow_design and design != 'allow'):
        raise ValueError('Specify one design policy: allow, ask or forbid')
    allow_design = allow_design or design == 'allow'
    if (not (allowed | forbidden) <= set(LEVELS) or allowed & forbidden
            or (allow_design and 'L4' not in allowed)):
        raise ValueError('Use separate allowed and forbidden levels. --allow-design requires --allow L4.')
    rules = dict(allowed=sorted(allowed), forbidden=sorted(forbidden), allow_design=allow_design)
    # Preserve the request hashes of existing batches for all legacy policies.
    if design is not None and design != design_mode(rules):
        rules['design_mode'] = design
    return rules


def authorization(rules, levels, changes, local_apps=()):
    """Check both declared changes and implicit reuse of any other pinned local apps."""
    needed = set(levels) | {c['level'] for c in changes}
    local = [c for c in changes if c['level'] == 'L4']
    new = {c['app'] for c in local if not c['reuse']}
    if new and not any(c['reuse'] for c in local) and not set(local_apps) - new:
        needed.discard('L4')
    if needed.intersection(rules['forbidden']) or new and design_mode(rules) == 'forbid':
        return 'forbid'
    if needed.issubset(rules['allowed']) and (not new or design_mode(rules) == 'allow'):
        return 'allow'
    return 'ask'


def _undo_write(paths, digests):
    for value in paths:
        path = Path(value)
        try:
            if not path.is_symlink() and sha256(path.read_bytes()).hexdigest() == digests[path.name]:
                path.unlink()
        except OSError:
            pass


def _append(attempt, action, status, *, snapshot=None, write=None, **fields):
    if snapshot is not None:
        from .artifacts import save
        rollback = _rollback.get()
        fields['artifact'] = save(attempt['id'], snapshot, fields['digests'], rollback)
        if write is not None:
            fields['files'] = write()
            rollback.callback(_undo_write, fields['files'], fields['digests'])
        fields['output_dir'] = str(Path(fields['files'][0]).parent.resolve())
    event = dict(at=datetime.now(timezone.utc).isoformat(), action=action, status=status)
    event.update({k: v for k, v in fields.items() if v is not None})
    attempt['events'].append(event)
    attempt['status'] = status
    return _result(attempt, event)


def _result(attempt, event):
    status, action = event['status'], event['action']
    result = dict(attempt=attempt['id'], **event)
    result['review_mode'] = review_mode(attempt)
    if action == 'update' and status == 'completed':
        result['next_review'] = {'ask': 'offer', 'standard': 'skip', 'enhanced': 'review'}[result['review_mode']]
    if status in ('pending', 'blocked'):
        options = ['alternatives', 'revise', 'reject', 'defer', 'decline']
        if event.get('changes'):
            options.insert(0, 'accept-plan')
        if event.get('token') and action == 'propose':
            options.insert(0, 'approve')
        result['choices'] = options
    return result


def _policy_event(attempt):
    return next(e for e in reversed(attempt['events']) if e['action'] in ('policy', 'start', 'retry'))


def _open_attempt(data, rules, source, note, review='ask'):
    if review not in REVIEW_MODES:
        raise ValueError('Expected review_mode to be ask, standard or enhanced')
    attempts = data['attempts']
    attempt = dict(id=f"{data['id']}-{len(attempts) + 1}", review_mode=review, events=[])
    if attempts and attempts[-1]['status'] not in CLOSED:
        _append(attempts[-1], 'superseded', 'superseded', note=attempt['id'])
    attempts.append(attempt)
    source = source or ('flags' if rules['allowed'] or rules['forbidden'] or 'design_mode' in rules else 'default')
    return _append(attempt, 'start' if len(attempts) == 1 else 'retry', 'analyzing',
                   note=note, policy_source=source, review_mode=review, **dict(rules, design_mode=design_mode(rules)))


def start(task, *, key=None, allow=(), forbid=(), allow_design=False, design_mode=None,
          note=None, policy_source=None, review_mode='ask'):
    task = _text(task)
    rules = policy(allow, forbid, allow_design, design=design_mode)
    with _edit(key or token_hex(8), task) as data:
        return _open_attempt(data, rules, policy_source, note, review_mode)


def unique_fields(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError('Duplicate JSON field ' + name)
        result[name] = value
    return result


def parse_policy(args):
    """Only explicit CLI options or a separate file convey preauthorization."""
    flags = bool(args.allow or args.forbid or args.design_mode)
    if sum((flags, args.ask, args.policy is not None, getattr(args, 'inherit_policy', False))) > 1:
        raise ValueError('Choose one policy source: --policy, --ask, --inherit-policy or explicit flags')
    source = 'ask' if args.ask else 'flags' if flags else 'default'
    review = getattr(args, 'review', None)
    if args.policy is None:
        rules = policy(args.allow, args.forbid, design=args.design_mode)
    else:
        data = json.loads(args.policy.read_bytes(), object_pairs_hook=unique_fields)
        fields = {'allowed', 'forbidden', 'allow_design', 'design_mode', 'review_mode'}
        if (not isinstance(data, dict) or not data or set(data) - fields
                or type(data.get('allow_design', False)) is not bool
                or data.get('review_mode', 'ask') not in REVIEW_MODES
                or data.get('design_mode', 'ask') not in DESIGN_MODES
                or ('design_mode' in data and 'allow_design' in data
                    and data['allow_design'] != (data['design_mode'] == 'allow'))
                or any(not isinstance(data[field], list)
                       or any(level not in LEVELS for level in data[field])
                       for field in ('allowed', 'forbidden') if field in data)):
            raise ValueError('Invalid standalone policy. Check allowed, forbidden, allow_design, design_mode and review_mode.')
        if review and 'review_mode' in data and review != data['review_mode']:
            raise ValueError('Conflicting --review and policy review_mode')
        review = data.get('review_mode', review)
        rules = policy(data.get('allowed', []), data.get('forbidden', []),
                       data.get('allow_design', False), design=data.get('design_mode'))
        source = 'file'
    return rules, source, review


def register_task(task, rules, source=None, *, new=False, review_mode='ask'):
    """Prevent accidental forks without borrowing another request's consent."""
    task = _text(task)
    with _lock(_file(sha(task)[:16]).with_suffix('.register.lock')):
        if not new:
            for row in list_tasks():
                # Batch rows have their own identity (manifest, row ID, original text).
                # Never suggest using a batch decision to authorize a separate CLI request.
                if task == row['task'] and not any(
                        e['action'] == 'batch' for e in row['attempts'][0]['events']):
                    ref = row['attempts'][-1]['id']
                    raise ValueError(f'Already registered: {ref}. Use --attempt {ref} for this build, '
                                     f'history retry {row["id"]} for a new attempt, or history start --new '
                                     'for an independent request.')
        return start(task, allow=rules['allowed'], forbid=rules['forbidden'],
                     allow_design=rules['allow_design'], design_mode=rules.get('design_mode'),
                     policy_source=source, review_mode=review_mode)


def register(args):
    rules, source, review = parse_policy(args)
    if args.operation == 'retry':
        key = args.id.split('-')[0]
        with _edit(key) as data:
            previous = data['attempts'][-1]
            if args.id not in (key, previous['id']):
                raise ValueError('Use the task ID or the latest attempt ID')
            if args.inherit_policy:
                if previous['status'] in ('declined', 'deferred') or any(
                        e['action'] in DECISIONS and e['action'] != 'approve' for e in previous['events']):
                    raise ValueError('A user decision changed the scope. Restate the current policy explicitly.')
                old = _policy_event(previous)
                rules = policy(old['allowed'], old['forbidden'], old['allow_design'], design=old.get('design_mode'))
                source = 'inherit'
            result = _open_attempt(data, rules, source, None, review or 'ask')
    else:
        result = register_task(args.task, rules, source, new=args.new, review_mode=review or 'ask')
    if source == 'default':
        result['notice'] = ('Only L0 is automatic. If the user already specified a policy, record it now with '
                            'history policy ' + result['attempt'] + ' --note REASON and the explicit policy flags.')
    return result


def record_policy(ref, rules, source, note, review=None):
    """Correct an omitted declaration. Never turn a human decision into blanket consent."""
    if source not in ('flags', 'file') or not (rules['allowed'] or rules['forbidden'] or 'design_mode' in rules):
        raise ValueError('Provide the omitted user policy with --allow/--forbid or --policy')
    with _edit(ref.split('-')[0]) as data:
        a = _current(data, ref)
        if review and review != review_mode(a):
            raise ValueError('history policy corrects environment permissions only. Keep the existing review mode.')
        first = a['events'][0]
        if (first['allowed'] or first['forbidden'] or first.get('policy_source', 'default') != 'default'
                or any(e['action'] not in ('start', 'retry', 'instance', 'draft', 'review', 'propose')
                       or e.get('actual') for e in a['events'])):
            raise ValueError('Only an omitted initial policy can be recorded before work or a decision. Use history retry.')
        result = _append(a, 'policy', 'analyzing', note=_text(note), policy_source=source,
                         **dict(rules, design_mode=design_mode(rules)))
        result['notice'] = 'Submit the full proposal again. Any earlier token has expired.'
        return result


def check_params(params):
    if not isinstance(params, dict) or not params:
        raise ValueError('Expected a nonempty object of instance parameters')
    for key, value in params.items():
        if (not isinstance(key, str) or _text(key) != key or type(value) not in (str, int, float, bool)
                or isinstance(value, str) and (not value.strip() or '\x00' in value)):
            raise ValueError('Use nonblank parameter names and simple values')
    _text(json.dumps(params, ensure_ascii=False, allow_nan=False))
    return params


def render_task(task, params=None):
    if params is None:
        return task
    suffix = json.dumps(check_params(params), ensure_ascii=False, sort_keys=True, allow_nan=False)
    return _text(task.strip() + '\n\n' + suffix)


def instance(ref, params):
    with _edit(ref.split('-')[0]) as data:
        a = _current(data, ref)
        if any(e['action'] not in ('start', 'retry', 'policy', 'draft', 'instance') for e in a['events']):
            raise ValueError('Specify parameters before the proposal or use history retry for another instance')
        text = render_task(data['task'], check_params(params))
        result = _append(a, 'instance', 'analyzing', params=params)
        result['task'] = text
        return result


def task_for_export(ref, raw, data=None):
    data = data or read(ref.split('-')[0])
    a = data['attempts'][-1]
    if ref != a['id']:
        raise ValueError('Use the latest attempt ID')
    if raw.get('example') or raw.get('mai_task'):
        if any(e['action'] == 'instance' for e in a['events']):
            raise ValueError('Instance parameters are for custom tasks only')
        if not raw.get('task') and data['task'] != 'App setup':
            from .export import choose
            if choose(raw)['task'] != data['task']:
                raise ValueError('Keep the registered task when using a fixed example')
            return raw
    original = data['task']
    task = raw.get('task', '')
    if not isinstance(task, str) or (task.strip() or 'App setup') != original:
        raise ValueError('Keep the registered original text in the selection. Use history instance ' + ref +
                         ' --params JSON for unspecified values. A revised task needs separate consent.')
    params = next((e['params'] for e in reversed(a['events']) if e['action'] == 'instance'), None)
    return dict(raw, task=render_task(original, params)) if params else raw


def _current(data, ref):
    attempt = data['attempts'][-1]
    if ref != attempt['id'] or attempt['status'] in CLOSED:
        raise ValueError('Attempt closed or superseded. Use history retry with the task ID.')
    return attempt


def log(ref, action, status, **fields):
    with _edit(ref.split('-')[0]) as data:
        return _append(_current(data, ref), action, status, **fields)


def check_changes(changes):
    if not isinstance(changes, list) or not changes:
        raise ValueError('Describe each proposed change in a list')
    for change in changes:
        required = {'level', 'app', 'size', 'scope', 'problem', 'impact'}
        if (not isinstance(change, dict) or not required <= change.keys()
                or change.keys() - required - {'reuse', 'design'}
                or change['level'] not in LEVELS or change['size'] not in ('small', 'medium', 'large')
                or type(change.get('reuse', False)) is not bool):
            raise ValueError('Expected level, app, problem, scope, size (small/medium/large) and impact')
        for k, v in change.items():
            if k != 'reuse':
                _text(v)
        if change['level'] == 'L4':
            if 'reuse' not in change or not change.get('design'):
                raise ValueError('L4 needs reuse (true/false) and design including other useful workflows')
    return changes


def propose(ref, changes, note=None):
    check_changes(changes)
    with _edit(ref.split('-')[0]) as data:
        a = _current(data, ref)
        if any(e['status'] == 'exported' for e in a['events']):
            raise ValueError('Start a retry to change an exported plan')
        first = _policy_event(a)
        levels = sorted({c['level'] for c in changes})
        permission = authorization(first, levels, changes)
        status = 'pending'
        if permission == 'forbid':
            status = 'blocked'
        elif permission == 'allow' and not any(e['action'] in ('reject', 'revise', 'alternatives')
                                               for e in a['events']):
            status = 'building'
        token = sha([ref, len(a['events']), changes, note]) if status == 'pending' else None
        return _append(a, 'propose', status, changes=changes, proposed=levels, note=note,
                       apps=sorted({c['app'] for c in changes}), token=token)


def decide(ref, decision, token=None, note=None):
    with _edit(ref.split('-')[0]) as data:
        a = _current(data, ref)
        latest = a['events'][-1]
        if a['status'] not in ('pending', 'blocked'):
            raise ValueError('There is no open proposal')
        if decision == 'accept-plan' and not latest.get('changes'):
            raise ValueError('Record the proposal details first. This decision never permits work.')
        if token and token != latest.get('token'):
            raise ValueError('Stale proposal token')
        if decision == 'approve' and (not token or latest['action'] != 'propose' or a['status'] != 'pending'):
            raise ValueError('Approve a pending proposal with its current token. See docs/review.md.')
        return _append(a, decision, DECISIONS[decision], note=note, token=token)


def requirements(spec):
    """Determine all levels from the compiled plan, including transitive patches."""
    changes = []
    for app in spec['apps']:
        key = app['id']
        if 'initializer' in app:
            changes.append(('L1', key, 'initializer@' + app['initializer']['sha256']))
        for patch in app.get('extensions', []):
            changes.append((patch['level'], key, patch['id'] + '@' + patch['digest']))
        if 'local_pin' in app or 'bundled_pin' in app:
            changes.append(('L4', key, app.get('local_pin') or app['bundled_pin']))
    return changes


def details(spec):
    changes = requirements(spec)
    return dict(apps=[a['id'] for a in spec['apps']], proposed=sorted({c[0] for c in changes}),
                resources=sorted({c[2] for c in changes}))


def _check_export(a, spec, tracked):
    """A decision covers this attempt, original text and named app/level pairs only."""
    events = a['events']
    first = _policy_event(a)
    if a['status'] in ('pending', 'blocked', 'alternatives'):
        raise ValueError('Resolve this attempt in chat before exporting. See mtb history and docs/review.md.')
    if any(e['status'] == 'exported' for e in events):
        raise ValueError('This attempt already exported a pair. Use history retry for another build.')
    approved = set()
    # A draft without a judge does not consume a proposal or an approval.
    last = next(e for e in reversed(events) if e['action'] != 'draft')
    if last['action'] == 'approve' or (last['action'] == 'propose' and last['status'] == 'building'):
        proposal = next(e for e in reversed(events) if e['action'] == 'propose')
        approved = {(c['level'], c['app']) for c in proposal['changes']}
    needed = {(level, app) for level, app, _ in requirements(spec)}
    # Once a user has objected, prior blanket permissions cannot silently override the response.
    explicit = any(e['action'] in ('reject', 'revise', 'alternatives') for e in events)
    missing = sorted((level, app) for level, app in needed - approved
                     if tracked or explicit or level not in first['allowed'])
    if missing:
        blocked = any(level in first['forbidden'] for level, _ in missing)
        return _append(a, 'review', 'blocked' if blocked else 'pending', **details(spec),
                   note='Use history propose to describe the problem, size, scope and impact. Discuss unapproved changes in chat. See docs/review.md.',
                   missing=[dict(level=l, app=k) for l, k in missing])
    return None


def deliver(ref, raw, spec, tracked, digests, resources, draft, write, snapshot):
    """Check the active decision and record a write under one task lock."""
    with _edit(ref.split('-')[0]) as data:
        current = task_for_export(ref, raw, data)
        if not spec['example'] and current.get('task', '').strip() != spec['task']:
            raise ValueError('Instance changed during export. Recheck the selection.')
        attempt = data['attempts'][-1]
        previous = next((event for event in reversed(attempt['events'])
                         if event['action'] == 'export' and event['status'] == 'exported'), None)
        if previous and attempt['status'] in ('exported', 'validating', 'completed'):
            if previous.get('digests') != digests or draft:
                raise ValueError('Cannot verify an identical pair. Use history retry for changed inputs or legacy exports.')
            return _append(attempt, 'rebuild', attempt['status'], write=write, snapshot=snapshot, digests=digests)
        review = _check_export(_current(data, ref), spec, tracked)
        if review:
            return review
        info = details(spec)
        actual = info.pop('proposed')
        info['resources'].extend(resources)
        return _append(attempt, 'draft' if draft else 'export', 'analyzing' if draft else 'exported',
                       write=write, snapshot=snapshot, actual=actual, digests=digests, **info)


def update(ref, status, note, resources=(), evidence=(), actual=()):
    with _edit(ref.split('-')[0]) as data:
        a = _current(data, ref)
        if status in ('validating', 'completed'):
            if not any(e['status'] == 'exported' for e in a['events']):
                raise ValueError('Export a task pair first')
            if status == 'completed' and not evidence:
                raise ValueError('Provide evidence references for the device checks and replay')
        for value in (*resources, *evidence):
            _text(value)
        if actual and not resources:
            raise ValueError('List the actual resources produced before stopping')
        return _append(a, 'update', status, note=_text(note), resources=list(resources),
                       evidence=list(evidence), actual=sorted(set(actual)))


def add_policy(parser, *, review=True):
    parser.add_argument('--policy', type=Path, help='Trusted separate JSON policy for this request or batch')
    parser.add_argument('--ask', action='store_true', help='No preauthorization. Ask before L1–L4.')
    parser.add_argument('--allow', action='append', choices=LEVELS, default=[],
                        help='Explicit prior consent for one level. Repeat as needed. L4 permits reuse.')
    parser.add_argument('--forbid', action='append', choices=LEVELS, default=[],
                        help='Record a prohibited level. L4 forbids both reuse and design unless --ask-design.')
    design = parser.add_mutually_exclusive_group()
    design.add_argument('--allow-design', dest='design_mode', action='store_const', const='allow',
                        help='Permit autonomous L4 design with --allow L4')
    design.add_argument('--forbid-design', dest='design_mode', action='store_const', const='forbid',
                        help='Forbid new L4 designs independently of existing app reuse')
    design.add_argument('--ask-design', dest='design_mode', action='store_const', const='ask',
                        help='Ask about new designs even when --forbid L4 rules out reuse')
    if review:
        parser.add_argument('--review', choices=REVIEW_MODES,
                            help='After basic validation: ask (default), standard (stop), enhanced (review independently)')


def configure(parser):
    sub = parser.add_subparsers(dest='operation', required=True)
    from . import artifacts
    artifacts.configure(sub)
    for op in ('start', 'retry', 'policy'):
        p = sub.add_parser(op, allow_abbrev=False)
        if op == 'start':
            p.add_argument('--task', required=True)
            p.add_argument('--new', action='store_true', help='A distinct request with identical text')
        elif op == 'retry':
            p.add_argument('id', help='Task ID or latest attempt ID')
            p.add_argument('--inherit-policy', action='store_true',
                           help='Reuse only the still-valid preauthorization of this request')
        else:
            p.add_argument('id', help='Attempt ID missing its initial authorization')
            p.add_argument('--note', required=True, help='Explain the omitted user authorization')
        add_policy(p, review=op != 'policy')
    p = sub.add_parser('instance', help='Record unspecified task parameters without changing the original request')
    p.add_argument('id', help='Attempt ID')
    p.add_argument('--params', required=True, help='A flat JSON object of parameters')
    for op in ('list', 'show', 'propose', 'decide', 'update'):
        p = sub.add_parser(op, allow_abbrev=False)
        if op == 'list':
            continue
        p.add_argument('id', help='Task ID' if op == 'show' else 'Attempt ID')
        if op == 'show':
            continue
        p.add_argument('--note', required=op == 'update')
        if op == 'propose':
            p.add_argument('--proposal', type=Path, required=True, help='Trusted JSON list of changes')
        if op == 'decide':
            p.add_argument('decision', choices=DECISIONS)
            p.add_argument('--token', help='Current proposal token, required to approve')
        if op == 'update':
            p.add_argument('status', choices=UPDATES)
            for name in ('resource', 'evidence', 'actual'):
                p.add_argument('--' + name, action='append', default=[],
                               choices=LEVELS if name == 'actual' else None)


def execute(args):
    op = args.operation
    if op in ('artifacts', 'archive', 'restore'):
        from . import artifacts
        return artifacts.execute(args)
    if op in ('list', 'show'):
        tasks = list_tasks() if op == 'list' else [read(args.id.split('-')[0])]
        for task in tasks:
            for attempt in task['attempts']:
                attempt['review_mode'] = review_mode(attempt)
        return tasks if op == 'list' else tasks[0]
    if op in ('start', 'retry'):
        return register(args)
    if op == 'policy':
        rules, source, review = parse_policy(args)
        return record_policy(args.id, rules, source, args.note, review)
    if op == 'instance':
        return instance(args.id, json.loads(args.params, object_pairs_hook=unique_fields))
    if op == 'propose':
        return propose(args.id, json.loads(args.proposal.read_bytes()), args.note)
    if op == 'decide':
        return decide(args.id, args.decision, args.token, args.note)
    return update(args.id, args.status, args.note, args.resource, args.evidence, args.actual)
