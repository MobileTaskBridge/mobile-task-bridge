"""Static contract for a trusted, task-local L1 function. Never import the input here."""
import ast
import hashlib
from pathlib import Path

from .catalog import records


def read_initializer(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 131072:
        raise ValueError('Use a trusted local Python initializer up to 128 KiB')
    return path.read_text(encoding='utf-8')


def attach_initializer(plans, source):
    if not isinstance(source, str) or len(source.encode()) > 131072:
        raise ValueError('Expected an initializer up to 128 KiB')
    tree = ast.parse(source)
    compile(tree, '<initializer>', 'exec')
    body = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
    message = 'Expected TARGETS = {app_id: fingerprint} and def initialize(app_id, before, ctx)'
    if len(body) != 2:
        raise ValueError(message)
    assignment, fn = body
    if (not isinstance(assignment, ast.Assign) or len(assignment.targets) != 1
            or not isinstance(assignment.targets[0], ast.Name) or assignment.targets[0].id != 'TARGETS'
            or not isinstance(assignment.value, ast.Dict) or not isinstance(fn, ast.FunctionDef)
            or fn.name != 'initialize' or fn.decorator_list or fn.returns):
        raise ValueError(message)
    args = fn.args
    if (args.vararg or args.kwarg or args.defaults or args.kwonlyargs or args.posonlyargs
            or any(a.annotation for a in args.args) or [a.arg for a in args.args] != ['app_id', 'before', 'ctx']):
        raise ValueError(message)
    targets = {}
    for k, v in zip(assignment.value.keys, assignment.value.values):
        if not all(isinstance(n, ast.Constant) and isinstance(n.value, str) for n in (k, v)) or k.value in targets:
            raise ValueError(message)
        targets[k.value] = v.value
    selected = {p['id']: p for p in plans}
    if not targets or not targets.keys() <= selected.keys():
        raise ValueError('Initializer requires selected targets only')
    for key, pin in targets.items():
        p = selected[key]
        expected = p['local_digest'] if 'local_pin' in p else records()[key]['fingerprint']
        if pin != expected:
            raise ValueError('Stale initializer fingerprint for ' + key)
        if p.get('restore'):
            raise ValueError('Use one initialization method for ' + key + ' (disable restore if necessary)')
        if p['driver'] == 'native' and not p['observe']:
            raise ValueError('A custom initializer needs an observable app')
        p['initializer'] = {'fingerprint': pin, 'sha256': hashlib.sha256(source.encode()).hexdigest()}
        if p['driver'] in ('mobilegym', 'local_web'):
            p['package'] += '.customseed'
