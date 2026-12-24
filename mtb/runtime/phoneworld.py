"""Local research builds from pinned PhoneWorld data and Kotlin. Never call the source project's build files."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
from urllib.request import Request, urlopen

from .patches import apply_extensions
from .assets import atomic_bytes, digest, note, run_command
from .webbuild import sdk_executable, sdk_paths


PHONE_REVISION = '7d3868adf4163aebb9a3f51babc124a81994d729'
PHONE_NOTICES = {
    'LICENSE': 'ed70bd684ed6d225ec4c93ddceba5bc9c8337f3c289f8acd1bd2814c576fb99a',
    'TRADEMARKS.md': '6acc16a94ec67b39405ab088b8ac26f919e15b0077a087c0e60a175bc9955306',
    'apps_source/README.md': 'd42301a5df671aa6c1574660d53fa98c61bbf64a0b37e4bb6ce2980a9bca3a19',
}


def phone_input_dir(app, files):
    if not re.fullmatch(r'm[a-z0-9_]+', app):
        raise ValueError('Invalid research app name')
    for name in files:
        if not all(re.fullmatch(r'[a-zA-Z0-9_.-]+', part) and part not in {'.', '..'} for part in name.split('/')):
            raise ValueError('Invalid research input name')
    return Path('apps_source') / app / 'app/src/main'


def download_phone_file(root, name, expected, offline):
    """Reuse only verified files. A failed transfer can be resumed on the next run."""
    output = root / name
    if output.resolve() != output or output.is_symlink():
        raise ValueError('Unexpected link in PhoneWorld source cache at ' + str(output))
    if output.is_file():
        if digest(output) != expected:
            raise ValueError('PhoneWorld source cache mismatch at ' + str(output) + '. Remove the bad file and retry.')
        return
    if offline:
        raise FileNotFoundError('Offline PhoneWorld cache miss for ' + name +
                                '. Run prepare online or supply --phoneworld-src.')
    url = f'https://raw.githubusercontent.com/EthanLeo-LYX/PhoneWorld/{PHONE_REVISION}/{name}'
    for attempt in range(3):
        try:
            request = Request(url, headers={'User-Agent': 'Mobile-Task-Bridge'})
            with urlopen(request, timeout=45) as response:
                if response.geturl() != url:
                    raise ValueError('Unexpected redirect for ' + name)
                # Largest locked input is 1.33 MiB.
                data = response.read((2 << 20) + 1)
            break
        except (OSError, IncompleteRead) as exc:
            if attempt == 2:
                raise RuntimeError(f'Could not fetch {url}. Retry prepare or supply --phoneworld-src. {exc}') from exc
            time.sleep(2 ** attempt)
    if len(data) > 2 << 20 or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Unexpected PhoneWorld source bytes for ' + name + '. Retry or supply --phoneworld-src.')
    atomic_bytes(output, data)


def phone_source_cache(cache, app, files, offline):
    """Fetch the selected source set and project notices directly from the pinned upstream."""
    directory = phone_input_dir(app, files)
    root = cache.resolve() / 'phoneworld' / PHONE_REVISION
    for name, expected in PHONE_NOTICES.items():
        download_phone_file(root, name, expected, offline)
    note(f'Checking {len(files)} PhoneWorld inputs for {app}. License and notices in {root}')

    def fetch(item):
        name, expected = item
        download_phone_file(root, (directory / name).as_posix(), expected, offline)

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(fetch, files.items()))
    return root


def phone_sources(root, app, files, dest, adjustments=None):
    root = Path(root).expanduser().resolve(strict=True)
    base = root / phone_input_dir(app, files)
    for name, expected in files.items():
        file = base / name
        if file.resolve(strict=True) != file or not file.is_file():
            raise ValueError('Expected a regular source file at ' + str(file))
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Research source differs from the pinned revision at ' + name)
        if adjustments and name in adjustments:
            data = re.sub(rb'label = "(?:pulse|pulseRadius|pulseAlpha|car|carProgress)"', b'', data)
            if hashlib.sha256(data).hexdigest() != adjustments[name]:
                raise ValueError('Unexpected animation tooling adjustment at ' + name)
        output = dest / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def phone_open_helper(project, name, change):
    """Ask the app's own SQLiteOpenHelper to open once at launch, without adding business data."""
    helper = change['helper']
    if not re.fullmatch('[A-Za-z][A-Za-z0-9]*Database', helper):
        raise ValueError('Unexpected SQLite helper class')
    file = project / 'app/src/main/kotlin/com/phoneuse' / name / 'app/MainActivity.kt'
    src = file.read_bytes()
    start = b'super.onCreate(savedInstanceState)'
    code = start + f'\n        com.phoneuse.{name}.data.{helper}(this).use {{ it.writableDatabase }}'.encode()
    updated = src.replace(start, code)
    if src.count(start) != 1 or hashlib.sha256(updated).hexdigest() != change['sha256']:
        raise ValueError('Unverified initialization change')
    file.write_bytes(updated)


