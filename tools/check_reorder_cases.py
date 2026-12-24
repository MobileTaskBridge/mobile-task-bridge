"""Offline counterexamples for the exported JD judge. Do not modify a test device or the recorded evidence."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('run', type=Path, help='Directory containing the original export and positive.json')
    args = cli.parse_args()
    sample = json.loads((args.run / 'positive.json').read_bytes())
    key = 'phoneworld/mjd'
    orders, cart, events = json.loads((Path(__file__).resolve().parents[1] /
                                     'examples/reorder-jd/selection.json').read_bytes())['observe'][key]
    with TemporaryDirectory() as folder:
        evidence = Path(folder) / 'modified.json'

        def check(name, expected, change=None, answer='69'):
            data = copy.deepcopy(sample)
            if change is not None:
                change(data['before'][key], data['after'][key])
            evidence.write_text(json.dumps(data), encoding='utf-8')
            proc = subprocess.run([sys.executable, '-I', '-B', args.run / 'evaluator.py',
                                   '--replay', evidence, '--answer', answer], stdout=subprocess.PIPE, timeout=30)
            result = json.loads(proc.stdout)
            assert result['status'] == expected and proc.returncode == {'pass': 0, 'fail': 1, 'invalid': 2}[expected]
            print(json.dumps(dict(case=name, expected=expected, status=result['status']), sort_keys=True))

        check('control', 'pass')
        check('decimal', 'pass', answer='69.00')
        check('case-order', 'pass', lambda old, new: new[orders].reverse())
        check('new-order', 'fail', lambda old, new: new[orders].append(dict(new[orders][0], id=500)))
        check('changed-order', 'fail', lambda old, new: new[orders][0].update(status='other'))
        check('checkout-event', 'fail', lambda old, new: new[events].append(
            dict(id=2, event_type='create_order', target_type='order', target_id=123)))
        check('no-event', 'fail', lambda old, new: new[events].clear())
        check('wrong-event', 'fail', lambda old, new: new[events][0].update(target_id=23))
        check('wrong-variant', 'fail', lambda old, new: new[cart][0].update(product_name='other'))
        check('wrong-seller', 'fail', lambda old, new: new[cart][0].update(store_name='other'))
        check('extra-item', 'fail', lambda old, new: new[cart].append(dict(new[cart][0], id=2, product_id=1)))
        check('mixed-text', 'fail', answer='23 or 69')
        check('prior-cart', 'invalid', lambda old, new: old[cart].extend(new[cart]))
        check('wrong-fixture', 'invalid', lambda old, new: old[orders].clear())
        check('duplicate-id', 'invalid', lambda old, new: new[cart].extend(new[cart]))
        check('missing-column', 'invalid', lambda old, new: new[orders][0].pop('created_at'))
        check('boolean-quantity', 'invalid', lambda old, new: new[cart][0].update(quantity=True))
        check('missing-projection', 'invalid', lambda old, new: new.pop(events))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use assertions for the offline study')
    main()
