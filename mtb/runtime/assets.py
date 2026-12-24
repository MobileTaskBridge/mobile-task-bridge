"""Content-addressed upstream inputs. Nothing runs at import time."""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def note(message):
    print(message, file=sys.stderr, flush=True)


def sdk_root():
    override = os.getenv('ANDROID_HOME') or os.getenv('ANDROID_SDK_ROOT')
    if override:
        return Path(override).expanduser().resolve()
    home = Path.home()
    if sys.platform == 'darwin':
        return home / 'Library' / 'Android' / 'sdk'
    if os.name == 'nt':
        return Path(os.getenv('LOCALAPPDATA') or home / 'AppData' / 'Local') / 'Android' / 'Sdk'
    return home / 'Android' / 'Sdk'


def adb_path():
    name = 'adb.exe' if os.name == 'nt' else 'adb'
    local = sdk_root() / 'platform-tools' / name
    return os.getenv('ADB') or shutil.which('adb') or (str(local) if local.is_file() else name)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def verify_asset(path, info):
    if path.stat().st_size != info['size'] or digest(path) != info['sha256']:
        raise ValueError(f'Incorrect size or SHA-256 for {path}. Check version or remove the bad local file.')
    return path


def atomic_bytes(target, data):
    target.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as fp:
        tmp = Path(fp.name)
        try:
            fp.write(data)
            fp.close()
            os.replace(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)


def fetch_blob(url, output, size):
    if not url.startswith('https://'):
        raise ValueError('Expected an HTTPS upstream URL')
    req = Request(url, headers={'Accept': 'application/octet-stream', 'User-Agent': 'Mobile-Task-Bridge'})
    with urlopen(req, timeout=85) as response, output.open('wb') as tmp:
        total = 0
        while chunk := response.read(1 << 20):
            total += len(chunk)
            if total > size:
                raise ValueError('Download is larger than the locked size')
            tmp.write(chunk)


def get_asset(info, cache, offline=False, local=None):
    target = cache / 'blobs' / info['sha256']
    if local is not None:
        return verify_asset(Path(local).expanduser().resolve(), info)
    if target.is_file():
        return verify_asset(target, info)
    if offline:
        raise FileNotFoundError('Offline cache miss for ' + info['url'])
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as f:
        pending = Path(f.name)
    try:
        note('Fetching ' + info['url'])
        for attempt, url in enumerate([info['url'], info.get('fallback', info['url']), info['url']]):
            try:
                fetch_blob(url, pending, info['size'])
                verify_asset(pending, info)
                break
            except (OSError, HTTPError, ValueError) as exc:
                if attempt == 2:
                    raise RuntimeError(f'Could not obtain verified {info["url"]}: {exc}') from exc
                time.sleep(attempt + 1)
        os.replace(pending, target)
    finally:
        pending.unlink(missing_ok=True)
    return target


def run_command(args, *, cwd=None, timeout=120, check=True):
    args = [str(arg) for arg in args]
    try:
        result = subprocess.run(args, cwd=cwd, capture_output=True, timeout=timeout, check=False)
    except FileNotFoundError as e:
        raise RuntimeError(f'Required executable not found: {args[0]}') from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f'{Path(args[0]).name} timed out after {timeout}s') from e
    if check and result.returncode:
        reason = (result.stderr or result.stdout).decode('utf-8', 'replace').strip()
        if len(reason) > 1100:
            reason = reason[:800] + '\n...\n' + reason[-280:]
        raise RuntimeError(f'{Path(args[0]).name} exited {result.returncode}: {reason}')
    return result.stdout
