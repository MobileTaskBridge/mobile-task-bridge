"""Build independent Android plans from official ScaleWoB input hashes and approved state keys."""
import hashlib
import json
from pathlib import Path
import re


DATA = Path(__file__).resolve().parents[1] / 'mtb/data'


def inputs():
    return json.loads((DATA / 'scale-pages.json').read_bytes())


def plans():
    libraries = json.loads((DATA / 'scale-libraries.json').read_bytes())
    fields = json.loads((DATA / 'scale-fields.json').read_bytes())
    result = {}
    for key, listing in inputs().items():
        ref, lock = listing['ref'], listing['lock']
        inventory = listing['inventory']
        if (key != 'scalewob/' + ref.lower() or not re.fullmatch(r'[a-zA-Z0-9]+', ref)
                or lock['sha256'] != hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
                or lock['size'] != sum(v[0] for v in inventory['files'].values())
                or lock['files'] != len(inventory['files']) or inventory['ref'] != ref):
            raise ValueError('Inconsistent ScaleWoB ID or official digest')
        files = {k: libraries[k] for k in listing['libraries']}
        for meta in files.values():
            if (not meta['url'].startswith(('https://cdn.jsdelivr.net/npm/', 'https://cdnjs.cloudflare.com/',
                                             'https://cdn.tailwindcss.com/'))
                    or not re.fullmatch('[a-f0-9]{64}', meta['sha256']) or meta['size'] <= 0):
                raise ValueError('Unrecognized ScaleWoB presentation library')
        queries = fields[key]
        if (not 0 < len(queries) <= 128 or queries != sorted(set(queries)) or any(
                not re.fullmatch(r'(?:state|local):[a-zA-Z_]\w{0,59}', q, re.ASCII)
                or q.split(':')[1] in {'constructor', '__proto__', 'prototype'}
                or re.search(r'password|passwd|secret|passcode|token|credential|cookie|sessionid|salt|hash|apikey', q, re.I)
                for q in queries)):
            raise ValueError('Unexpected ScaleWoB field list')
        result[key] = dict(driver='scale_web', queries=queries, package='org.mtb.scale.s_' + ref.lower(), min_sdk=33,
                           version='official-' + lock['sha256'][:16], activity='org.mtb.probe.Sample',
                           files=files, source_lock=lock, page_lock=listing['page_lock'])
    return result


def add_plans(deploy, catalog):
    expected = {k for k, row in catalog.items() if row['source'] == 'ScaleWoB'}
    local, locks = plans(), inputs()
    if expected != local.keys():
        raise ValueError('ScaleWoB source inventory differs from the phone catalog')
    for key, plan in local.items():
        if catalog[key]['ref'] != locks[key]['ref']:
            raise ValueError('ScaleWoB reference case changed')
        deploy[key] = plan
