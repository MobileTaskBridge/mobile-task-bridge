"""Replay private pickup captures under explicit mutations, emitting only counts and verdicts."""
import argparse
import copy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtb.export import scripts

EXAMPLE = ROOT / 'examples/pickup-note'
NOTES = 'mobilegym-plusplus/notes'
SCALE = 'scalewob/cainiao'
PLUS = 'mobilegym-plusplus/cainiao'
STORAGE = 'local:cainiao_v5_data_enriched'


def orders(snapshot, key):
    source = snapshot[key]['app']
    return source[STORAGE]['parcels'] if key == SCALE else source['packages']


def waiting(snapshot, key):
    return [p for p in orders(snapshot, key) if p['status'] == '待取件'
            and (key == PLUS or p['direction'] == 'incoming')]


def variations(baseline, key, count):
    code = 'code' if key == SCALE else 'pickupCode'
    codes = [p[code] for p in waiting(baseline['before'], key)[:count]]
    original = {n['id'] for n in baseline['before'][NOTES]['app']['notes']}

    def create():
        trial = copy.deepcopy(baseline)
        notes = trial['after'][NOTES]['app']['notes']
        added, = (n for n in notes if n['id'] not in original)
        return trial, notes, added

    yield 'unmodified', 'pass', baseline
    for stage, patch in [
        ('title', dict(title='Pickups')), ('extra-space', dict(content=' '.join(codes) + ' ')),
        ('trashed', dict(trashedAt=1)), ('with-media', dict(hasImage=True)), ('empty', dict(content='')),
        ('wrong-number', dict(content='not a code')), ('voice', dict(hasVoice=True)),
        ('repeat-first', dict(content=codes[0] + ' ' + codes[0])),
    ]:
        trial, _, note = create()
        note.update(patch)
        yield stage, 'fail', trial
    if count == 2:
        for name, value in [('swap', ' '.join(reversed(codes))), ('only-first', codes[0]), ('only-last', codes[-1])]:
            trial, _, note = create()
            note['content'] = value
            yield name, 'fail', trial
    trial, notes, note = create()
    notes.append(dict(note, id='another-note'))
    yield 'additional-note', 'fail', trial
    trial, notes, note = create()
    notes.remove(next(n for n in notes if n['id'] in original))
    yield 'old-note-removed', 'fail', trial
    trial, notes, note = create()
    next(n for n in notes if n['id'] in original)['content'] += '!'
    yield 'old-note-edited', 'fail', trial
    trial, _, note = create()
    waiting(trial['after'], key)[0]['status'] = '已签收'
    yield 'parcel-signed', 'fail', trial
    trial, _, note = create()
    waiting(trial['after'], key)[0][code] = '000-001'
    yield 'parcel-edited', 'fail', trial
    trial, notes, note = create()
    notes.append(dict(note))
    yield 'duplicate-id', 'invalid', trial
    trial, _, note = create()
    waiting(trial['before'], key)[0][code] = None
    yield 'missing-code', 'invalid', trial
    trial, _, note = create()
    del trial['before'][key]['app']
    yield 'missing-source', 'invalid', trial
    trial, _, note = create()
    trial['after'][key]['epoch'] = 'new-document'
    yield 'new-process', 'invalid', trial
    if key == SCALE:
        trial, _, note = create()
        trial['after'][key]['pageStart'] += 1
        yield 'reloaded', 'invalid', trial
        trial, _, note = create()
        del trial['after'][key]['app'][STORAGE]
        yield 'missing-projection', 'invalid', trial
    trial, _, note = create()
    alternative = ['007-001', '007-002'][:count]
    for phase in ('before', 'after'):
        for parcel, value in zip(waiting(trial[phase], key), alternative):
            parcel[code] = value
    yield 'different-baseline-stale-note', 'fail', copy.deepcopy(trial)
    note['content'] = ' '.join(alternative)
    yield 'different-baseline-matching-note', 'pass', trial


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder', type=Path, help='Output from tools/check_pickup_android.py')
    args = cli.parse_args()
    judge = (EXAMPLE / 'judge.py').read_text(encoding='utf-8')
    cases = {}
    for name in ('scale-two', 'plus-two', 'scale-one', 'plus-one'):
        selection = json.loads((EXAMPLE / (name + '.json')).read_bytes())
        key = selection['focus']
        path = args.folder.resolve() / name
        pair = scripts(selection, judge=judge)
        if any((path / file).read_bytes() != source.encode('utf-8') for file, source in pair.items()):
            raise ValueError('Use a fresh trial with the same export')
        baseline = name == 'plus-two'
        evidence = json.loads((path / ('baseline.json' if baseline else 'positive.json')).read_bytes())
        summary = cases[name] = dict(parcels=len(orders(evidence['before'], key)),
                                     waiting=len(waiting(evidence['before'], key)),
                                     existing_notes=len(evidence['before'][NOTES]['app']['notes']),
                                     files={f: sha256(b.encode()).hexdigest() for f, b in pair.items()},
                                     outcomes={})
        checks = ([('ineligible', 'invalid', evidence)] if baseline else
                  variations(evidence, key, 2 if name == 'scale-two' else 1))
        with TemporaryDirectory() as temporary:
            replay = Path(temporary) / 'replay.json'
            for stage, expect, trial in checks:
                replay.write_bytes(json.dumps(trial).encode())
                result = subprocess.run([sys.executable, '-B', 'evaluator.py', '--replay', replay], cwd=path,
                                        stdout=subprocess.PIPE, timeout=20)
                verdict = json.loads(result.stdout)
                if (verdict['status'] != expect or result.returncode != {'pass': 0, 'fail': 1, 'invalid': 2}[expect]
                        or verdict['passed'] is not {'pass': True, 'fail': False, 'invalid': None}[expect]):
                    raise ValueError(f'{name} {stage} produced an unexpected verdict')
                summary['outcomes'][stage] = verdict['status']
    print(json.dumps(dict(cases=cases, judge_sha256=sha256(judge.encode()).hexdigest()), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
