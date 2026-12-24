"""Opt-in checks against a completed export. Only 'run' executes the trusted archived pair."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

from . import artifacts, history
from .catalog import sha

VERDICTS = ('passed', 'needs_fix', 'needs_clarification', 'insufficient')
STATES = (*VERDICTS, 'offered', 'planned', 'tested', 'self_checked', 'unavailable', 'declined')


def _attempt(ref):
    if not artifacts.ATTEMPT.fullmatch(ref):
        raise ValueError('Use a task attempt ID')
    return artifacts._attempts(ref)[0]


def _brief(ref):
    task = history.read(ref.split('-')[0])
    attempt = _attempt(ref)
    if attempt['status'] != 'completed':
        raise ValueError('Complete and record basic validation first')
    number, event = artifacts._select(artifacts._versions(attempt), None)
    params = event.get('params') or next((e['params'] for e in reversed(attempt['events'][:number])
                                          if e['action'] == 'instance'), {})
    return dict(attempt=ref, task=task['task'], approved_revision=event.get('revised'), params=params)


def configure(parser):
    sub = parser.add_subparsers(dest='operation', required=True)
    sub.add_parser('queue', help='List next steps without calling a model or executing scripts').add_argument(
        'attempts', nargs='*', metavar='ATTEMPT')
    for op in ('brief', 'offered', 'plan', 'run', 'finish', 'stop', 'show'):
        p = sub.add_parser(op, allow_abbrev=False)
        p.add_argument('id', help='Attempt ID')
        if op == 'plan':
            p.add_argument('--plan', type=Path, required=True)
            p.add_argument('--reviewer', required=True)
            kind = p.add_mutually_exclusive_group(required=True)
            kind.add_argument('--independent', action='store_true', help='A fresh context prepared the expectations')
            kind.add_argument('--self-check', action='store_true', help='This reviewer already saw the solution')
            p.add_argument('--requested', action='store_true', help='User explicitly requested a follow-up or self-check')
        if op == 'run':
            p.add_argument('--plan-id', required=True)
            p.add_argument('--cases', type=Path, required=True, help='Replay trusted local scripts on these cases')
        if op == 'finish':
            p.add_argument('--run-id', required=True)
            p.add_argument('--verdict', required=True, choices=VERDICTS)
        if op == 'stop':
            p.add_argument('--reason', required=True, choices=('declined', 'unavailable', 'insufficient'))
        if op in ('finish', 'stop'):
            p.add_argument('--note', required=True)


def execute(args):
    if args.operation == 'brief':
        return _brief(args.id)
    return _execute(args)


def _path(ref):
    if not isinstance(ref, str) or not artifacts.ATTEMPT.fullmatch(ref):
        raise ValueError('Expected an attempt ID')
    path = history.directory() / 'reviews' / (ref + '.json')
    if path.resolve() != path:
        raise ValueError('Review records must not use links')
    return path


def _version(attempt):
    number, event = artifacts._select(artifacts._versions(attempt), None)
    ref = attempt['id']
    root = artifacts._root(ref)
    key = artifacts._key(root, event)
    if key is None:
        raise ValueError('Archive the original pair before reviewing it')
    snap = artifacts._load(root, key, event.get('digests'))
    return dict(attempt=ref, event=number, artifact=key, digests=event['digests']), snap


def _read(path, version):
    if not path.exists():
        return []
    record = json.loads(artifacts._read(path), object_pairs_hook=history.unique_fields)
    if (not isinstance(record, dict) or record.get('version') != version or record.get('schema') != 1
            or not isinstance(record.get('events'), list) or not record['events']
            or any(not isinstance(e, dict) or e.get('status') not in STATES for e in record['events'])
            or record.get('checksum') != sha([version, record['events']])):
        raise ValueError('Review record damaged or linked to another export')
    return record['events']


def _write(path, version, events):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = dict(schema=1, version=version, events=events, checksum=sha([version, events]))
    payload = (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode()
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_bytes(payload)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def summary(attempt):
    """Only the local review status and counts can reach the browser."""
    row = dict(mode=history.review_mode(attempt), status='unreviewed', event=None, cases=0, mismatches=0)
    try:
        path = _path(attempt['id'])
        exports = artifacts._versions(attempt)
        if not exports and not path.exists():
            return row
        if any(e['status'] == 'exported' and e['action'] in ('export', 'batch') for _, e in exports):
            row['event'] = artifacts._select(exports, None)[0]
        if not path.exists():
            return row
        version, _ = _version(attempt)
        events = _read(path, version)
        last = events[-1]
        row['status'] = last['status']
        if last['status'] == 'planned' and last['mode'] != row['mode']:
            row['preference_changed'] = True
        if last.get('run_id'):
            run = next(r for r in reversed(events) if 'results' in r and r['run_id'] == last['run_id'])
            row['cases'] = sum('skipped' not in c for c in run['results'])
            row['skipped'] = len(run['results']) - row['cases']
            row['mismatches'] = sum(c.get('matched') is False for c in run['results'])
        return row
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, StopIteration):
        return dict(row, status='damaged')


def _queue(attempt):
    row = summary(attempt)
    if attempt['status'] != 'completed':
        step = 'wait_for_basic'
    elif row.get('preference_changed'):
        step = 'check_preference'
    elif row['status'] == 'offered':
        step = {'ask': 'wait_for_reply', 'standard': 'skip', 'enhanced': 'review'}[row['mode']]
    elif row['status'] == 'unreviewed':
        step = {'ask': 'offer', 'standard': 'skip', 'enhanced': 'review'}[row['mode']]
        if step != 'skip':
            try:
                _version(attempt)
            except (OSError, ValueError, KeyError, RuntimeError):
                step = 'check_archive'
    else:
        step = {'planned': 'run', 'tested': 'finish', 'damaged': 'check_archive'}.get(row['status'], 'done')
    return dict(row, attempt=attempt['id'], basic=attempt['status'], next=step)


def _load_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=history.unique_fields, parse_constant=_invalid_number)


def _invalid_number(value):
    raise ValueError('Invalid JSON number: ' + value)


def _validate_plan(data):
    if (not isinstance(data, dict) or set(data) != {'requirements', 'questions', 'cases'}
            or not all(isinstance(v, list) for v in data.values())
            or not data['requirements'] or not data['cases']):
        raise ValueError('Provide requirements, questions and cases as lists')
    for text in data['requirements'] + data['questions']:
        history._text(text)
    seen = set()
    for case in data['cases']:
        if (not isinstance(case, dict) or set(case) != {'id', 'scenario', 'expected'}
                or not isinstance(case['id'], str) or not re.fullmatch('[a-z0-9][a-z0-9_-]{0,39}', case['id'])
                or case['id'] in seen or case['expected'] not in ('pass', 'fail', 'invalid')):
            raise ValueError('Each case needs a unique short id, a scenario and expected pass, fail or invalid')
        history._text(case['scenario'])
        seen.add(case['id'])
    return data


def _plan(args, attempt, version, events):
    mode = history.review_mode(attempt)
    if events and events[-1]['status'] in ('planned', 'tested'):
        raise ValueError('Finish or stop the open audit first')
    automatic = mode == 'enhanced' and args.independent and all(e['status'] == 'offered' for e in events)
    if not automatic and not args.requested:
        raise ValueError('A self-check or follow-up audit requires explicit consent. Only then use --requested.')
    data = _validate_plan(_load_json(args.plan))
    plan_id = sha([version, data, len(events)])
    return dict(status='planned', reviewer=history._text(args.reviewer), independent=args.independent,
                requested=args.requested, mode=mode, plan=data, plan_id=plan_id)


def _execute(args):
    op = args.operation
    if op == 'queue':
        targets = ([_attempt(x) for x in args.attempts] if args.attempts else
                   [t['attempts'][-1] for t in history.list_tasks() if t['attempts']])
        return [_queue(a) for a in targets]
    ref = args.id
    path = _path(ref)
    with history._lock(history._file(ref.split('-')[0]).with_suffix('.lock')):
        attempt = _attempt(ref)
        if attempt['status'] != 'completed':
            raise ValueError('Complete and record basic validation first')
        version, snap = _version(attempt)
        events = _read(path, version)
        if op == 'show':
            return dict(version=version, summary=summary(attempt), events=events)
        if op == 'offered':
            if history.review_mode(attempt) != 'ask' or events:
                raise ValueError('Only record a first offer when audit queue says offer')
            event = dict(status='offered')
        elif op == 'plan':
            event = _plan(args, attempt, version, events)
        elif op == 'stop':
            if events and events[-1]['status'] not in ('offered', 'planned', 'tested'):
                raise ValueError('This review is already closed')
            event = dict(status=args.reason, note=history._text(args.note))
        elif op == 'run':
            if not events or events[-1]['status'] != 'planned' or args.plan_id != events[-1]['plan_id']:
                raise ValueError('Use the current, unused plan ID from audit plan')
            if events[-1]['mode'] != history.review_mode(attempt):
                raise ValueError('Review preference changed. Stop this plan and check the current request.')
            event = _run(args, events[-1], snap)
        else:
            if not events or events[-1]['status'] != 'tested' or args.run_id != events[-1]['run_id']:
                raise ValueError('Finish the current run using its run ID')
            event = _finish(args, events[-2], events[-1])
        event['at'] = datetime.now(timezone.utc).isoformat()
        _write(path, version, events + [event])
        return dict(version=version, **event)


def _edit_sample(data, edit):
    if (not isinstance(edit, dict) or set(edit) not in ({'path', 'value'}, {'path', 'remove'})
            or 'remove' in edit and edit['remove'] is not True):
        raise ValueError('Each edit needs a path and either value or remove=true')
    path = edit['path']
    if not isinstance(path, list) or len(path) < 2 or path[0] not in ('before', 'after'):
        raise ValueError('Use an existing path inside before or after')
    node = data
    for i, key in enumerate(path):
        if not (isinstance(node, dict) and isinstance(key, str) and key in node or
                isinstance(node, list) and type(key) is int and 0 <= key < len(node)):
            raise ValueError('Edit does not identify an existing field')
        if i < len(path) - 1:
            node = node[key]
    if 'remove' in edit:
        del node[key]
    else:
        node[key] = edit['value']


def _replay(folder, data, answer):
    # Trusted code only. Isolated Python imports are not a security sandbox.
    capture = folder / 'sample.json'
    capture.write_bytes(data)
    cmd = [sys.executable, '-I', '-S', '-B', 'evaluator.py', '--replay', capture.name]
    if answer is not None:
        cmd.append('--answer=' + answer)
    try:
        proc = subprocess.run(cmd, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=45)
    except subprocess.TimeoutExpired:
        raise ValueError('Evaluator timed out. No review result recorded.') from None
    result = json.loads(proc.stdout, object_pairs_hook=history.unique_fields)
    if not isinstance(result, dict):
        raise ValueError('Expected one replay verdict')
    status, checks = result.get('status'), result.get('checks')
    if (status not in ('pass', 'fail', 'invalid') or
            proc.returncode != {'pass': 0, 'fail': 1, 'invalid': 2}[status] or
            result.get('score') != {'pass': 1, 'fail': 0, 'invalid': None}[status]):
        raise ValueError('Inconsistent evaluator status, score or exit code')
    if status != 'invalid' and (
            result.get('mode') != 'replay' or not isinstance(checks, dict) or not checks
            or any(type(x) is not bool for x in checks.values()) or all(checks.values()) != (status == 'pass')):
        raise ValueError('Missing or inconsistent replay checks')
    return status, [] if status == 'invalid' else [k for k, ok in checks.items() if not ok]


def _case(case, spec, directory, folder, export_id):
    if set(case) == {'id', 'skipped'}:
        return dict(id=spec['id'], expected=spec['expected'], skipped=history._text(case['skipped']))
    if (set(case) - {'id', 'evidence', 'answer', 'edits', 'failed_check'}
            or not isinstance(case.get('evidence'), str) or not isinstance(case.get('edits', []), list)
            or 'answer' in case and not isinstance(case['answer'], str)):
        raise ValueError('Expected a case id, evidence file and optional edits, answer and failed_check')
    check = case.get('failed_check')
    if 'failed_check' in case:
        history._text(check)
        if spec['expected'] != 'fail':
            raise ValueError('Only fail cases may specify a required failed check')
    source = directory / case['evidence']
    if Path(case['evidence']).is_absolute() or not source.resolve().is_relative_to(directory):
        raise ValueError('Keep evidence under the case manifest folder')
    original = artifacts._read(source)
    sample = json.loads(original, object_pairs_hook=history.unique_fields, parse_constant=_invalid_number)
    if (not isinstance(sample, dict) or sample.get('id') != export_id or
            not all(isinstance(sample.get(k), dict) for k in ('before', 'after'))):
        raise ValueError('Use a complete original capture matching this export')
    edits = case.get('edits', [])
    before = sha(sample)
    for edit in edits:
        _edit_sample(sample, edit)
    if edits and sha(sample) == before:
        raise ValueError('A variant must change the input')
    data = artifacts._json(sample) if edits else original
    answer = case.get('answer')
    status, failed = _replay(folder, data, answer)
    return dict(id=spec['id'], expected=spec['expected'], actual=status, failed=failed,
                matched=status == spec['expected'] and (check is None or check in failed),
                variant=bool(edits), evidence_sha256=sha256(original).hexdigest(),
                sample_sha256=sha256(data).hexdigest(), answer_sha256=sha(answer) if answer is not None else None)


def _run(args, plan, snap):
    source = args.cases.resolve(strict=True)
    cases = _load_json(source)
    if not isinstance(cases, list) or any(not isinstance(c, dict) or not isinstance(c.get('id'), str) for c in cases):
        raise ValueError('Use a list of replay cases')
    by_id = {c['id']: c for c in cases}
    specs = plan['plan']['cases']
    if len(by_id) != len(cases) or set(by_id) != {s['id'] for s in specs}:
        raise ValueError('Supply each planned case exactly once')
    match = re.search(rb"^EXPORT_ID = '([a-f0-9]{32})'$", snap.files['evaluator.py'], re.M)
    if not match:
        raise ValueError('Cannot identify the export in the archived evaluator')
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        artifacts._write(folder, {n: snap.files[n] for n in artifacts.PAIR})
        results = [_case(by_id[s['id']], s, source.parent, folder, match[1].decode()) for s in specs]
    return dict(status='tested', plan_id=args.plan_id, run_id=sha([args.plan_id, cases, results]),
                manifest_sha256=sha(cases), results=results, skipped=sum('skipped' in r for r in results),
                mismatches=sum(r.get('matched') is False for r in results))


def _finish(args, plan, run):
    rows = run['results']
    if args.verdict == 'passed':
        controls = {r['actual'] for r in rows if 'skipped' not in r and not r['variant']}
        if (run['skipped'] or run['mismatches'] or not {'pass', 'fail'} <= controls or not any(r['variant'] for r in rows)
                or not any(r['actual'] == 'invalid' for r in rows)):
            raise ValueError('A pass needs matching cases, original positive and negative controls, '
                             'a variant and an invalid evidence check')
    return dict(status=args.verdict if plan['independent'] else 'self_checked', verdict=args.verdict,
                independent=plan['independent'], run_id=args.run_id, plan_id=plan['plan_id'],
                note=history._text(args.note))
