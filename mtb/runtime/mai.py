"""Load the pinned MAI-Gym task and invoke its original declarative checker."""
from __future__ import annotations

import ast
import copy
import json

from .assets import verify_asset


def read_mai_task(plan, files, task_id):
    verify_asset(files['tasks'], plan['files']['tasks'])
    raw = json.loads(files['tasks'].read_bytes())
    if raw.get('env') != plan['ref']:
        raise ValueError('MAI environment mismatch')
    task = next(t for t in raw['tasks'] if t['id'] == task_id)
    if not task['goal'] or task.get('seed') != 0:
        raise ValueError('Unsupported task version')
    return task


def grade_mai(plan, files, task_id, observation, answer=None):
    task = read_mai_task(plan, files, task_id)
    if observation['env_id'] != plan['ref'] or observation['state']['meta'].get('seed') != 0:
        raise ValueError('Unexpected MAI state')
    # The upstream checker uses postponed annotations. Drop its type-only browser import.
    # Never execute an unpinned Python file from an input directory.
    script = verify_asset(files['checker'], plan['files']['checker'])
    if plan['files']['checker']['sha256'] != '0299566bc7fedea72be3b0ec953b8c82e9e4b9f14004ac8cdca476001f1e2fb2':
        raise ValueError('Unreviewed MAI verifier')
    source = ast.parse(script.read_bytes())
    source.body = [n for n in source.body if not (isinstance(n, ast.ImportFrom)
                                                and n.module == 'playwright.async_api')]
    scope = {}
    exec(compile(source, 'pinned-mai-checker', 'exec', dont_inherit=True), scope)
    state = copy.deepcopy(observation['state'])
    if answer is not None:
        state['meta']['answer'] = answer
    events = observation.get('events')
    if (not isinstance(events, list) or
            not all(isinstance(event, dict) and isinstance(event.get('action'), dict) and
                    isinstance(event.get('context'), dict) for event in events)):
        raise ValueError('Missing or invalid MAI accepted-event evidence')
    result = scope['evaluate_declarative_task'](task, state, observation['actions'], events)
    return {'passed': result['success'], 'score': result['score'],
            'satisfied': result['passed'], 'total': result['total']}
