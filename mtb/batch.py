"""Collect decisions for agent-authored tasks. No model, browser, device or judge execution."""
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import re

from . import artifacts, history, local_web
from .catalog import DRIVERS, records, sha
from .export import checked_rule, choose, ensure_ids, scripts, string, write_scripts
from .extensions import resolve
from .initializer import read_initializer
from .runtime.patches import extension_info

MODES = ('ask', 'skip', 'collect')


def _identifier(value):
    return isinstance(value, str) and re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', value)


def _load(path):
    data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=history.unique_fields)
    if not isinstance(data, dict) or set(data) - {'tasks', 'gaps'}:
        raise ValueError('Expected a batch with tasks and optional named gaps')
    tasks, gaps = data.get('tasks'), data.get('gaps', {})
    if not isinstance(tasks, list) or not tasks or not isinstance(gaps, dict):
        raise ValueError('Expected a nonempty task list and a gap dictionary')
    members = {}
    fields = {'id', 'task', 'params', 'selection', 'judge', 'needs', 'changes', 'local_apps', 'initializer'}
    ids = set()
    for row in tasks:
        if (not isinstance(row, dict) or set(row) - fields
                or not _identifier(row.get('id')) or row['id'] in ids or not string(row.get('task'))):
            raise ValueError('Each task needs a unique lowercase ID and original task text')
        ids.add(row['id'])
        if 'params' in row:
            history.check_params(row['params'])
        # Sign the reviewed file contents, not just the path. Export this same snapshot.
        row['_batch'] = str(path)
        if 'judge' in row:
            try:
                judge = _python_file(path.parent, row['judge'], 'judge')
                row['_rule'] = checked_rule(judge.read_text(encoding='utf-8'))
            except (ValueError, OSError, SyntaxError) as exc:
                row['_error'] = str(exc)
        needs = row.get('needs', [])
        if (not isinstance(needs, list) or not all(_identifier(k) and k in gaps for k in needs)
                or len(needs) != len(set(needs))):
            raise ValueError(row['id'] + ': expected distinct, defined gap IDs in needs')
        for key in needs:
            members.setdefault(key, []).append(row)
    if gaps.keys() != members.keys():
        raise ValueError('Unreferenced gap in batch')
    return tasks, gaps, members


def _switch(selection, original, target, local_apps=()):
    """Replace only the agreed app, including its start position and reader settings."""
    local = local_web.plans(local_apps)
    apps = selection.get('apps', [])
    if local:
        expanded = local_web.merge_ids(apps, local)
        if selection.get('locked') and expanded != apps:
            raise ValueError('Cannot add a local app to a locked selection')
        apps = expanded
    else:
        apps = ensure_ids(apps)
    if original not in apps or target['app'] in apps:
        raise ValueError('Proposed switch must replace one selected app with a new one')
    switched = dict(selection, apps=[target['app'] if a == original else a for a in apps])
    if selection.get('focus') == original:
        switched['focus'] = target['app']
    for key in ('observe', 'restore', 'login', 'fingerprints'):
        options = selection.get(key, {})
        if not isinstance(options, dict) or set(options) - set(apps):
            raise ValueError('Invalid ' + key + ' for switch')
        updated = {a: v for a, v in options.items() if a != original}
        if key == 'fingerprints' and key in selection:
            if options != {a: local[a]['local_digest'] if a in local else records()[a]['fingerprint'] for a in apps}:
                raise ValueError('Stale original selection')
            updated[target['app']] = records()[target['app']]['fingerprint']
        if key in target:
            updated[target['app']] = target[key]
        if updated or key in selection:
            switched[key] = updated
    return switched


