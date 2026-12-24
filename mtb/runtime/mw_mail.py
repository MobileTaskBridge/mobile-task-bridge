"""MobileWorld's pinned mail_fork APK. The input is static and the outbox holds one message."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time


_MW_MAIL_ROOT = '/sdcard/Android/data/com.gmailclone/files'


def _mw_mail_plan(plan):
    if (plan.get('id'), plan.get('driver'), plan.get('package')) != (
            'mobileworld/mail', 'mw_mail', 'com.gmailclone'):
        raise ValueError('Unexpected MobileWorld mail plan')


def _mw_mail_default():
    # Only synthetic inbox data. The APK loads state.json once on process startup.
    return {
        'username': 'Mock Owner', 'activeTab': 'Mail', 'sentEmails': [],
        'mails': [
            {'headers': {'subject': 'Bridge check', 'date': 'May 4', 'sender': 'case@example.invalid',
                         'to': 'owner@example.invalid', 'senderLogo': '', 'from': 'Case Lab'},
             'body': 'The test code is PINE731.', 'status': 'unread'},
            {'headers': {'subject': 'Older notice', 'date': 'May 2', 'sender': 'old@example.invalid',
                         'to': 'owner@example.invalid', 'senderLogo': '', 'from': 'Other Lab'},
             'body': 'The old code was OAK123.', 'status': 'read'},
        ],
    }


def _mw_mail_inbox(app):
    if (not isinstance(app, dict) or app.keys() != {'username', 'activeTab', 'sentEmails', 'mails'}
            or not isinstance(app['username'], str) or not app['username'].strip()
            or app['activeTab'] != 'Mail' or app['sentEmails'] != [] or not isinstance(app['mails'], list)):
        raise ValueError('Invalid MobileWorld inbox')
    for row in app['mails']:
        if (not isinstance(row, dict) or row.keys() != {'headers', 'body', 'status'}
                or not isinstance(row['body'], str) or row['status'] not in ('read', 'unread')):
            raise ValueError('Use plain-text messages with headers, body and read/unread status')
        headers = row['headers']
        if (not isinstance(headers, dict)
                or headers.keys() != {'subject', 'date', 'sender', 'to', 'senderLogo', 'from'}
                or headers['senderLogo'] != '' or any(not isinstance(v, str) for v in headers.values())
                or not all(headers[key].strip() for key in ('date', 'sender', 'to', 'from'))):
            raise ValueError('Use synthetic MobileWorld headers with an empty senderLogo')
    if len(json.dumps(app, ensure_ascii=True)) > 196608:
        raise ValueError('MobileWorld inbox exceeds 192 KiB of ASCII JSON')


def _mw_mail_sent(message):
    if (not isinstance(message, dict) or message.keys() != {'to', 'subject', 'body', 'attachments'}
            or not all(isinstance(message[key], str) for key in ('to', 'subject', 'body'))
            or not message['to'] or not isinstance(message['attachments'], list)
            or any(not isinstance(name, str) for name in message['attachments'])):
        raise ValueError('Invalid last outgoing message for MobileWorld mail')


def _mw_mail_files(device):
    # A failed directory listing must not be treated as an empty outbox.
    files = set(device.shell('ls', '-1', _MW_MAIL_ROOT).splitlines())
    if 'sentEmailHistory.json' in files:
        raise ValueError('Unexpected sent history in MobileWorld mail. Use a clean setup.')
    return files


def _mw_mail_read(device, filename):
    raw = device.adb('exec-out', 'cat', _MW_MAIL_ROOT + '/' + filename)
    if not raw or len(raw) > 1048576:
        raise ValueError('Missing, empty or oversized mail evidence')
    return json.loads(raw.decode('utf-8'))


def mw_mail_write(device, plan, fields=None):
    """After provisioning, before first launch. Never create the client's output as shell."""
    _mw_mail_plan(plan)
    state = _mw_mail_default()
    if fields is not None:
        if not isinstance(fields, dict) or not fields or fields.keys() - {'mails', 'username'}:
            raise ValueError('Supply a synthetic mails list and/or username only')
        state.update(fields)
    _mw_mail_inbox(state)
    device.shell('am', 'force-stop', plan['package'])
    device.shell('mkdir', '-p', _MW_MAIL_ROOT)
    files = _mw_mail_files(device)
    if 'sentEmail.json' in files or (fields is None and 'state.json' in files):
        raise ValueError('Unexpected existing MobileWorld mail data after provisioning')
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / 'state.json'
        src.write_text(json.dumps(state), encoding='utf-8')
        device.adb('push', src, _MW_MAIL_ROOT + '/state.json')
    if _mw_mail_read(device, 'state.json') != state:
        raise ValueError('MobileWorld inbox write did not persist')


def mw_mail_seed(device, plan, fields, written):
    if written is not None or not isinstance(fields, dict):
        raise ValueError('Use one MobileWorld inbox write')
    mw_mail_write(device, plan, fields)
    device.launch(plan)
    time.sleep(2.2)
    return {'app': fields}


def mw_mail_snapshot(device, plan, stage):
    _mw_mail_plan(plan)
    files = _mw_mail_files(device)
    if 'state.json' not in files:
        raise ValueError('MobileWorld inbox is missing or inaccessible')
    app = _mw_mail_read(device, 'state.json')
    _mw_mail_inbox(app)
    sent = None
    if 'sentEmail.json' in files:
        if stage == 'initial':
            raise ValueError('Unexpected pre-existing MobileWorld outgoing message')
        raw = _mw_mail_read(device, 'sentEmail.json')
        if (not isinstance(raw, dict) or not isinstance(raw.get('id'), str)
                or not raw['id'].isdecimal() or not isinstance(raw.get('attachments'), list)
                or any(not isinstance(a, dict) for a in raw['attachments'])):
            raise ValueError('Invalid MobileWorld outgoing file')
        # Discard the APK's hardcoded sender, timestamps and local attachment URIs.
        sent = {k: raw.get(k) for k in ('to', 'subject', 'body')}
        sent['attachments'] = [a.get('name') for a in raw['attachments']]
        _mw_mail_sent(sent)
    return {'app': app, 'last_sent': sent}


def mw_mail_check(plan, before, after):
    """Same evidence checks for live and replay. The app never writes back inbox changes."""
    _mw_mail_plan(plan)
    for state in (before, after):
        if not isinstance(state, dict) or not {'app', 'last_sent'} <= state.keys():
            raise ValueError('Incomplete MobileWorld mail evidence')
        _mw_mail_inbox(state['app'])
    if before['last_sent'] is not None or before['app'] != after['app']:
        raise ValueError('Stale output or different MobileWorld inbox')
    if not plan.get('initializer') and before['app'] != _mw_mail_default():
        raise ValueError('Unexpected MobileWorld inbox for this version')
    if after['last_sent'] is not None:
        _mw_mail_sent(after['last_sent'])
