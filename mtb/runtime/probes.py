"""Read the current state of a selected mock. Each asynchronous read has a fresh ID."""
from __future__ import annotations
from .gma_android import is_gma_driver
import base64
from contextlib import closing
import json
import re
import secrets
import sqlite3
from xml.etree import ElementTree
import time

from .android import wait_for
from .local_web import check_local_snapshot
from .assets import atomic_bytes, digest


def maybe_json(data):
    try:
        return json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def web_read(device, plan, initial=None, *, cold_start=False):
    package = plan['package']
    nonce = secrets.token_hex(8)
    extra = []
    if plan['driver'] == 'scale_web':
        if initial is not None:
            raise ValueError('No seed override for local ScaleWoB')
        indexes = [plan['queries'].index(q) for q in plan['observe']]
        extra = ['--es', 'fields', json.dumps(indexes, separators=(',', ':'))]
    if initial is not None:
        config = json.dumps(initial, ensure_ascii=False, separators=(',', ':')).encode()
        if len(config) > 48000:
            raise ValueError('MAI initialization payload is too large')
        extra = ['--es', 'initial', base64.b64encode(config).decode()]
    last_request = 0.0

    def read():
        nonlocal last_request
        # Android can report a successful launch while the first WebView document is still loading.
        # Retry only the fixed initial seed or a read, never a GUI action.
        if time.monotonic() - last_request > 1.0:
            device.shell('am', 'broadcast', '-a', package + '.READ', '-p', package,
                         '--es', 'request', nonce, *extra)
            last_request = time.monotonic()
        data = maybe_json(device.adb('exec-out', 'run-as', package, 'cat', 'files/state.json', check=False))
        if isinstance(data, dict) and data.get('request') == nonce:
            if isinstance(data.get('value'), dict) and data['value'].get('error') == 'not ready':
                return None
            if not isinstance(data.get('value'), dict) or data['value'].get('error') or not data.get('epoch'):
                raise ValueError('Invalid WebView observation for ' + plan['id'])
            return dict(data['value'], epoch=data['epoch'])
        return None
    # A new WebView process may still be loading the first document after Android
    # reports the activity ready. Keep ordinary evaluator reads bounded separately.
    data = wait_for(read, 30 if cold_start else 12, 'a fresh WebView snapshot from ' + plan['id'])
    if plan['driver'] == 'maigym':
        if (data.get('env_id') != plan['ref'] or not isinstance(data.get('state'), dict)
                or data['state'].get('meta', {}).get('seed') != 0 or not isinstance(data.get('actions'), list)
                or not isinstance(data.get('events'), list)):
            raise ValueError('Wrong MAI environment or seed')
    elif plan['driver'] == 'scale_web':
        check_scale_web_snapshot(plan, data)
    elif plan['driver'] == 'taodian':  # taodian
        from .taodian import check_taodian_snapshot
        check_taodian_snapshot(plan, data)  # taodian
    elif plan['driver'] == 'local_web':  # local-web
        check_local_snapshot(plan, data)  # local-web
    else:
        check_mobilegym_snapshot(plan, data)
    return data


def check_scale_web_snapshot(plan, data):
    if (data.get('ref') != plan['ref'] or not isinstance(data.get('app'), dict)
            or set(data['app']) != set(plan['observe']) or not data.get('epoch')
            or type(data.get('pageStart')) not in (int, float) or not data['pageStart'] > 0):
        raise ValueError('Unexpected local ScaleWoB evidence for ' + plan['ref'])


def check_theme_snapshot(data):
    # Theme Store reads ThemeService and the mock launcher. It has no app store of its own.
    app = data['app']
    themes = app.get('themes')
    if (data.get('registered') != [] or not isinstance(themes, list) or len(themes) != 11
            or app.get('fontCount') != 1 or app.get('aodCount') != 8 or 'wallpaper' not in app):
        raise ValueError('Incomplete Theme Store service or inventory')
    identifier = r'[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}'
    ids = {r['id'] for r in themes if isinstance(r, dict) and isinstance(r.get('title'), str)
           and r['title'] and isinstance(r.get('id'), str) and re.fullmatch(identifier, r['id'])}
    fields = ('currentTheme', 'icons', 'statusbar', 'shade')
    if len(ids) != 11 or not all(isinstance(app.get(k), str) and app[k] in ids for k in fields):
        raise ValueError('Unknown or incomplete active theme')
    if app['wallpaper'] is not None and not isinstance(app['wallpaper'], str):
        raise ValueError('Unexpected mock wallpaper')


