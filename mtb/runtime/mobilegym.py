"""Build one MobileGym-family app, keeping the shared OS modules and a pinned npm lockfile."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
from pathlib import Path
import shutil
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

from .patches import apply_extensions
from .assets import atomic_bytes, get_asset, note, run_command


def validate_theme_files(files):
    """Accept only non-executable presentation files from the reviewed CDN."""
    base = 'https://cdn.mobilegym.dev/themes/'
    identifier = r'[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}'
    allowed = identifier + r'/(?:preview/preview_[a-z0-9_]+\.(?:jpg|png)|wallpaper/default\.jpg)'
    if not isinstance(files, dict) or 'manifest.json' not in files:
        raise ValueError('Missing Theme Store manifest')
    for name, info in files.items():
        if (not isinstance(name, str) or (name != 'manifest.json' and not re.fullmatch(allowed, name))
                or not isinstance(info, dict) or set(info) != {'url', 'size', 'sha256'} or info['url'] != base + name
                or not isinstance(info['sha256'], str) or not re.fullmatch('[a-f0-9]{64}', info['sha256'])
                or type(info['size']) is not int or not 0 < info['size'] <= 5 << 20):
            raise ValueError('Unexpected Theme Store asset')


def theme_files(site, files, cache, offline):
    validate_theme_files(files)
    target = site / 'cdn' / 'themes'
    target.mkdir(parents=True)

    def copy_one(item):
        name, info = item
        source = get_asset(info, cache, offline)
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)

    note(f'Checking {len(files)} Theme Store files (MobileGym media, CC BY-NC 4.0)...')
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(copy_one, files.items()))


def mobilegym_site(inputs, destination, cache, offline, source=None):
    name = {'mobilegym': 'MobileGym', 'foldmobilegym': 'FoldMobileGym'}.get(inputs.get('family'), 'MobileGym++')
    site = destination / 'site'
    site.mkdir()
    blobs = inputs['inventory']['blobs']
    base = inputs['inventory']['base']
    node = shutil.which('node')
    npm = shutil.which('npm')
    version = tuple(map(int, run_command([node, '-p', 'process.versions.node']).decode().strip().split('.')[:2])) if node else ()
    if not npm or not (version >= (22, 12) or (20, 19) <= version < (21, 0)):
        raise RuntimeError(name + ' requires Node.js 20.19+ (20.x) or 22.12+ and npm. Tested with Node 24.')
    if source:
        source = Path(source).expanduser().resolve()

    def materialize(item):
        filename, expected = item
        if filename.startswith('/') or '\\' in filename or '..' in filename.split('/') or ':' in filename:
            raise ValueError('Unsafe ' + name + ' path')
        cached = cache / 'mobilegym' / expected

        def matches(blob):
            header = f'blob {len(blob)}\0'.encode()
            return hashlib.sha1(header + blob).hexdigest() == expected

        if source:
            candidate = (source / filename).resolve()
            if not candidate.is_relative_to(source):
                raise ValueError('Path leaves ' + name + ' source directory')
            blob = candidate.read_bytes()
        elif cached.is_file():
            blob = cached.read_bytes()
        elif offline:
            raise FileNotFoundError('Missing offline ' + name + ' file: ' + filename)
        else:
            for attempt in range(4):
                try:
                    url = base + quote(filename, safe="/")
                    with urlopen(Request(url, headers={'User-Agent': 'Mobile-Task-Bridge'}), timeout=30) as r:
                        blob = r.read((64 << 20) + 1)
                    if matches(blob):
                        break
                except OSError:
                    if attempt == 3:
                        raise
                time.sleep(attempt + 1)
        if not matches(blob):
            raise ValueError('Wrong ' + name + ' revision for ' + filename)
        if not cached.is_file() and not source:
            atomic_bytes(cached, blob)
        path = site / filename
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(blob)

    note(f'Checking {len(blobs)} {name} files...')
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(materialize, blobs.items()))
    apply_extensions(inputs, site)  # local-extension
    if inputs.get('optional'):
        include_optional_app(site, inputs['family'], inputs['directory'])
    if inputs.get('directory') == 'apps/Didi':
        # GoogleMap.tsx reads the parent manifest for layout width. Keep that module
        # resolvable without enrolling Map in the OS manifest.ts glob.
        dependency = site / 'apps/Map/manifest.ts'
        dependency.rename(dependency.with_suffix('.tsx'))
    for file in ('package.json', 'package-lock.json', 'build.mjs'):
        (destination / file).write_text(inputs[file], encoding='utf-8')
    (site / 'index.tsx').write_text(inputs['entry.tsx'], encoding='utf-8')
    note('Building ' + inputs.get('directory', 'Alipay') + ' with the pinned dependency tree...')
    run_command([npm, 'ci', '--ignore-scripts', '--no-audit', '--no-fund', '--prefer-offline',
                 '--cache', cache / 'npm'] + (['--offline'] if offline else []),
                cwd=destination, timeout=300)
    run_command([node, 'build.mjs', site], cwd=destination, timeout=160)
    if 'directory' in inputs:
        mobilegym_static(site, inputs['directory'])
    return site / 'dist'


def include_optional_app(site, family, directory):
    # Only the explicitly requested FoldMobileGym module is present in the
    # isolated input. Opt it in without changing any other exclusion.
    if family != 'foldmobilegym':
        raise ValueError('Unexpected optional app')
    registry = site / 'os/PackageManagerService.ts'
    original = registry.read_bytes()
    line = ("    '!../" + directory + "/manifest.ts',").encode('ascii')
    if original.count(line) != 1:
        raise ValueError('Unexpected FoldMobileGym selection rules')
    registry.write_bytes(original.replace(line, b''))


def mobilegym_static(site, directory):
    # Upstream's custom Vite plugin publishes app resources at a stable URL.
    app = site / directory
    target = site / 'dist' / '@app-assets' / app.name
    for key, out in [('assets', target), ('wmr', target / 'wmr')]:
        if (app / key).is_dir():
            if out.exists():
                shutil.copytree(app / key, out, dirs_exist_ok=True)
            else:
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(app / key, out)
    # Mirror the production fallback for /api/sdcard. Use the pinned commit
    # time, never timestamps or files from the developer's own phone.
    sdcard = site / 'dist' / 'sdcard'
    types = {'.jpg': 'image/jpeg', '.mp3': 'audio/mpeg', '.mp4': 'video/mp4', '.ogg': 'audio/ogg',
             '.pdf': 'application/pdf', '.txt': 'text/plain',
             '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
    files, dirs = [], []
    sdcard.mkdir(exist_ok=True)
    for path in sorted(sdcard.rglob('*')):
        if path.name in ('.DS_Store', 'manifest.json'):
            continue
        url = '/sdcard/' + path.relative_to(sdcard).as_posix()
        item = dict(name=path.name, path=url, modifiedAt=1794034680000)
        if path.is_dir():
            dirs.append(item)
        else:
            files.append(dict(item, uri=url, size=path.stat().st_size,
                              mimeType=types.get(path.suffix.lower(), 'application/octet-stream')))
    result = dict(files=files, directories=dirs, totalFiles=len(files), totalDirectories=len(dirs))
    (sdcard / 'manifest.json').write_text(json.dumps(result), encoding='utf-8')