def _review(key, gap, rows):
    fields = {'app', 'reason', 'recommendation', 'extension', 'replacement', 'switch_to', 'changes'}
    if (not isinstance(gap, dict) or set(gap) - fields or not string(gap.get('reason'))
            or not string(gap.get('recommendation'))):
        raise ValueError(key + ': describe the reason and the recommendation')
    app = gap.get('app')
    if 'app' in gap and (not isinstance(app, str) or app not in records()):
        raise ValueError(key + ': unknown app')
    result = dict(gap, id=key, count=len(rows), tasks=[r['id'] for r in rows])
    if len(gap.keys() & {'extension', 'replacement', 'switch_to'}) > 1:
        raise ValueError('Separate app switches, extensions and task rewrites')
    if 'changes' in gap:
        history.check_changes(gap['changes'])
    if 'switch_to' in gap:
        target = gap['switch_to']
        if (not app or not isinstance(target, dict) or set(target) - {'app', 'restore', 'observe'}
                or not isinstance(target.get('app'), str) or target['app'] not in records()):
            raise ValueError('Propose an app ID with optional restore and observe settings')
        result['fingerprints'] = {k: records()[k]['fingerprint'] for k in (app, target['app'])}
        for row in rows:
            if not isinstance(row.get('selection'), dict):
                raise ValueError('App switches require a selection')
            local = row.get('local_apps', ())
            choose(_switch(row['selection'], app, target, local), local_apps=local)
    elif 'extension' in gap:
        if not string(gap['extension']):
            raise ValueError('Missing extension ID')
        entries = resolve([gap['extension']])
        if entries[-1]['app'] != app:
            raise ValueError(key + ': extension target differs from gap app')
        result['patches'] = extension_info({'extensions': entries})
        result['extension'] = entries[-1]['id'] + '@' + entries[-1]['digest']
        result['levels'] = sorted({p['level'] for p in entries})
        if 'changes' not in gap:
            result['changes'] = [dict(level=patch['level'], app=app, problem=gap['reason'],
                                      scope=patch['summary'], impact=gap['recommendation'], reuse=True)
                                 for patch in entries]
    elif 'replacement' in gap:
        if (len(rows) != 1 or not string(gap['replacement'])
                or string(gap['replacement']) == string(rows[0]['task'])):
            raise ValueError('Each task rewrite requires its own original and revised text')
        result['original'] = rows[0]['task']
    elif 'changes' in gap:
        result['levels'] = sorted({c['level'] for c in gap['changes']})
        result['proposal_only'] = True
    else:
        # An unresolved cause such as missing data cannot be approved away.
        result['status'] = 'blocked'
        return result
    # Bind consent to this set of tasks, their selections, the proposal and any dependency pins.
    for row in rows:
        if 'local_apps' in row:
            local = local_web.plans(row['local_apps'])
            result.setdefault('local_pins', {})[row['id']] = [p['local_pin'] for p in local.values()]
    result['token'] = key + '@' + sha([result, rows])
    result['status'] = 'pending'
    return result


def _python_file(root, rel, role):
    if not isinstance(rel, str) or not rel.endswith('.py') or Path(rel).is_absolute():
        raise ValueError(f'Use a trusted relative .py {role} under the batch directory')
    file = root / rel
    if not file.is_relative_to(root) or file.resolve() != file or not file.is_file():
        raise ValueError(f'Expected a local {role} file under the batch directory')
    return file


def _environment(path, row, gaps):
    """Create a review even when the author omitted needs for an initializer or local app."""
    refs = row.get('local_apps', ())
    source = None
    levels = []
    if 'initializer' in row:
        source = read_initializer(_python_file(path.parent, row['initializer'], 'initializer'))
        levels.append('L1')
    local = local_web.plans(refs)
    selection = row.get('selection')
    selected = selection.get('apps', []) if isinstance(selection, dict) else []
    # Apply the proposed ID changes for authorization as well as for export.
    selected = list(selected) if isinstance(selected, list) else []
    for gap in gaps:
        if 'switch_to' in gap:
            selected = [gap['switch_to']['app'] if app == gap['app'] else app for app in selected]
    bundled = [DRIVERS[k]['bundled_pin'] for k in local_web.BUNDLED if k in selected]
    if local or bundled:
        levels.append('L4')
    changes = history.check_changes(row['changes']) if 'changes' in row else []
    if not levels and not changes:
        return None, source
    levels = sorted(set(levels) | {c['level'] for c in changes})
    pins = [p['local_pin'] for p in local.values()]
    key = 'environment:' + row['id']
    details = dict(id=key, count=1, tasks=[row['id']], levels=levels, changes=changes,
                   local_pins={row['id']: pins}, reason='Review changes to the selected apps.',
                   recommendation='Explain the data, affected apps, estimated scope and impact in chat.')
    if changes:
        details['reason'] = ' / '.join(dict.fromkeys(c['problem'] for c in changes))
        details['recommendation'] = ' / '.join(dict.fromkeys(c['scope'] for c in changes))
    if bundled:
        details['bundled_pins'] = bundled
    if source:
        details['initializer'] = sha256(source.encode()).hexdigest()
    details['token'] = key + '@' + sha([details, row])
    details['status'] = 'pending'
    return details, source


