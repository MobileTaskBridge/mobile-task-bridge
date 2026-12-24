"""Acquire only files declared in the selected ScaleWoB page's reviewed manifest."""
from __future__ import annotations

import hashlib
import http.client
import json
from pathlib import Path
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor

from .assets import atomic_bytes, note, verify_asset


def scale_connection(pin):
    host = 'niumascript.com'
    conn = http.client.HTTPSConnection(host, timeout=24)
    try:
        conn.connect()
    except ssl.SSLCertVerificationError as exc:
        conn.close()
        if exc.verify_code != 10 or not pin:
            raise ValueError(f'ScaleWoB TLS verification failed at {host}: {exc.verify_message}. '
                             'Use a verified cache or authorized --scalewob-dir, or wait for renewal.') from exc
        # A local operator can supply an independently trusted leaf digest for an expired
        # certificate. Send no HTTP request before checking the exact DER bytes. No redirects.
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        conn = http.client.HTTPSConnection(host, timeout=24, context=ctx)
        conn.connect()
    if pin and hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest() != pin:
        conn.close()
        raise ValueError('ScaleWoB certificate differs from the explicit local pin')
    conn.auto_open = False
    return conn


def check_scale_path(ref, name):
    if (not re.fullmatch(r'[A-Za-z0-9]+', ref) or
            not re.fullmatch(r'(?:[\w-]+/)*[\w.-]+\.(?:html|css|js)', name, re.ASCII) or '..' in name):
        raise ValueError('Unexpected ScaleWoB resource path')


def scale_download(ref, name, pin, size):
    check_scale_path(ref, name)
    for attempt in range(3):
        conn = None
        try:
            conn = scale_connection(pin)
            conn.request('GET', f'/scalewob-env/{ref}/{name}', headers={'User-Agent': 'Mobile-Task-Bridge'})
            response = conn.getresponse()
            if response.status != 200:
                if response.status >= 500 or response.status == 429:
                    raise OSError('HTTP ' + str(response.status))
                raise ValueError(f'ScaleWoB {ref}/{name} returned HTTP {response.status}')
            return response.read(size + 1)
        except (OSError, http.client.HTTPException):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
        finally:
            if conn:
                conn.close()


def freeze_scale(plan, inventory, cache, source=None, offline=False, pin=None):
    """Populate an immutable per-version page tree and verify all inputs on every use."""
    ref = plan['ref']
    fingerprint = hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
    if fingerprint != plan['source_lock']['sha256'] or not re.fullmatch('[a-zA-Z0-9]+', ref):
        raise ValueError('Unexpected ScaleWoB inventory')
    if pin:
        pin = pin.lower().replace(':', '')
        if not re.fullmatch('[a-f0-9]{64}', pin):
            raise ValueError('Expected an independently trusted SHA-256 certificate fingerprint')
    root = cache / 'scale' / fingerprint
    folder = Path(source).expanduser().resolve(strict=True) if source else None
    files = inventory['files']
    if (not files or len(files) > 400 or sum(v[0] for v in files.values()) > 80 << 20 or
            any(not 0 < v[0] <= 12 << 20 for v in files.values())):
        raise ValueError('Unexpected ScaleWoB inventory size')

    if inventory.get('ref') != ref or 'index.html' not in files:
        raise ValueError('Unexpected ScaleWoB entry point')
    for name in files:
        check_scale_path(ref, name)

    def acquire(name):
        size, digest_hex = files[name]
        expected = dict(size=size, sha256=digest_hex)
        path = root / ref / name
        if folder:
            original = folder / ref / name
            if original.resolve(strict=True) != original or not original.is_file():
                raise ValueError('Expected a regular ScaleWoB source file')
            data = verify_asset(original, expected).read_bytes()
        elif path.is_file():
            verify_asset(path, expected)
            return
        elif offline:
            raise FileNotFoundError(f'Offline cache miss for ScaleWoB {ref}/{name}')
        else:
            data = scale_download(ref, name, pin, size)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest_hex:
            raise ValueError(f'Upstream ScaleWoB file changed: {ref}/{name}. Review the version before rebuilding.')
        atomic_bytes(path, data)

    # Check the entry point (including TLS) before requesting the other files.
    acquire('index.html')
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(acquire, (name for name in files if name != 'index.html')))
    atomic_bytes(root / 'manifest.json', json.dumps(inventory, sort_keys=True).encode())
    note(f'ScaleWoB {ref}: verified {len(files)} page files under {root}')
    return root


def frozen_photos(cache, media, offline, source, root):
    """Only immutable JPEGs from the reviewed image set. Log missing nonessential media."""
    if not media:
        return {}
    version = hashlib.sha256(json.dumps(media, sort_keys=True).encode()).hexdigest()
    selection = root / ('photos-' + version + '.json')
    locked = json.loads(selection.read_bytes()) if selection.is_file() else None
    if locked is not None and (not isinstance(locked, list) or not set(locked) <= media.keys()):
        raise ValueError('Invalid ScaleWoB photo selection')
    requested = media if locked is None else {key: media[key] for key in locked}

    def fetch(item):
        key, (size, sha) = item
        if not re.fullmatch('photo-[0-9]+-[a-fA-F0-9]+', key) or not 1 <= size <= 800000:
            raise ValueError('Unrecognized ScaleWoB media')
        info = dict(sha256=sha, size=size, url='https://images.unsplash.com/' + key + '?w=360&q=75&fm=jpg')
        path = cache / 'blobs' / sha
        if source:
            root = Path(source).expanduser().resolve()
            original = root / '_cdn' / 'unsplash' / key / (key + '_w360_mtb.jpg')
            if original.is_file() and original.resolve() == original:
                atomic_bytes(path, verify_asset(original, info).read_bytes())
        if not path.is_file() and not offline:
            try:
                from urllib.request import Request, urlopen
                req = Request(info['url'], headers={'User-Agent': 'Mobile-Task-Bridge'})
                with urlopen(req, timeout=8) as r:
                    data = r.read(size + 1)
                if len(data) == size and hashlib.sha256(data).hexdigest() == sha:
                    atomic_bytes(path, data)
            except (OSError, http.client.HTTPException):
                pass
        if path.is_file():
            return 'photos/' + key + '.jpg', verify_asset(path, info).read_bytes()
        return None

    with ThreadPoolExecutor(max_workers=5) as pool:
        photos = dict(pair for pair in pool.map(fetch, requested.items()) if pair)
    # Later network recovery must not silently change the installed package on reset.
    if locked is None:
        selected = sorted(Path(name).stem for name in photos)
        atomic_bytes(selection, json.dumps(selected).encode())
    elif len(photos) != len(locked):
        raise FileNotFoundError('Previously frozen ScaleWoB photo missing. Restore the cache before resetting.')
    if len(photos) < len(media):
        note(f'Missing {len(media) - len(photos)} optional ScaleWoB photos. Check visual fidelity before use.')
    return photos
