"""Fixed, reviewed tasks. Browser callers can only select a known ID and matching revision."""
from __future__ import annotations

import json
from pathlib import Path

from .catalog import EXAMPLES, ROOT, TASKS, read, records, sha, tested_default
from .export import checked_rule, choose
from .local_web import BUNDLED


# Short descriptions for the original tasks we replayed. The locked upstream
# instruction is read by setup.py prepare. A full task list is separate evidence.
TESTED_MAI = [
    dict(app='maigym/grid_puzzle', id='T11_check', title=['Check puzzle conflicts', '检查冲突格子'],
         summary=['Press Check. Give the total number of conflicting cells followed by all their coordinates.',
                  '点击检查，回答冲突格的总数，再列出每个冲突格的坐标。']),
    dict(app='maigym/marlin_mail', id='T12_undo_archive', title=['Archive an email and undo it', '归档邮件后立即撤销'],
         summary=['Archive Daniel’s staging deployment email, then undo the archive so it returns to the inbox.',
                  '归档 Daniel 关于预发布部署的邮件，再立即撤销，让邮件回到收件箱。']),
    dict(app='maigym/sonora_music', id='T08_query_album_length',
         title=['Report the length of Glasshouse', '查询 Glasshouse 专辑时长'],
         summary=['Find the total length of the album Glasshouse and give the duration in minutes.',
                  '查询 Glasshouse 专辑的总时长，以分钟为单位回答。']),
]


# Paths come from this table only. An extra file in examples/ never becomes downloadable.
# plus-two is deliberately absent: its source starts with only one eligible parcel.
# These single-app controls belong to their version details, without an authored case report.
ADAPTER_GROUPS = ('mobileworld-mail', 'mobileworld-mall', 'gma-meituan',
                  'gma-hmdp', 'gma-mall', 'gma-travel', 'gma-xiaoshiliu')
GROUPS = {
    'refund': ('refund-note', ('control', 'classic-classic', 'classic-plus', 'classic-fold',
                               'plus-classic', 'plus-fold', 'fold-classic', 'fold-plus', 'fold-fold')),
    'pickup-one': ('pickup-note', ('plus-one', 'scale-one')),
    'pickup-two': ('pickup-note', ('scale-two',)),
    'price-watch': ('price-watch', ('selection',)),
    'venue-calendar': ('venue-calendar', ('selection',)),
    'brief': ('day-brief', ('two-source',)),
    'playlist': ('playlist-variants', ('appsim', 'mobilegym')),
    'theme': ('apply-theme', ('mobilegym-plusplus', 'mobilegym', 'foldmobilegym')),
    'email': ('mark-email-read', ('selection',)),
    'expense': ('expense-ui', ('selection',)),
    'reorder': ('reorder-jd', ('selection',)),
    **{slug: (slug, ('selection',)) for slug in ADAPTER_GROUPS},
}
SAMPLES = {folder + '/' + stem: (group, folder, stem)
           for group, (folder, names) in GROUPS.items() for stem in names}
EXAMPLES_DIR = ROOT.parent / 'examples'


def _text(file: Path):
    if file.is_symlink() or file.parent.is_symlink() or not file.resolve().is_relative_to(EXAMPLES_DIR.resolve()):
        raise ValueError('Unexpected sample input')
    if file.stat().st_size > 64 * 1024:
        raise ValueError('Oversized sample input')
    return file.read_text(encoding='utf-8')


def inspect_sample(key):
    if not isinstance(key, str) or key not in SAMPLES:
        raise ValueError('Unknown fixed task')
    group, folder, stem = SAMPLES[key]
    path = EXAMPLES_DIR / folder
    raw = json.loads(_text(path / (stem + '.json')))
    rule = checked_rule(_text(path / 'judge.py'))
    spec = choose(raw)
    ids = [p['id'] for p in spec['apps']]
    rows = [records()[item] for item in ids]
    if spec['example'] or not spec['task'] or any(r['stage'] != 'verified' for r in rows):
        raise ValueError('Fixed task needs tested app versions')
    stamp = sha([key, raw, rule, [r['fingerprint'] for r in rows]])
    details = dict(id=key, group=group, task=spec['task'], apps=ids, fingerprint=stamp,
                   answer=group == 'reorder', requires_local=any(r['requires_local'] for r in rows))
    if group in ADAPTER_GROUPS:
        details.update(adapter=True, textLang='en')
    return details, raw, rule


def sample_pins():
    try:
        pins = read('sample-lock.json')
    except (OSError, ValueError, RecursionError):
        return {}
    return pins if isinstance(pins, dict) else {}


def sample_index(*, public_only=False):
    """List unchanged samples. Editing a local example must not disable the general catalog."""
    pins = sample_pins()
    result = []
    for key in SAMPLES:
        try:
            info, _, _ = inspect_sample(key)
        except (ValueError, TypeError, KeyError, OSError, RecursionError):
            continue
        if info['fingerprint'] == pins.get(key) and not (public_only and info['requires_local']):
            result.append(info)
    return result


def sample_inputs(key, fingerprint=None):
    """Re-read, validate and return the exact pair of inputs used for this download."""
    try:
        info, raw, source = inspect_sample(key)
    except (OSError, KeyError, RecursionError) as exc:
        raise ValueError('Fixed task unavailable. Check the local examples.') from exc
    stamp = info['fingerprint']
    if stamp != sample_pins().get(key) or (fingerprint is not None and fingerprint != stamp):
        raise ValueError('Fixed task changed. Check the local version before exporting.')
    return raw, source


def tested_tasks(app):
    """Return CLI arguments for task presets with evidence for this specific version."""
    catalog = records()
    if catalog[app]['stage'] != 'verified':
        return []
    result = []

    def add(kind, key, apps, description, args, answer=False):
        if app not in apps or any(catalog[k]['stage'] != 'verified' for k in apps):
            return
        local = []
        result.append(dict(kind=kind, id=key, apps=apps, description=description, export_args=args,
                           required_local_flags=local, answer=answer))

    if app in BUNDLED:
        case_id, original = BUNDLED[app]
        case = next(c for c in read('cases.json') if c['id'] == case_id and c['apps'] == [original])
        if case_id in read('case-lock.json'):
            add('case', case_id, [app], case['instruction'], [case_id])
            result[-1].update(export_module='mtb.cases', archived_apps=case['apps'])
    for info in sample_index():
        add('sample', info['id'], info['apps'], info['task'], ['--sample', info['id']], info['answer'])
    for name, preset in EXAMPLES.items():
        if not tested_default(name):
            continue
        task = preset['task'].format(value=preset.get('parameter', {}).get('default', ''))
        add('example', name, preset['apps'], task, ['--example', name, '--instruction-lang', 'zh'])
    for row in TESTED_MAI:
        key, task = row['app'], row['id']
        add('mai', task, [key], row['summary'][1], ['--app', key, '--mai-task', task], 'answer' in TASKS[key][task])
    return result
