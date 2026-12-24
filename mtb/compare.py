"""Compare two captures by field path. Do not display the values or discard timestamps."""
from collections import Counter
import json


def differences(left, right):
    counts = Counter()

    def visit(a, b, path):
        if type(a) is not type(b):
            counts[path, 'type'] += 1
        elif isinstance(a, dict):
            for name in a.keys() | b.keys():
                field = path + '.' + name.replace('\\', '\\\\').replace('.', '\\.')
                if name not in a or name not in b:
                    counts[field, 'removed' if name in a else 'added'] += 1
                else:
                    visit(a[name], b[name], field)
        elif isinstance(a, list):
            if len(a) != len(b):
                counts[path, 'length'] += 1
            for x, y in zip(a, b):
                visit(x, y, path + '[]')
        elif a != b:
            counts[path, 'value'] += 1

    visit(left, right, '$')
    return [{'field': field, 'kind': kind, 'count': n} for (field, kind), n in sorted(counts.items())]


def compare(first, second=None, *, after=False):
    def read(path):
        data = json.loads(path.read_bytes())
        if (not isinstance(data, dict) or not isinstance(data.get('id'), str) or not data.get('id') or
                not all(isinstance(data.get(k), dict) for k in ('before', 'after'))):
            raise ValueError('Use JSON snapshots saved by evaluator.py --save')
        return data

    a = read(first)
    if second is None:
        if after:
            raise ValueError('--after needs two files')
        left, right = a['before'], a['after']
        # Verification metadata belongs to the baseline, not to the observed app.
        for state in left.values():
            if isinstance(state, dict):
                state.pop('_mtb_seed', None)
        mode = 'within-episode'
    else:
        b = read(second)
        if a['id'] != b['id']:
            raise ValueError('Choose evidence from the same export')
        phase = 'after' if after else 'before'
        left, right, mode = a[phase], b[phase], phase
    if not left or set(left) != set(right):
        raise ValueError('Empty or mismatched app coverage')
    result = {key: differences(left[key], right[key]) for key in sorted(left)}
    return {'mode': mode, 'same': not any(result.values()), 'changes': result}
