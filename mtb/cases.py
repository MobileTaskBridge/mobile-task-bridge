"""Read-only published cases. Resolve only reviewed inputs in the distribution."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .catalog import ROOT, read, sha
from .export import scripts, write_scripts
from .extensions import archived_registry
from .samples import _text, sample_inputs

EXAMPLES = ROOT.parent / 'examples'
FOLDERS = {'diary': 'cases/diary', 'song': 'custom-initializer', 'receipt': 'cases/receipt',
           'prices': 'cases/prices', 'sms': 'cases/sms', 'copy-notes': 'patch-business',
           'classes': 'initial-state', 'bank-note': 'initial-state', 'parcel': 'local-web'}
PATCHES = {
    'copy-notes': ('mobilegym-plusplus/notes/duplicate-text',),
    'receipt': ('maigym/marlin_mail/receipt-merchant',),
    'prices': ('mobilegym-plusplus/jingdong/checkout-preview', 'mobilegym-plusplus/taobao/button-contrast'),
}


def case_index():
    pins = read('case-lock.json')
    checks = read('case-rechecks.json')['results']
    entries = []
    for item in read('cases.json'):
        key = item['id']
        row = dict(item, revision=pins.get(key))
        if key in checks:
            trial = checks[key]
            if trial['revision'] == row['revision']:
                row['rechecked'] = len(trial['stages'])
            else:
                row['historical'] = True
        entries.append(row)
    return entries


def render_case(key):
    """Use the same exporter as the CLI, without registering examples in the user's workspace."""
    row = next((item for item in read('cases.json') if item['id'] == key), None)
    if not row:
        raise ValueError('Unknown case')
    if 'sample' in row:
        selection, judge = sample_inputs(row['sample'])
        return scripts(selection, judge=judge)
    if 'example' in row:
        return scripts({'example': row['example'], 'instruction_lang': row['lang']})
    if key not in FOLDERS:
        raise ValueError('No downloadable version for this case')
    folder = EXAMPLES / FOLDERS[key]
    prefix = 'classes-' if key == 'classes' else ''
    selection = json.loads(_text(folder / (prefix + 'selection.json')))
    judge = _text(folder / ('classes.py' if key == 'classes' else 'judge.py'))
    initializer = None
    if 'L1' in row['levels']:
        initializer = _text(folder / (prefix + 'initializer.py'))
    if key == 'parcel':
        # The tutorial ships a standalone project. Stage its exact files in a private registry
        # for this export without writing to extensions/ or changing the tutorial's paths.
        with TemporaryDirectory() as tmp, archived_registry(Path(tmp).resolve()):
            root = Path(tmp).resolve() / 'local' / 'parcel-desk'
            (root / 'site').mkdir(parents=True)
            for filename in ('manifest.json', 'site/index.html', 'site/app.js', 'site/style.css'):
                text = _text(folder / 'parcel-desk' / filename)
                (root / filename).write_bytes(text.encode('utf-8'))
            return scripts(selection, judge=judge, local_apps=('local/parcel-desk',))
    local = ('local/sms-tables',) if key == 'sms' else ()
    registry = EXAMPLES / 'cases' / 'copy-notes' if key == 'copy-notes' else folder
    with archived_registry(registry / 'registry'):
        return scripts(selection, judge=judge, initializer=initializer, local_apps=local,
                       extensions=PATCHES.get(key, ()))


def reviewed_pair(request):
    if set(request) != {'id', 'revision'} or not all(isinstance(s, str) for s in request.values()):
        raise ValueError('Choose a published case and revision')
    key = request['id']
    pin = read('case-lock.json').get(key)
    if not pin or request['revision'] != pin:
        raise ValueError('Unavailable case or stale revision. Refresh the examples.')
    pair = render_case(key)
    if sha(pair) != pin:
        raise ValueError('Published case has changed. Check the version of this checkout.')
    return pair


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Export a published Android case to a new directory.')
    parser.add_argument('id', choices=sorted(read('case-lock.json')))
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    try:
        pair = reviewed_pair(dict(id=args.id, revision=read('case-lock.json').get(args.id)))
        write_scripts(pair, args.out)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps({'files': [str(args.out / name) for name in pair]}))


if __name__ == '__main__':
    main()
