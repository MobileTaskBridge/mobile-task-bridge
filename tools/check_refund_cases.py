"""Test a refund-note export by varying private captured data in memory. Never operates on the device."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def check_run(run, evidence):
    source = json.loads((run / 'positive.json').read_bytes())
    pay, = (k for k in source['before'] if k.endswith('/alipay'))
    notes, = (k for k in source['before'] if k.endswith('/notes'))

    def refund(bills):
        row, = [r for r in bills['transferRecords'] if r['displayTitle'] == '退款-GitHub学生认证指导']
        return row

    def check(name, expected, change=None):
        data = copy.deepcopy(source)
        start, end = data['before'], data['after']
        original = start[notes]['app']['notes']
        final = end[notes]['app']['notes']
        extra, = [r for r in final if r['id'] not in {s['id'] for s in original}]
        if change:
            change(start[pay]['app'], end[pay]['app'], original, final, extra)
        if name == 'restart':
            end[pay]['epoch'] += '-different'
        elif name == 'other-store':
            end[notes]['installed'].append('clock')
        evidence.write_text(json.dumps(data), encoding='utf-8')
        result = subprocess.run([sys.executable, '-I', '-B', run / 'evaluator.py', '--replay', evidence],
                                stdout=subprocess.PIPE, timeout=30)
        verdict = json.loads(result.stdout)
        if verdict['status'] != expected or result.returncode != {'pass': 0, 'fail': 1, 'invalid': 2}[expected]:
            raise RuntimeError('Wrong verdict on ' + run.name + '/' + name)
        print(json.dumps(dict(case=run.name, variant=name, expected=expected, status=verdict['status']),
                         sort_keys=True), flush=True)

    def alternate(old, new, original, final, extra):
        refund(old)['delta'] = refund(new)['delta'] = 7.1
        extra['content'] = '7.10'

    check('control', 'pass')
    check('different-refund', 'pass', alternate)
    check('reordered', 'pass', lambda a, b, c, d, n: (b['transferRecords'].reverse(), d.reverse()))
    check('missing-search', 'fail', lambda a, b, c, d, n: b['billSearchHistory'].clear())
    check('wrong-search', 'fail', lambda a, b, c, d, n: b.update(billSearchHistory=['GitLab']))
    check('changed-refund', 'fail', lambda a, b, c, d, n: refund(b).update(delta=7.1))
    check('removed-bill', 'fail', lambda a, b, c, d, n: b['transferRecords'].pop())
    check('wrong-title', 'fail', lambda a, b, c, d, n: n.update(title='GitLab'))
    check('wrong-amount', 'fail', lambda a, b, c, d, n: n.update(content='12.98'))
    check('extra-text', 'fail', lambda a, b, c, d, n: n.update(content=n['content'] + ' CNY'))
    check('extra-image', 'fail', lambda a, b, c, d, n: n.update(hasImage=True))
    check('trashed', 'fail', lambda a, b, c, d, n: n.update(trashedAt=42))
    check('extra-note', 'fail', lambda a, b, c, d, n: d.append(dict(n, id='extra-id')))
    check('modified-existing', 'fail', lambda a, b, c, d, n: next(r for r in d if r != n).update(title='changed'))
    check('removed-existing', 'fail', lambda a, b, c, d, n: d.remove(next(r for r in d if r != n)))
    check('restart', 'invalid')
    check('other-store', 'invalid')
    check('old-history', 'invalid', lambda a, b, c, d, n: a.update(billSearchHistory=['GitHub']))
    check('old-title', 'invalid', lambda a, b, c, d, n: c[0].update(title=n['title']))
    check('ambiguous', 'invalid', lambda a, b, c, d, n: a['transferRecords'].__setitem__(
        -1, dict(refund(a), id='duplicate')))
    check('duplicate-bill', 'invalid', lambda a, b, c, d, n: b['transferRecords'].append(refund(b)))
    check('duplicate-note', 'invalid', lambda a, b, c, d, n: d.append(n))
    check('boolean-amount', 'invalid', lambda a, b, c, d, n: refund(a).update(delta=True))
    check('missing-field', 'invalid', lambda a, b, c, d, n: n.pop('content'))
    check('bad-history', 'invalid', lambda a, b, c, d, n: b.update(billSearchHistory='GitHub'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', type=Path, nargs='+', help='One or more run folders with positive.json')
    with TemporaryDirectory() as tmp:
        for folder in parser.parse_args().runs:
            check_run(folder, Path(tmp) / 'modified.json')
