"""Read a self-contained local WebView and validate its evidence."""
import base64
import hashlib
import json
import re


def check_local_names(names):
    if (not isinstance(names, list) or not 1 <= len(names) <= 256 or 'index.html' not in names
            or any(not isinstance(p, str) or len(p) > 220 or '..' in p or not re.fullmatch(
                r'(?:[a-zA-Z0-9][\w.-]*/)*[a-zA-Z0-9][\w.-]*\.(html|js|css|json|svg|png|jpe?g|webp|woff2|wav|mp3|m4a|ogg)',
                p, re.ASCII) for p in names)
            or len({p.lower() for p in names}) != len(names)):
        raise ValueError('Use 1 to 256 unique relative local web asset names, including index.html')


def local_site(plan, templates):
    encoded = templates['local_sites'][plan['id']]
    check_local_names(list(encoded))
    site = {key: base64.b64decode(data, validate=True) for key, data in encoded.items()}
    hashes = {key: hashlib.sha256(data).hexdigest() for key, data in site.items()}
    if hashes != plan['local_files']:
        raise ValueError('Local web assets changed for ' + plan['id'])
    return site


def stage_local_site(folder, site):
    for name, data in site.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)


def check_local_snapshot(plan, data):
    if (not isinstance(data, dict) or data.get('ref') != plan['ref']
            or not isinstance(data.get('epoch'), str) or not data['epoch']
            or type(data.get('pageStart')) not in (float, int) or not data['pageStart'] > 0
            or not isinstance(data.get('app'), dict)):
        raise ValueError('Invalid local WebView evidence for ' + plan['id'])
    json.dumps(data, allow_nan=False)