def phone_apk(apk, package):
    tools = sdk_paths()[1]
    manifest = run_command([sdk_executable(tools, 'aapt'), 'dump', 'badging', apk]).decode('utf-8', 'replace')
    if not manifest.startswith("package: name='" + package + "' ") or 'application-debuggable' not in manifest:
        raise ValueError('Unexpected research APK identity or missing debug access')
    run_command([sdk_executable(tools, 'apksigner'), 'verify', apk])


def build_phoneworld(plan, cache, templates, offline, source):
    name, pkg = plan['ref'], plan['package']
    inputs = templates['phoneworld']
    files = inputs['apps'][name]
    if (pkg != 'com.phoneuse.' + name or
            hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest() != plan['inventory_sha256']):
        raise ValueError('Invalid PhoneWorld inventory')
    note('PhoneWorld Research Source Edition. Non-commercial academic research only. '
         'Cite the PhoneWorld paper. Do not redistribute APKs. '
         f'https://github.com/EthanLeo-LYX/PhoneWorld/blob/{PHONE_REVISION}/LICENSE')
    identity = [pkg, files, inputs['project']]
    adjustments = plan.get('omit_animation_labels')
    if adjustments:
        identity.append(adjustments)
    if plan.get('open_at_launch'):
        identity.append(plan['open_at_launch'])
    if 'extensions' in plan:  # local-extension
        identity.append(plan['extensions'])  # local-extension
    version = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    out = cache / 'built' / version
    target, marker = out / 'research.apk', out / 'sha256'
    if marker.is_file():
        if not target.is_file() or digest(target) != marker.read_text(encoding='ascii'):
            raise ValueError('Local research APK cache mismatch at ' + str(out))
        return target
    if not source:
        source = phone_source_cache(cache, name, files, offline)
    note('Building ' + plan['id'] + ' locally.')
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    with TemporaryDirectory(dir=out) as work:
        project = Path(work).resolve()
        phone_sources(source, name, files, project / 'app/src/main', adjustments)
        if plan.get('open_at_launch'):
            phone_open_helper(project, name, plan['open_at_launch'])
        apply_extensions(plan, project / 'app/src/main')  # local-extension
        for path, template in inputs['project'].items():
            file = project / path
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_text(template.replace('__PACKAGE__', pkg), encoding='utf-8')
        gradle = os.getenv('MTB_GRADLE') or 'gradle'
        version_text = run_command([gradle, '--version'], cwd=project).decode('utf-8', 'replace')
        if not re.search(r'(?m)^Gradle 9\.5\.1\s*$', version_text):
            raise ValueError('Select Gradle 9.5.1 with MTB_GRADLE or PATH')
        flags = ['--offline'] if offline else []
        run_command([gradle, '--no-daemon', '--console=plain', '--dependency-verification', 'strict',
                     *flags, ':app:assembleDebug'], cwd=project, timeout=1200)
        built = project / 'app/build/outputs/apk/debug/app-debug.apk'
        phone_apk(built, pkg)
        os.replace(built, target)
        atomic_bytes(marker, digest(target).encode('ascii'))
    return target