def _last_objection(data):
    return next((event['at'] for attempt in reversed(data['attempts']) for event in reversed(attempt['events'])
                 if event['action'] in history.DECISIONS and event['action'] != 'approve'
                 or event['status'] in ('declined', 'deferred')), None)


def _bind_decisions(keys, reviews):
    """A refusal in any member invalidates that group's outstanding approval token."""
    decisions = {}
    for review in reviews.values():
        if 'token' not in review:
            continue
        for task in review['tasks']:
            if task not in decisions:
                key = keys[task]
                decisions[task] = _last_objection(history.read(key)) if history._file(key).exists() else None
        revisions = [decisions[task] for task in review['tasks']]
        if any(revisions):
            review['token'] = review['id'] + '@' + sha([review['token'], revisions])
    return decisions


def _save(data, row, rules, source, state, info, delivery, review_mode):
    """Reuse only the latest matching attempt. A new approval can advance its pending review."""
    attempt = data['attempts'][-1] if data['attempts'] else None
    old = next((e for e in reversed(attempt['events']) if e['action'] == 'batch'), None) if attempt else None
    if old and old.get('request') == info['request']:
        if old.get('check') == info['check']:
            if state != 'exported':
                return history._result(attempt, attempt['events'][-1])
            if old.get('digests') == delivery['digests']:
                if 'write' in delivery or not any(e.get('files') == delivery['files'] for e in attempt['events']):
                    return history._append(attempt, 'rebuild', attempt['status'], **delivery)
                return history._result(attempt, attempt['events'][-1])
            if old['status'] == 'building' and attempt['status'] == 'building':
                return history._append(attempt, 'batch', state, **info, **delivery)
        if (attempt['status'] == old['status'] == 'pending'
                and set(old['approved']) < set(info['approved'])):
            return history._append(attempt, 'batch', state, **info, **delivery)
    history._open_attempt(data, rules, source, Path(row['_batch']).name + ' / ' + row['id'], review_mode)
    return history._append(data['attempts'][-1], 'batch', state, **info, **delivery)


def _record(data, row, item, needs, rules, source, plan, scopes, delivery):
    levels = sorted({level for g in needs for level in g.get('levels', [])})
    status = item['status']
    states = {'ready': 'building', 'unresolved': 'pending', 'skipped': 'skipped',
              'invalid': 'failed', 'needs-analysis': 'analyzing', 'needs-judge': 'building',
              'exported': 'exported', 'unchanged': 'exported'}
    state = states[status]
    if status == 'unresolved' and any(g['status'] in ('blocked', 'forbidden') for g in needs):
        state = 'blocked'
    info = dict(apps=item.get('apps', row.get('selection', {}).get('apps', []))
                if isinstance(row.get('selection'), dict) else [],
                proposed=levels, changes=[c for g in needs for c in g.get('changes', [])],
                note=item.get('error') or '\n'.join(
                    g['id'] + ' (' + g['status'] + ') ' + g['reason'] + ' ' + g.get('recommendation', '')
                    for g in needs) or status)
    info.update(params=row.get('params'),
                approved=[g['id'] for g in needs if g['status'] == 'approved'],
                preauthorized=[g['id'] for g in needs if g['status'] == 'preauthorized'],
                request=sha([row, rules, source, [scopes[g['id']] for g in needs]]))
    # A readiness check and an export describe the same build even in different folders.
    info['check'] = sha([plan, 'ready' if state == 'exported' else status,
                         item.get('error'), info['approved'], info['preauthorized']])
    if item.get('task'):
        info['revised'] = next((g['replacement'] for g in needs if 'replacement' in g), None)
    if state == 'exported':
        info.update(actual=item['levels'], resources=item['resources'])
    requested = item['review_mode']
    event = _save(data, row, rules, source, state, info, delivery, requested or 'ask')
    # A preference is not a proposal or decision. Keep pending tokens and artifact event numbers intact.
    attempt = data['attempts'][-1]
    if requested and requested != history.review_mode(attempt):
        attempt['review_mode'] = requested
    item['review_mode'] = history.review_mode(attempt)
    if status == 'exported':
        item['files'] = event['files']
    item['attempt'] = event['attempt']
    if 'choices' in event:
        item['choices'] = event['choices']
        if any(g.get('token') and g['status'] == 'pending' for g in needs):
            item['choices'].insert(0, 'approve-batch-token')


