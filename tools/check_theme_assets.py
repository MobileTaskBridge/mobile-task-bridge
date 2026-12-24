"""Check the Theme Store media lock and optionally compare with a local release, without extraction."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mtb.catalog import read
from mtb.runtime.assets import get_asset, verify_asset
from mtb.runtime.mobilegym import validate_theme_files

ARCHIVE = ROOT / 'tools/fixtures/theme-archive.json'


def coverage(manifest, files):
    groups, previews, wallpapers = {}, set(), set()
    for kind in ('themes', 'fonts', 'aod'):
        items = manifest[kind]
        names = {r['id'] + '/preview/' + name for r in items for name in r['previews']}
        groups[kind] = dict(items=len(items), previews=len(names), available=len(names & files.keys()))
        if kind == 'themes':
            wallpapers = {r['id'] + '/wallpaper/' + r['extracted']['wallpaper']['default'] for r in items}
        previews.update(names)
    expected = previews | wallpapers | {'manifest.json'}
    if files.keys() - expected:
        raise ValueError('Unexpected media outside the pinned manifest')
    return dict(groups=groups, wallpapers=len(wallpapers & files.keys()), expected=len(expected),
                files=len(files), bytes=sum(f['size'] for f in files.values()),
                missing=sorted(expected - files.keys()))


def archive_counts(members, files, missing):
    found = set()
    counts, sizes = Counter(), Counter()
    for item in members:
        parts = PurePosixPath(item.name).parts
        if not item.isfile() or len(parts) < 2 or parts[0] != 'mobilegym-data' or '..' in parts:
            continue
        counts[parts[1]] += 1
        sizes[parts[1]] += item.size
        if parts[1] != 'themes':
            continue
        name = '/'.join(parts[2:])
        if name in missing:
            raise ValueError('Review the newly available archive path ' + name)
        if name in files:
            if item.size != files[name]['size']:
                raise ValueError('Different archive file size for ' + name)
            found.add(name)
    if found != files.keys():
        raise ValueError('Required paths missing in the archive')
    return counts, sizes


def check_archive(path, files, meta):
    verify_asset(path, {'size': meta['bytes'], 'sha256': meta['sha256']})
    with tarfile.open(path, 'r|gz', bufsize=512 << 10) as archive:
        counts, sizes = archive_counts(archive, files, meta['missing_previews'])
    if counts != meta['counts'] or sizes != meta['sizes']:
        raise ValueError('Unexpected archive member counts or sizes')


def check_unavailable(names):
    for name in names:
        url = 'https://cdn.mobilegym.dev/themes/' + name
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Mobile-Task-Bridge'}), timeout=30):
                raise ValueError('Review newly available preview ' + name)
        except HTTPError as exc:
            if exc.code != 404:
                raise


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--cache', type=Path, default=Path(os.environ.get(
        'MTB_CACHE', Path.home() / '.cache' / 'mobile-task-bridge')))
    cli.add_argument('--fetch', action='store_true', help='Download missing pinned inputs and retry listed 404s')
    cli.add_argument('--archive', type=Path, help='Optional local mobilegym-data-v0.1.0.tar.gz')
    args = cli.parse_args()
    files = read('theme-files.json')
    validate_theme_files(files)
    meta = json.loads(ARCHIVE.read_bytes())

    def check(name):
        path = get_asset(files[name], args.cache, offline=not args.fetch)
        if name != 'manifest.json':
            with path.open('rb') as stream:
                if not stream.read(8).startswith((b'\xff\xd8', b'\x89PNG')):
                    raise ValueError('Unexpected image type ' + name)
        return path

    manifest = json.loads(check('manifest.json').read_bytes())
    summary = coverage(manifest, files)
    if sorted(meta['missing_previews']) != summary['missing']:
        raise ValueError('Review differences with the recorded missing previews')
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(check, files))
    if args.archive:
        check_archive(args.archive, files, meta)
    if args.fetch:
        check_unavailable(summary['missing'])
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
