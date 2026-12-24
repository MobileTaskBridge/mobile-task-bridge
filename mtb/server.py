"""Loopback only. Serves catalog data and code downloads. No file browser or device endpoint."""
from __future__ import annotations

from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import errno
import json
import os
import re
import secrets
import sys
import threading
from urllib.parse import urlsplit
import webbrowser

from . import community, share
from .cases import case_index, reviewed_pair
from .catalog import DRIVERS, ROOT, prompt_document, public_catalog, read, search, suggest
from .local_web import SMS_TABLES, bundled_site
from .export import choose, ensure_ids, review_selection, scripts, string, zip_bytes, zip_scripts
from .samples import TESTED_MAI, sample_index, sample_inputs

STATIC = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
          '/labels.js': ('labels.js', 'text/javascript'), '/icons.js': ('icons.js', 'text/javascript'),
          '/community.js': ('community.js', 'text/javascript'), '/community.css': ('community.css', 'text/css'),
          '/share.css': ('share.css', 'text/css'),
          '/history.js': ('history.js', 'text/javascript'),
          '/search.js': ('search.js', 'text/javascript'), '/samples.js': ('samples.js', 'text/javascript'),
          '/cases.js': ('cases.js', 'text/javascript'), '/cases.css': ('cases.css', 'text/css'),
          '/tasks.js': ('tasks.js', 'text/javascript'), '/sources.js': ('sources.js', 'text/javascript'),
          '/about/': ('../../site/index.html', 'text/html'),
          '/about/index.html': ('../../site/index.html', 'text/html'),
          '/about/style.css': ('../../site/style.css', 'text/css'),
          '/about/scenes.css': ('../../site/scenes.css', 'text/css'),
          '/about/scenes.js': ('../../site/scenes.js', 'text/javascript'),
          '/about/site.js': ('../../site/site.js', 'text/javascript'),
          '/about/logo.svg': ('../../site/logo.svg', 'image/svg+xml'),
          '/style.css': ('style.css', 'text/css'), '/logo.svg': ('logo.svg', 'image/svg+xml')}
MAX_BODY = 96 * 1024
DEMO = {f'/about/demo/{lang}.{ext}': (f'{lang}.{ext}', mime)
        for lang in ('en', 'zh') for ext, mime in [('mp4', 'video/mp4'), ('jpg', 'image/jpeg')]}


def sms_preview():
    """A single reviewed page, with opaque origin and a fresh in-memory store on each load."""
    site = bundled_site(SMS_TABLES, DRIVERS[SMS_TABLES])
    page = site['index.html']
    # Sandbox denies access to origin storage. The Android assets stay byte-for-byte unchanged.
    js = (b'(function(localStorage){\n' + site['app.js'] +
          b'\n})({getItem(k){return this[k]??null},setItem(k,v){this[k]=v}});')
    return page.replace(b'href="style.css"', b'href="data:text/css;base64,' +
                        b64encode(site['style.css']) + b'"').replace(
        b'src="app.js"', b'src="data:text/javascript;base64,' + b64encode(js) + b'"')


def source_index():
    """Keep app setup available if local source references are being edited."""
    try:
        sources = read('sources.json')
    except (OSError, ValueError, RecursionError):
        return {}
    return sources if isinstance(sources, dict) else {}