def check_mobilegym_snapshot(plan, data):
    ref = plan['ref']
    if data.get('active') != ref or not isinstance(data.get('app'), dict):
        raise ValueError('Wrong app or state for ' + plan.get('id', ref))
    if data.get('installed') != [ref]:
        raise ValueError('Expected one installed app in the WebView')
    if ref == 'theme_store':
        return check_theme_snapshot(data)
    # Some shared UI components initialize a backing store without registering
    # another launchable app. Only the requested app's data leaves the WebView.
    required = {'didi': ['map'], 'weather': ['settings']}.get(ref, [])
    if plan.get('gym_family') == 'foldmobilegym':
        # Fold's calculator has its own store. App Store is a view over
        # package data. Its SMS editor imports the contacts picker.
        if ref == 'sms':
            required = ['contacts']
        expected = [] if ref == 'appstore' else [ref, *required]
    else:
        expected = [] if ref == 'calculator' else [ref, *required]
    registered = data.get('registered')
    if (not isinstance(registered, list) or not all(isinstance(k, str) for k in registered)
            or sorted(registered) != sorted(expected) or (not expected and data['app'])):
        raise ValueError('Unexpected state registry for ' + plan.get('id', ref) + ': ' + str(registered)[:180])


def digi_uri(device, plan, action, session):
    uri = f"{plan['scheme']}://sbx/event?action={action}&sessionId={session}"
    device.start('-a', 'android.intent.action.VIEW', '-d', uri, plan['package'])


def digi_restore(device, plan, files):
    folder = '/sdcard/Android/data/' + plan['package'] + '/files/sessions/default/'
    device.shell('mkdir', '-p', folder)
    for name in ('default.db', 'rootstore.json'):
        device.adb('push', files[name], folder + name)
    digi_uri(device, plan, 'set', 'default')
    time.sleep(3)


def table_projection(db, request, tables):
    """Explicit mock-table fields only. No user-provided SQL expressions or joins."""
    if not re.fullmatch(r'rows:[A-Za-z_]\w*:[A-Za-z_]\w*(?:,[A-Za-z_]\w*){0,31}', request, re.ASCII):
        raise ValueError('Use rows:table:column1,column2')
    _, table, fields = request.split(':')
    columns = fields.split(',')
    if table not in tables or table.lower().startswith('sqlite_'):
        raise ValueError('Unknown mock data table: ' + table)
    known = {row[1] for row in db.execute(f'PRAGMA table_info("{table}")')}
    if set(columns) - known or len(columns) != len(set(columns)):
        raise ValueError('Unknown or repeated column in ' + request)
    names = ', '.join('"' + c + '"' for c in columns)
    rows = []
    total = 0
    for row in db.execute(f'SELECT {names} FROM "{table}" ORDER BY {names} LIMIT 5001'):
        if any(isinstance(value, bytes) for value in row):
            raise ValueError('Select scalar fields only')
        entry = dict(zip(columns, row))
        total += len(json.dumps(entry, allow_nan=False))
        if len(rows) >= 5000 or total > (2 << 20):
            raise ValueError('Mock observation is too large. Select fewer fields.')
        rows.append(entry)
    return rows


def database_summary(path, music=False, observe=()):
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError('Invalid SQLite snapshot')
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        if not tables:
            raise ValueError('No tables in snapshot')
        result = {'tables': tables}
        for request in observe:
            result[request] = table_projection(db, request, tables)
        if music:
            result['playlists'] = [
                {'id': row[0], 'user_id': row[1], 'name': row[2]}
                for row in db.execute('SELECT id, user_id, name FROM playlists ORDER BY id')
            ]
        return result


def digi_export(device, plan, directory, stage):
    package = plan['package']
    root = '/sdcard/Android/data/' + package + '/files'
    nonce = 'mtb' + secrets.token_hex(6)
    digi_uri(device, plan, 'get', nonce)

    def read():
        meta = maybe_json(device.adb('exec-out', 'cat', root + '/app_state.json', check=False))
        report = (meta or {}).get('sessionReport') or {}
        if report.get('sessionId') == nonce:
            if report.get('operation') != 'backup' or report.get('statusCode') != 'success':
                raise RuntimeError('DigiWorld did not complete the export')
            return report
        return None

    wait_for(read, 15, 'the current DigiWorld backup')
    local = directory / (package + '-' + stage + '.db')
    device.adb('pull', f'{root}/sessions/{nonce}/{nonce}.db', local)
    summary = database_summary(local, plan['id'] == 'digiworld/music', plan.get('observe', ()))
    return dict(summary, database=local.name, sha256=digest(local))


