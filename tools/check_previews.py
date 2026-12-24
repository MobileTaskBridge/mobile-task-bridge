"""Check public preview URLs without opening a device or including local app state."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urlsplit
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb.catalog import records


def image_digests():
    return json.loads((Path(__file__).resolve().parent / 'fixtures/preview-digests.json').read_bytes())


def preview_urls():
    urls = {}
    for row in records().values():
        if row['preview_type'] == 'bundled':
            continue  # The isolated local preview is exercised by the browser tests.
        candidates = [row['preview'], *row.get('extra_previews', {}).values()]
        if row.get('local_preview'):
            candidates.append(row['local_preview'][1])
        for url in candidates:
            if url:
                urls.setdefault(urldefrag(url)[0], set()).add(row['id'])
    return urls


def probe(url, locks):
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.username or parts.password or parts.hostname not in {
            'github.com', 'raw.githubusercontent.com', 'tongyi-mai.github.io', 'mobilegym.dev', 'os-copilot.github.io',
            'acrab-agentic-labs.github.io', 'scalewob.github.io', 'f-droid.org'}:
        return {'url': url, 'status': 'outside scope'}
    expected = locks.get(url)
    for attempt in range(2):
        if attempt:
            time.sleep(1)
        try:
            req = Request(url, method='GET', headers={'User-Agent': 'Mobile-Task-Bridge/preview-audit'})
            with urlopen(req, timeout=16) as r:
                mime = r.headers.get_content_type()
                body = r.read((10 << 20) + 1 if expected else 1024)
                result = dict(url=url, status=r.status, mime=mime)
                if urlsplit(r.url).scheme != 'https' or not body:
                    result['status'] = 'empty or insecure redirect'
                if expected:
                    result['observed_sha256'] = sha256(body).hexdigest()
                    result['hash_matches'] = result['observed_sha256'] == expected
                return result
        except HTTPError as exc:
            status = exc.code
            if status not in (408, 500, 502, 503, 504):
                break
        except (OSError, URLError) as exc:
            reason = getattr(exc, 'reason', exc)
            status = 'tls' if isinstance(reason, ssl.SSLError) else 'unreachable'
    return {'url': url, 'status': status}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--retry', type=Path, help='Reuse previous successes and recheck the rest')
    cli.add_argument('--workers', type=int, default=3, choices=range(1, 6))
    args = cli.parse_args()
    cached = {}
    if args.retry:
        for line in args.retry.read_bytes().splitlines():
            row = json.loads(line)
            if row['status'] == 200 and row.get('hash_matches', True):
                cached[row['url']] = row
    locks = image_digests()
    urls = sorted(preview_urls())

    def test(url):
        if url in cached:
            return cached[url]
        return probe(url, locks)

    with ThreadPoolExecutor(args.workers) as pool:
        for result in pool.map(test, urls):
            print(json.dumps(result, sort_keys=True, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
