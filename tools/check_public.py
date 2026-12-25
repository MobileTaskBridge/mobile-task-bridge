"""Offline consistency checks for the public checkout and its portable files."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtb import cases, community
from mtb.catalog import DRIVERS, VERSION, read, records, search
from mtb.export import scripts
from mtb.local_web import BUNDLED, bundled
from mtb.samples import SAMPLES
from tools.build_release import DEMO_MEDIA, UI_IMAGES, inputs


def headings(markdown):
    """Local documentation links use simple, unique GitHub heading slugs."""
    for title in re.findall(r'^#{1,6} (.+)$', markdown, re.MULTILINE):
        yield re.sub(r'[^\w -]', '', title.strip().lower()).replace(' ', '-')


def check_docs(files):
    links = anchors = 0
    for name, data in files.items():
        if name in UI_IMAGES | DEMO_MEDIA:
            continue
        text = data.decode('utf-8')
        if name.endswith('.json'):
            json.loads(text)
        if name.endswith('.svg'):
            ElementTree.fromstring(data)
        if not name.endswith('.md'):
            continue
        for href in re.findall(r'!?\[[^]\n]*\]\(([^)\n]+)\)', text):
            url = urlsplit(href)
            if url.scheme in {'http', 'https', 'mailto'}:
                continue
            target = ((ROOT / name).parent / unquote(url.path) if url.path else ROOT / name).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                raise ValueError(f'Unresolved link in {name}: {href}')
            rel = target.relative_to(ROOT).as_posix()
            if url.fragment and rel in files and target.suffix == '.md':
                if unquote(url.fragment) not in headings(files[rel].decode('utf-8')):
                    raise ValueError(f'Unknown heading in {name}: {href}')
                anchors += 1
            links += 1
    print(f'{len(files)} release files, {links} local references including {anchors} anchors checked.')


def check_recording(files):
    record = json.loads(files['docs/music-handoff.json'])
    pair = scripts({'example': record['example'], 'instruction_lang': record['instruction_lang']})
    actual = {name: sha256(text.encode('utf-8')).hexdigest() for name, text in pair.items()}
    if actual != record['files']:
        raise ValueError('The demo scripts changed. Revalidate both files on Android before updating the recording.')
    stages = [('no-op', False, False), ('only-like', True, False), ('both', True, True), ('reset', False, False)]
    if record['api'] != 33 or len(record['verdicts']) != len(stages):
        raise ValueError('Check the recorded demo platform and stages')
    for (stage, liked, playlist), row in zip(stages, record['verdicts']):
        if (row['stage'] != stage or row['mode'] != 'device' or row['replay_agrees'] is not True
                or row['score'] != int(liked and playlist)
                or row['checks'] != dict(liked_only_current=liked, one_playlist_named_after_initial_song=playlist)):
            raise ValueError(f'Check recorded evidence at {stage}')
    print('Both demo hashes and all four Android verdicts match. No live device was used.')


def check_retests(files):
    """Verify the identity of the scripts and the released aggregate, without device data."""
    report = json.loads(files['mtb/data/case-rechecks.json'])
    stages = []
    for key, trial in report['results'].items():
        pair = cases.reviewed_pair(dict(id=key, revision=trial['revision']))
        if trial['sha256'] != {name: sha256(code.encode()).hexdigest() for name, code in pair.items()}:
            raise ValueError('Check retested script hashes for ' + key)
        for row in trial['stages'].values():
            checks = row['checks']
            if (not checks or not all(type(v) is bool for v in checks.values())
                    or row['score'] != int(all(checks.values())) or row['replay'] is not True
                    or row['previous_checks_match'] is not True):
                raise ValueError('Check retest verdict for ' + key)
            stages.append(row['score'])
    totals = (len(report['results']), len(stages), sum(stages), len(stages) - sum(stages), len(stages))
    if totals != tuple(report[k] for k in ('cases', 'checkpoints', 'passed', 'failed', 'replayed')):
        raise ValueError('Check Android retest totals')
    variants = report['offline_variants']
    counts = Counter(v for by_name in variants['results'].values() for v in by_name.values())
    if counts != {'fail': 8, 'invalid': 2} or variants['count'] != sum(counts.values()):
        raise ValueError('Check separate offline controls')
    print(f'{totals[0]} retested pairs, {len(stages)} device records and {variants["count"]} offline variants verified.')


def check_previews(files):
    """Keep the public file viewer in sync with the exported task and its sources."""
    js = files['site/site.js'].decode()
    excerpts, _ = json.JSONDecoder().raw_decode(js.split('const priceExcerpts = ', 1)[1])
    pair = cases.render_case('prices')
    if len(excerpts) != 7 or not pair.keys() <= excerpts.keys():
        raise ValueError('Check the price comparison file list')
    for name, excerpt in excerpts.items():
        source = pair[name] if name in pair else files['examples/cases/prices/' + name].decode()
        if not excerpt or excerpt not in source:
            raise ValueError('Update the price comparison preview for ' + name)


def check_catalog(files):
    apps = records()
    by_type = Counter(app['app_type'] for app in apps.values())
    counts = (len(search()), len(apps), len(DRIVERS), len(SAMPLES))
    if counts != (305, 502, 413, 30) or by_type != dict(mock=352, open_source=88, system=62):
        raise ValueError('Review the updated catalog, example counts and both READMEs')
    if set(read('verified.json')) != set(DRIVERS):
        raise ValueError('Observation metadata differs from the pinned plans')
    for key in BUNDLED:
        if bundled(key)[0] != DRIVERS[key]:
            raise ValueError('Review the bundled app version and assets for ' + key)
    sources = read('sources.json')
    if set(sources) != {row['source'] for row in apps.values()}:
        raise ValueError('Review source metadata and coverage')
    matrix = files['docs/sources.md'].decode('utf-8')
    for source, entry in sources.items():
        rows = [app for app in apps.values() if app['source'] == source]
        line = f"| {source} | {len(rows)} | {sum(bool(a['driver']) for a in rows)} |"
        links = [entry[k] for k in ['paper', 'code', 'home', 'data'] if entry.get(k)]
        if not any(row.startswith(line) and all(link in row for link in links) for row in matrix.splitlines()):
            raise ValueError(f'Synchronize docs/sources.md with the catalog entry for {source}')
    for name in ['README.md', 'README.zh-CN.md', 'docs/release.md', 'site/site.js']:
        if VERSION not in files[name].decode('utf-8'):
            raise ValueError(f'Check the release version in {name}')
    for name in ['README.md', 'README.zh-CN.md']:
        for number in counts[:3]:
            if not re.search(rf'(?<!\d){number}(?!\d)', files[name].decode('utf-8')):
                raise ValueError(f'Check catalog counts in {name}')
    print(f'v{VERSION} · {counts[0]} apps · {counts[1]} versions · {counts[2]} setup plans · {counts[3]} samples')


if __name__ == '__main__':
    release = dict(inputs())
    check_docs(release)
    check_recording(release)
    check_retests(release)
    check_catalog(release)
    check_previews(release)
    if (f'version: "{VERSION}"' not in release['CITATION.cff'].decode()
            or f'## {VERSION} ' not in release['CHANGELOG.md'].decode()):
        raise ValueError('Update the citation and changelog for this version')
    approved = community.check()
    if not community.STARTERS.keys() <= approved.keys():
        raise ValueError('Starter collection is incomplete')
    for path in community.STARTERS:
        if path.startswith('tasks/') and approved[path]['scripts'] != read('case-lock.json')[path.split('/')[1]]:
            raise ValueError('Published case differs from the community version ' + path)
    for path in approved:
        folder = community.COMMUNITY / path
        for source in folder.rglob('*'):
            if source.is_file() and source.relative_to(ROOT).as_posix() not in release:
                raise ValueError('Missing community source in the release manifest')
    print(f'{len(approved)} pinned community entries checked')