def phone_export(device, plan, directory, stage):
    """Read a stable rollback-mode snapshot from a locally compiled research app."""
    pkg, name = plan['package'], plan['database']
    if (not re.fullmatch(r'com\.phoneuse\.m[a-z0-9_]+', pkg)
            or not re.fullmatch(r'[a-z0-9_]+\.db', name)):
        raise ValueError('Invalid research database')
    path = 'databases/' + name

    def read():
        files = device.shell('run-as', pkg, 'ls', '-1', 'databases').splitlines()
        if name not in files:
            return None
        if name + '-wal' in files or name + '-shm' in files:
            raise ValueError('Cannot capture a WAL database from the research app')
        if name + '-journal' in files:
            header = device.adb('exec-out', 'run-as', pkg, 'head', '-c', '8', path + '-journal', check=False)
            if header.strip(b'\0'):
                return None
        data = device.adb('exec-out', 'run-as', pkg, 'cat', path)
        if not data.startswith(b'SQLite format 3\0') or len(data) < 100:
            return None
        if len(data) > 32 << 20 or data[18:20] != b'\x01\x01':
            raise ValueError('Expected a small rollback-mode research database')
        return data

    previous = None

    def stable():
        nonlocal previous
        current = read()
        match = previous == current and current is not None
        previous = current
        return current if match else None

    content = wait_for(stable, 14, 'a stable SQLite snapshot from ' + pkg)
    local = directory / (pkg + '-' + stage + '.db')
    atomic_bytes(local, content)
    result = database_summary(local, observe=plan.get('observe', ()))
    return dict(result, database=local.name, sha256=digest(local))


def read_appsim(device, plan):
    result = {}
    for file in plan.get('observe', []):
        if not re.fullmatch(r'files/[a-zA-Z0-9_/-]+\.json', file):
            raise ValueError('Only app-local mock JSON snapshots are supported')
        value = json.loads(device.adb('exec-out', 'run-as', plan['package'], 'cat', file))
        if not isinstance(value, (list, dict)):
            raise ValueError('Expected an AppSim JSON object or array in ' + file)
        result[file] = value
    return result


def visible_nodes(raw, package):
    """Project the current test app's accessibility tree without returning the device dump."""
    end = b'</hierarchy>'
    if (len(raw) > 4 << 20 or raw.count(end) != 1 or b'<!' in raw or
            not raw.startswith((b'<?xml ', b'<hierarchy'))):
        raise ValueError('Missing or malformed Android accessibility dump')
    try:
        root = ElementTree.fromstring(raw.split(end)[0] + end)
    except ElementTree.ParseError as exc:
        raise ValueError('Invalid Android accessibility XML') from exc
    if root.tag != 'hierarchy' or not len(root) or any(n.get('package') != package for n in root):
        raise ValueError('Accessibility window is not the selected app')
    result = []

    def visit(element, parent):
        if (element.tag != 'node' or element.get('package') != package or
                element.get('password') != 'false'):
            return
        if len(result) >= 2048:
            raise ValueError('Accessibility tree is too large')
        position = len(result)
        result.append(dict(parent=parent, id=element.get('resource-id', ''),
                           text=element.get('text', ''), description=element.get('content-desc', ''),
                           selected=element.get('selected') == 'true', checked=element.get('checked') == 'true'))
        for child in element:
            visit(child, position)

    for node in root:
        visit(node, None)
    if not result:
        raise ValueError('No readable nodes from the test app')
    return result


def read_visible(device, plan):
    package = plan['package']

    def check_focus():
        lines = [line for line in device.shell('dumpsys', 'window').splitlines() if 'mCurrentFocus=' in line]
        if len(lines) != 1 or not re.search(r'\s' + re.escape(package) + '/', lines[0]):
            raise ValueError('The UI observation requires the selected app in the foreground')

    check_focus()
    # The PTY is required for /dev/tty. Do not leave a dump on shared storage.
    raw = device.adb('shell', '-tt', 'uiautomator', 'dump', '/dev/tty')
    check_focus()
    return {'ui:visible': visible_nodes(raw, package)}


def snapshot(device, plan, directory, stage, initial=None):
    driver = plan['driver']
    if driver == 'mw_mail':  # mw_mail
        from .mw_mail import mw_mail_snapshot
        return mw_mail_snapshot(device, plan, stage)  # mw_mail
    if is_gma_driver(driver):  # gma
        from .gma_android import gma_live_state
        return gma_live_state(device, directory, plan)  # gma
    if driver == 'taodian':  # taodian
        return web_read(device, plan, cold_start=stage == 'initial')  # taodian
    if driver == 'local_web':  # local-web
        return web_read(device, plan, cold_start=stage == 'initial')  # local-web
    if driver in ('maigym', 'mobilegym', 'scale_web'):
        return web_read(device, plan, initial, cold_start=stage == 'initial')
    if driver == 'digiworld' and (plan.get('restore') or plan.get('observe')):
        return digi_export(device, plan, directory, stage)
    if driver == 'phoneworld':
        return phone_export(device, plan, directory, stage)
    if driver == 'native' and plan.get('observe') == ['ui:visible']:
        return read_visible(device, plan)
    if driver == 'appsim':
        return read_appsim(device, plan)
    return {}