def _prepare(path, row, item, needs, initializers, mode, out, record):
    if any(g['status'] == 'invalid' for g in needs):
        item['status'] = 'invalid'
        return
    if any(g['status'] not in ('approved', 'preauthorized') for g in needs):
        item['status'] = 'skipped' if mode == 'skip' else 'unresolved'
        return
    rewrites = [g['replacement'] for g in needs if 'replacement' in g]
    if len(rewrites) > 1:
        raise ValueError('Conflicting rewritten tasks')
    task = rewrites[0] if rewrites else row['task']
    item['task'] = history.render_task(task, row.get('params'))
    if 'selection' not in row or any(g.get('proposal_only') for g in needs):
        item['status'] = 'needs-analysis'
        return
    selection = row['selection']
    if (not isinstance(selection, dict) or selection.get('task', task) != task
            or selection.get('example') or selection.get('mai_task')):
        raise ValueError('Use a custom selection matching the approved task exactly')
    raw = dict(selection, task=item['task'])
    for gap in needs:
        if 'switch_to' in gap:
            raw = _switch(raw, gap['app'], gap['switch_to'], row.get('local_apps', ()))
    pins = [g['extension'] for g in needs if 'extension' in g]
    initializer = initializers[row['id']]
    params = dict(extensions=pins, initializer=initializer)
    refs = row.get('local_apps', ())
    for gap in needs:
        reviewed = gap.get('local_pins', {}).get(row['id'])
        if reviewed is not None:
            refs = reviewed
    plan = choose(raw, local_apps=refs, **params)
    declared = {(c['level'], c['app']) for c in row.get('changes', [])}
    applied = {(level, app) for level, app, _ in history.requirements(plan)}
    if declared - applied:
        item['status'] = 'needs-analysis'
        return
    details = history.details(plan)
    item.update(levels=details['proposed'], resources=details['resources'])
    for name in ('initializer', 'judge'):
        if isinstance(row.get(name), str):
            item['resources'].append(str(path.parent / row[name]))
    if initializer:
        item['initializer'] = {p['id']: p['initializer'] for p in plan['apps'] if 'initializer' in p}
    local = [p['local_pin'] for p in plan['apps'] if 'local_pin' in p]
    if local:
        item['local_apps'] = local
    item.update(apps=[p['id'] for p in plan['apps']], extensions=pins)
    if 'judge' not in row:
        item['status'] = 'needs-judge'
        return
    if '_error' in row:
        raise ValueError(row['_error'])
    item['status'] = 'ready'
    delivery = {}
    if out is not None:
        folder = Path(out).resolve() / row['id']
        if folder.is_symlink():
            raise ValueError('Refusing a linked output folder')
        if folder.exists() and not folder.is_dir():
            raise ValueError('Expected an output directory for ' + row['id'])
        expected = scripts(raw, judge=row['_rule'], local_apps=local, **params)
        files = [folder / name for name in expected]
        existing = any(p.exists() or p.is_symlink() for p in files)
        if existing and not all(p.is_file() and not p.is_symlink() and
                                p.read_bytes() == expected[p.name].encode('utf-8') for p in files):
            raise ValueError('Existing export differs. Keep it and use a fresh output folder.')
        if record:
            # Freeze the exact approved inputs. Only the history transaction writes a new pair.
            delivery['snapshot'] = artifacts.snapshot(raw, plan, expected, judge=row['_rule'], initializer=initializer)
        if existing:
            item.update(files=[str(p) for p in files], status='unchanged')
            delivery['files'] = item['files']
        elif record:
            delivery['write'] = lambda: write_scripts(expected, folder)
            item['status'] = 'exported'
        else:
            item.update(files=write_scripts(expected, folder), status='exported')
        item['digests'] = {name: sha256(text.encode()).hexdigest() for name, text in expected.items()}
        delivery['digests'] = item['digests']
    return plan, delivery