def history_index():
    """Return display data and script checks only. No file access via client-supplied paths."""
    from . import artifacts, audit, history

    def keep(record, fields):
        return {key: record[key] for key in fields if key in record}

    def event_view(attempt_id, index, event, outputs):
        view = keep(event, ('at', 'status', 'action', 'note', 'apps', 'proposed', 'actual',
                            'allowed', 'forbidden', 'allow_design', 'resources', 'evidence', 'revised'))
        if index == 1 and event.get('review_mode') in history.REVIEW_MODES:
            view['review_mode'] = event['review_mode']
        if event.get('design_mode') in history.DESIGN_MODES:
            view['design_mode'] = event['design_mode']
        if isinstance(event.get('files'), list):
            view['files'] = [path for path in event['files'] if isinstance(path, str)]
        if 'digests' in event:
            check = artifacts.inspect_event(attempt_id, index, event)
            archive, output = check['archive'], check['output']
            view['artifact'] = dict(
                event=index,
                archive=archive if archive in ('verified', 'legacy', 'missing', 'damaged') else 'damaged',
                output=output if output in ('match', 'missing', 'changed', 'unknown') else 'unknown')
            if (archive == 'verified' and check.get('inputs') and 'artifact' in event
                    and event.get('action') in ('export', 'batch')
                    and event.get('status') == 'exported'):
                view['artifact']['shareable'] = True
            if len(view.get('files', [])) == 2 and isinstance(event['digests'], dict):
                paths = tuple(sorted(view['files']))
                outputs.setdefault(paths, []).append((event['digests'], view['artifact']))
        if event.get('policy_source') in ('flags', 'file', 'ask', 'inherit', 'default'):
            view['policy_source'] = event['policy_source']
        params = event.get('params')
        if event.get('action') in ('instance', 'batch') and isinstance(params, dict):
            view['params'] = {k: v for k, v in params.items()
                              if isinstance(k, str) and type(v) in (str, bool, int, float)}
        if event.get('action') == 'batch':
            for key in ('preauthorized', 'approved'):
                if isinstance(event.get(key), list):
                    # Display only gap IDs, never a batch approval token (id@digest).
                    view[key] = [gap for gap in event[key] if isinstance(gap, str) and '@' not in gap]
        if 'missing' in event:
            view['missing'] = [keep(m, ('level', 'app')) for m in event['missing']]
        if 'changes' in event:
            fields = ('level', 'app', 'problem', 'scope', 'size', 'impact', 'design', 'reuse')
            view['changes'] = [keep(change, fields) for change in event['changes']]
        return view

    tasks = []
    for task in history.list_tasks():
        item = keep(task, ('id', 'task', 'status', 'updated'))
        outputs = {}
        item['attempts'] = [
            dict(keep(attempt, ('id', 'status')),
                 review=keep(audit.summary(attempt), ('mode', 'status', 'event', 'cases', 'mismatches', 'skipped')),
                 events=[event_view(attempt['id'], i, e, outputs) for i, e in enumerate(attempt['events'], 1)])
            for attempt in task['attempts']
        ]
        # A repeated pair of path strings is only a hint. Never open the original outputs here.
        for versions in outputs.values():
            if any(digests != versions[0][0] for digests, _ in versions):
                for _, check in versions:
                    check['shared'] = True
        tasks.append(item)
    return tasks


class Choice:
    """One task from an existing coding agent and exactly one response from its local review page."""

    def __init__(self, task, apps, candidates, notes=()):
        self.task = string(task)
        if not self.task:
            raise ValueError('Provide the original task for review')
        self.candidates = list(dict.fromkeys([*apps, *ensure_ids(list(candidates))]))
        if not self.candidates:
            raise ValueError('Supply at least one --app recommendation or --candidate alternative')
        self.notes = {}
        for key, value in notes:
            if key not in self.candidates or key in self.notes:
                raise ValueError('Give at most one note per proposed version')
            value = string(value, 600)
            if not value:
                raise ValueError('An app note must contain text')
            self.notes[key] = value
        self.token = secrets.token_urlsafe(32)
        self.done = threading.Event()
        self.lock = threading.Lock()
        self.result = None

    def submit(self, body):
        if body == {'cancel': True} and body['cancel'] is True:
            return {'cancelled': True}
        if set(body) - {'apps', 'focus', 'fingerprints', 'observe', 'login', 'restore'}:
            raise ValueError('Review accepts only the proposed apps and their options')
        selected = ensure_ids(body.get('apps', []))
        if not selected or not set(selected) <= set(self.candidates):
            raise ValueError('Choose one or more proposed implementations')
        if not isinstance(body.get('fingerprints'), dict):
            raise ValueError('Review requires version fingerprints')
        return review_selection(dict(body, task=self.task, locked=True))


class CatalogHandler(BaseHTTPRequestHandler):
    server_version = 'MobileTaskBridge'
    sys_version = ''
    timeout = 12

    def log_message(self, *args):
        pass  # Keep task text and local request details out of logs.

    def headers_ok(self):
        host = self.headers.get('Host', '')
        port = self.server.server_port
        return host in {f'127.0.0.1:{port}', f'localhost:{port}'} and self.headers.get('Origin') in (
            None, 'http://' + host)

    def send_headers(self, length, mime, code, name=None, *, sandbox=False, extra=()):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        policy = ("sandbox allow-scripts; default-src 'none'; script-src data:; style-src data:; "
                  if sandbox else "default-src 'self'; object-src 'none'; ")
        self.send_header('Content-Security-Policy', policy + "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        if name:
            self.send_header('Content-Disposition', 'attachment; filename="' + name + '"')
        for field, value in extra:
            self.send_header(field, value)
        self.end_headers()

    def send(self, data, mime, code=200, name=None, *, sandbox=False):
        self.send_headers(len(data), mime, code, name, sandbox=sandbox)
        if self.command != 'HEAD':
            self.wfile.write(data)

    def send_demo(self, filename, mime):
        file = ROOT.parent / 'site' / 'demo' / filename
        try:
            if file.resolve() != file or not file.is_file():
                return self.reply({'error': 'Not found'}, 404)
            stream = file.open('rb')
        except (OSError, RuntimeError):
            return self.reply({'error': 'Not found'}, 404)
        with stream:
            size = os.fstat(stream.fileno()).st_size
            start, end, status = 0, size - 1, 200
            extra = [('Accept-Ranges', 'bytes')]
            # Browser media requests use one range. Serve the full file for other units
            # or multiple ranges. HEAD always reports the complete representation.
            match = re.fullmatch(r'bytes=([0-9]{0,20})-([0-9]{0,20})', self.headers.get('Range', ''), re.I)
            if self.command == 'GET' and match and 'If-Range' not in self.headers:
                first, last = match.groups()
                if first:
                    start = int(first)
                    if last:
                        end = min(end, int(last))
                else:
                    start = max(0, size - int(last or 0))
                if start > end:
                    extra.append(('Content-Range', f'bytes */{size}'))
                    return self.send_headers(0, mime, 416, extra=extra)
                status = 206
                extra.append(('Content-Range', f'bytes {start}-{end}/{size}'))
            length = end - start + 1
            self.send_headers(length, mime, status, extra=extra)
            if length and self.command == 'GET':
                try:
                    self.connection.sendfile(stream, offset=start, count=length)
                except (ConnectionError, TimeoutError):
                    pass  # Closing or seeking in the player can interrupt an earlier read.
                except OSError as exc:
                    # macOS sendfile also reports ENOTCONN when the browser cancels.
                    if exc.errno != errno.ENOTCONN:
                        raise

    def reply(self, obj, code=200):
        self.send(json.dumps(obj, ensure_ascii=False, allow_nan=False).encode('utf-8'),
                  'application/json; charset=utf-8', code)

    def authorized(self):
        review = self.server.review
        if review is None:
            return True
        token = self.headers.get('X-MTB-Review', '')
        return token.isascii() and secrets.compare_digest(token, review.token)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.headers_ok():
            return self.reply({'error': 'Local origin required'}, 403)
        try:
            path = urlsplit(self.path).path
        except ValueError:
            return self.reply({'error': 'Invalid path'}, 400)
        if path in DEMO:
            return self.send_demo(*DEMO[path])
        if self.command == 'HEAD':
            return self.reply({'error': 'Not found'}, 404)
        if path == '/preview/sms-tables/':
            try:
                page = sms_preview()
            except (KeyError, ValueError, OSError):
                return self.reply({'error': 'Bundled preview unavailable. Check the pinned SMS Tables files.'}, 409)
            return self.send(page, 'text/html; charset=utf-8', sandbox=True)
        if path == '/api/history':
            if self.server.review:
                return self.reply({'error': 'Not found'}, 404)
            if self.headers.get('X-MTB') != '1' or self.headers.get('Sec-Fetch-Site') not in (None, 'same-origin'):
                return self.reply({'error': 'Local JSON request required'}, 403)
            try:
                return self.reply({'tasks': history_index()})
            except (OSError, RuntimeError, ValueError, TypeError, KeyError):
                return self.reply({'error': 'Cannot read local task history.'}, 500)
        if path == '/api/catalog':
            if not self.authorized():
                return self.reply({'error': 'Open the private review link printed by your coding agent.'}, 403)
            data = dict(public_catalog(), initial=self.server.initial)
            if self.server.review:
                data['candidates'] = self.server.review.candidates
                data['notes'] = self.server.review.notes
            else:
                data['history_available'] = True
                try:
                    data['community'] = community.index()
                except community.INVALID:
                    data['community'] = {'tasks': [], 'components': [], 'unavailable': True}
                data['sources'] = source_index()
                data['samples'] = sample_index()
                data['cases'] = case_index()
                data['tested_mai'] = TESTED_MAI
            return self.reply(data)
        if path not in STATIC:
            return self.reply({'error': 'Not found'}, 404)
        file, mime = STATIC[path]
        self.send((ROOT / 'web' / file).read_bytes(), mime + '; charset=utf-8')

    def do_POST(self):
        if (not self.headers_ok() or not self.authorized() or self.headers.get('X-MTB') != '1' or
                self.headers.get_content_type() != 'application/json'):
            return self.reply({'error': 'Local JSON request required'}, 403)
        try:
            length = int(self.headers.get('Content-Length', -1))
            if not 1 <= length <= MAX_BODY:
                return self.reply({'error': 'Invalid request length'}, 413)
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError('Expected a JSON object')
            review = self.server.review
            if review:
                if self.path != '/api/choose':
                    return self.reply({'error': 'Only selection is available in this session.'}, 404)
                result = review.submit(body)
                with review.lock:
                    if review.done.is_set():
                        return self.reply({'error': 'Review already completed'}, 409)
                    self.reply({'received': True})
                    self.wfile.flush()
                    review.result = result
                    review.done.set()
                return
            if self.path == '/api/share-preview':
                if self.headers.get('Sec-Fetch-Site') not in (None, 'same-origin'):
                    return self.reply({'error': 'Local JSON request required'}, 403)
                if set(body) != {'attempt', 'event', 'lang'}:
                    raise ValueError('Expected attempt, event and lang')
                return self.reply(share.preview(**body))
            if self.path == '/api/community-zip':
                try:
                    name, data = community.download(body)
                except community.INVALID:
                    return self.reply({'error': 'Unavailable or stale version. Refresh the community page.'}, 409)
                return self.send(data, 'application/zip', name=name)
            if self.path == '/api/search':
                text = string(body.get('q', ''))
                public_only = body.get('level') == 'public'
                groups = search(text, string(body.get('source', ''), 60),
                                deployable=body.get('level') == 'plan', verified=body.get('level') == 'verified',
                                intent=body.get('intent') is True, public_only=public_only,
                                app_type=string(body.get('app_type', ''), 24),
                                language=string(body.get('language', ''), 16), observed=body.get('observed') is True,
                                used_by=string(body.get('used_by', ''), 60), category=string(body.get('category', ''), 40),
                                distribution=string(body.get('distribution', ''), 60))
                return self.reply({'groups': groups, 'suggestions': suggest(text, public_only=public_only)})
            if self.path == '/api/prompt':
                selected = ensure_ids(body.get('apps', []))
                selection = body.get('selection')
                changes = body.get('changes', {})
                if not isinstance(changes, dict):
                    raise ValueError('Expected environment settings')
                return self.reply(prompt_document(string(body.get('task', '')), selected,
                                                  body.get('locked', False), selection,
                                                  lang=body.get('lang', 'zh'), changes=changes,
                                                  review=body.get('review', 'ask')))
            if self.path == '/api/review':
                return self.reply(review_selection(body))
            if self.path == '/api/setup':
                if body.keys() & {'example', 'mai_task', 'parameter'}:
                    raise ValueError('Use the task download for an example or a MAI task.')
                setup = scripts(body)['setup.py']
                return self.send(setup.encode('utf-8'), 'application/octet-stream', name='setup.py')
            if self.path in ('/api/case', '/api/case-files'):
                try:
                    pair = reviewed_pair(body)
                except (KeyError, ValueError, TypeError, OSError, SyntaxError, RuntimeError) as exc:
                    raise ValueError('This case or its files have changed. Refresh or check the project version.') from exc
                if self.path == '/api/case-files':
                    return self.reply(pair)
                return self.send(zip_scripts(pair), 'application/zip', name='mtb-' + body['id'] + '.zip')
            if self.path == '/api/sample':
                if set(body) != {'id', 'fingerprint'} or not isinstance(body['fingerprint'], str):
                    raise ValueError('Choose a fixed sample and its revision')
                raw, rule = sample_inputs(body['id'], body['fingerprint'])
                return self.send(zip_bytes(raw, judge=rule), 'application/zip', name='mobile-task.zip')
            if self.path == '/api/export':
                return self.send(zip_bytes(body), 'application/zip', name='mobile-task.zip')
            if self.path == '/api/validate':
                plan = choose(body)
                return self.reply({'task': plan['task'], 'apps': [p['id'] for p in plan['apps']]})
            self.reply({'error': 'Not found'}, 404)
        except (ValueError, TypeError, KeyError, RecursionError, UnicodeError) as exc:
            self.reply({'error': str(exc)[:320].encode('utf-8', 'replace').decode('utf-8')}, 400)


def create_server(port=0, task='', apps=(), selection=None):
    if not 0 <= port <= 65535:
        raise ValueError('Invalid port number')
    if selection is not None:
        if task or apps:
            raise ValueError('Open either a selection file or a new app/task request')
        initial = review_selection(selection)
    else:
        initial = {'apps': ensure_ids(list(apps)), 'task': string(task)}
    server = ThreadingHTTPServer(('127.0.0.1', port), CatalogHandler)
    server.initial = initial
    server.review = None
    return server


def serve_choice(port, open_browser, task, apps, candidates, lang='en', timeout=None, notes=()):
    selection = Choice(task, ensure_ids(list(apps)), candidates, notes)
    if timeout is not None and timeout <= 0:
        raise ValueError('Review timeout must be a positive number of seconds')
    with create_server(port, selection.task, apps) as server:
        server.review = selection
        address = f'http://127.0.0.1:{server.server_port}/?lang={lang}#review={selection.token}'
        # Send logs to stderr so the current coding agent can read stdout as a selection file.
        print(address, file=sys.stderr, flush=True)
        worker = threading.Thread(target=server.serve_forever, args=(.1,), daemon=True)
        worker.start()
        try:
            if open_browser:
                threading.Thread(target=webbrowser.open, args=(address,), daemon=True).start()
            if not selection.done.wait(timeout):
                raise RuntimeError('Review timed out. No selection was submitted.')
        finally:
            server.shutdown()
            worker.join()
    return selection.result


def serve(port, open_browser, task, apps, selection=None, lang='en'):
    with create_server(port, task, apps, selection) as server:
        address = f'http://127.0.0.1:{server.server_port}/'
        if lang == 'zh':
            address += '?lang=zh'
        print(f'Mobile Task Bridge · {address}  (Ctrl+C to stop)', flush=True)
        if open_browser:
            threading.Thread(target=webbrowser.open, args=(address,), daemon=True).start()
        server.serve_forever()