def review_batch(path, *, mode='collect', approve=(), out=None, allow=(), forbid=(), allow_design=False,
                 design_mode=None, review_mode=None, record=False, policy_source=None):
    """Only export complete pairs. Grouping never implies consent or a successful test."""
    if mode not in MODES:
        raise ValueError('Unknown unresolved gap mode')
    if review_mode is not None and review_mode not in history.REVIEW_MODES:
        raise ValueError('Expected review_mode to be ask, standard or enhanced')
    path = Path(path).resolve(strict=True)
    tasks, gaps, members = _load(path)
    rules = history.policy(allow, forbid, allow_design, design=design_mode)
    policy_source = policy_source or ('flags' if rules['allowed'] or rules['forbidden'] or design_mode else 'default')
    reviews = {}
    initializers = {}
    row_needs = {row['id']: list(row.get('needs', [])) for row in tasks}
    for key, gap in gaps.items():
        try:
            reviews[key] = _review(key, gap, members[key])
        except (ValueError, OSError, RuntimeError) as exc:
            reviews[key] = dict(id=key, status='invalid', reason=str(exc), count=len(members[key]),
                                tasks=[row['id'] for row in members[key]])
    for row in tasks:
        key = 'environment:' + row['id']
        try:
            review, initializers[row['id']] = _environment(path, row, (reviews[k] for k in row_needs[row['id']]))
            if review is None:
                continue
            reviews[key] = review
        except (ValueError, OSError, RuntimeError, SyntaxError) as exc:
            reviews[key] = dict(id=key, status='invalid', reason=str(exc), tasks=[row['id']], count=1)
        row_needs[row['id']].append(key)
    keys = {row['id']: sha([str(path), row['id'], row['task']])[:16] for row in tasks}
    scopes = {k: g.get('token', g) for k, g in reviews.items()}
    decisions = _bind_decisions(keys, reviews) if record else {}
    approved = set(approve)
    if approved - {item['token'] for item in reviews.values() if 'token' in item}:
        raise ValueError('Unknown or stale approval. Recheck the batch and extension digests.')
    for item in reviews.values():
        if item['status'] != 'pending':
            continue
        levels = item.get('levels', [])
        local = {pin.partition('@')[0] for pins in item.get('local_pins', {}).values() for pin in pins}
        local.update(pin.partition('@')[0] for pin in item.get('bundled_pins', []))
        decision = history.authorization(rules, levels, item.get('changes', []), local)
        if decision == 'forbid':
            item['status'] = 'forbidden'
        elif item['token'] in approved:
            item['status'] = 'approved'
        elif levels and decision == 'allow':
            item['status'] = 'preauthorized'
    results = []
    for row in tasks:
        needs = [reviews[k] for k in row_needs[row['id']]]
        item = dict(id=row['id'], original=row['task'], needs=[g['id'] for g in needs], review_mode=review_mode)
        if 'params' in row:
            item['params'] = row['params']
        results.append(item)
        context = history._edit(keys[row['id']], row['task'].strip()) if record else nullcontext()
        with context as data:
            if row['id'] in decisions and _last_objection(data) != decisions[row['id']]:
                raise ValueError('Task decision changed during review. Recheck the batch.')
            prepared = None
            try:
                prepared = _prepare(path, row, item, needs, initializers, mode, out, record)
            except (ValueError, OSError, RuntimeError, SyntaxError) as exc:
                item.update(status='invalid', error=str(exc))
            if record:
                plan, delivery = prepared or (None, {})
                _record(data, row, item, needs, rules, policy_source, plan, scopes, delivery)
            else:
                item['review_mode'] = review_mode or 'ask'
    ranked = sorted(reviews.values(), key=lambda g: (-g['count'], g['id']))
    questions = [g['id'] for g in ranked if g['status'] in ('pending', 'blocked')]
    modes = {r['review_mode'] for r in results}
    return dict(mode=mode, review_mode=modes.pop() if len(modes) == 1 else 'mixed',
                counts=dict(Counter(r['status'] for r in results)), gaps=ranked,
                review=[] if mode == 'skip' else questions[:1] if mode == 'ask' else questions,
                tasks=results)
