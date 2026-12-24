import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from mtb.runtime.android import Device
from mtb.runtime.assets import get_asset
from mtb.runtime.probes import database_summary, snapshot, table_projection
from mtb.runtime.rules import added_ball, correct_note, one_playlist, searched


class DeviceGuardTest(unittest.TestCase):
    def test_explicit_device(self):
        with patch.object(Device, 'adb') as adb:
            for serial in ('', None, 'a;id', '-s 1'):
                with self.assertRaises(ValueError):
                    Device(serial)
            adb.assert_not_called()
        with patch.object(Device, 'adb', return_value=b'device'):
            with self.assertRaisesRegex(ValueError, '--test-device'):
                Device('fake-physical')

    def test_webview_cold_start_keeps_nonce_and_capture_timeout(self):
        plan = dict(id='mock/app', driver='scale_web', package='test.app', ref='app',
                    observe=['state:key'], queries=['state:key'])
        device, clock = Mock(), [100.0]

        def advance(delay):
            clock[0] += delay

        def respond(*args, **kwargs):
            fields = device.shell.call_args.args
            request = fields[fields.index('request') + 1] if clock[0] >= 115 else 'stale'
            value = dict(app={'state:key': 1}, pageStart=1, ref='app')
            return json.dumps(dict(request=request, epoch='test', value=value)).encode()

        device.adb.side_effect = respond
        with patch('time.monotonic', side_effect=lambda: clock[0]), patch('time.sleep', side_effect=advance):
            self.assertEqual(snapshot(device, plan, None, 'initial')['app'], {'state:key': 1})
            self.assertGreaterEqual(clock[0], 115)
            self.assertTrue(all(call.args[:2] == ('am', 'broadcast') for call in device.shell.call_args_list))
            self.assertEqual(len({call.args[call.args.index('request') + 1]
                                  for call in device.shell.call_args_list}), 1)
            clock[0] = 100.0
            with self.assertRaisesRegex(RuntimeError, 'fresh WebView'):
                snapshot(device, plan, None, 'current')
            self.assertEqual(clock[0], 112)

    def test_preflight_must_complete_before_mutation(self):
        packages = {'one': {'sha256': 'a'}, 'two': {'sha256': 'b'}}
        device = Mock()
        device.installed_digest.side_effect = [None, 'other']
        with self.assertRaisesRegex(RuntimeError, 'different hash'):
            Device.provision(device, packages, True)
        device.adb.assert_not_called()
        device.shell.assert_not_called()
        device.installed_digest.side_effect = [None, 'b']
        with self.assertRaisesRegex(RuntimeError, '--reset'):
            Device.provision(device, packages, False)
        device.adb.assert_not_called()
        device.shell.assert_not_called()

    def test_marker_and_package_mismatch(self):
        mock = Mock()
        mock.shell.return_value = 'new'
        record = {'run': 'old', 'packages': {'test.app': 'hash'}}
        with self.assertRaisesRegex(RuntimeError, 'no longer'):
            Device.verify_run(mock, record)
        mock.shell.return_value = 'old'
        mock.installed_digest.return_value = 'other'
        with self.assertRaisesRegex(RuntimeError, 'changed'):
            Device.verify_run(mock, record)

    def test_no_raw_shell(self):
        mock = Mock()
        for action, args in [('tap', ['1', '2; whoami']), ('text', ['&']), ('swipe', ['4']), ('shell', [])]:
            with self.assertRaises(ValueError):
                Device.input(mock, action, args)
        mock.shell.assert_not_called()
        Device.input(mock, 'text', ['sample task'])
        mock.shell.assert_called_once_with('input', 'text', 'sample%stask')

    def test_cache_integrity_and_offline(self):
        blob = b'local data'
        info = {'url': 'https://invalid.test/asset', 'sha256': hashlib.sha256(blob).hexdigest(), 'size': len(blob)}
        with TemporaryDirectory() as tmp, patch('mtb.runtime.assets.urlopen') as fetch:
            folder = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                get_asset(info, folder, offline=True)
            local = folder / 'input'
            local.write_bytes(blob)
            self.assertEqual(get_asset(info, folder, local=local), local.resolve())
            target = folder / 'blobs' / info['sha256']
            target.parent.mkdir()
            target.write_bytes(blob[:-1] + b'?')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                get_asset(info, folder)
            target.write_bytes(blob)
            self.assertEqual(get_asset(info, folder, offline=True), target)
            fetch.assert_not_called()


class ObservationsTest(unittest.TestCase):
    def test_sqlite_projection(self):
        query = 'rows:playlists:id,name'
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / 'music test.db'
            conn = sqlite3.connect(db)
            with conn:
                conn.execute('CREATE TABLE playlists(id INTEGER PRIMARY KEY,user_id INTEGER,name TEXT,extra TEXT)')
                conn.execute("INSERT INTO playlists VALUES(2,1,'Work','ignore')")
                conn.execute("INSERT INTO playlists VALUES(1,1,'Long Walk','private')")
                for bad in ['rows:playlists:id,id', 'rows:playlists:id,missing', 'rows:playlists:id;drop',
                            'rows:albums:name', 'rows:playlists:*', 'rows:sqlite_master:name']:
                    with self.assertRaises(ValueError):
                        table_projection(conn, bad, ['playlists'])
            conn.close()
            result = database_summary(db, True, [query])
            self.assertEqual(result['tables'], ['playlists'])
            self.assertEqual(result[query], [{'id': 1, 'name': 'Long Walk'}, {'id': 2, 'name': 'Work'}])
            self.assertNotIn('private', json.dumps(result))

    def test_scale_projection_and_invalid_response(self):
        package = 'org.mtb.scale.s_test'
        plan = dict(id='scalewob/test', driver='scale_web', package=package, ref='test',
                    observe=['local:cart', 'state:orders'], queries=['state:orders', 'state:debug', 'local:cart'])
        device = Mock()
        data = {'local:cart': [1], 'state:orders': []}
        value = dict(ref='test', pageStart=100, app=data)

        def read(response):
            def reply(*args, **kwargs):
                fields = device.shell.call_args.args
                self.assertEqual(fields[fields.index('-p') + 1], package)
                self.assertEqual(fields[fields.index('fields') + 1], '[2,0]')
                self.assertEqual(args, ('exec-out', 'run-as', package, 'cat', 'files/state.json'))
                return json.dumps(dict(request=fields[fields.index('request') + 1], **response)).encode()
            device.adb.side_effect = reply
            return snapshot(device, plan, None, 'current')

        self.assertEqual(read(dict(epoch='one', value=value)), dict(value, epoch='one'))
        for invalid in [dict(value=value), dict(epoch='one', value=dict(error='unavailable')),
                        dict(epoch='one', value=dict(value, app={'state:orders': []})),
                        dict(epoch='one', value=dict(value, app={**data, 'state:debug': True})),
                        dict(epoch='one', value=dict(value, ref='other'))]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                read(invalid)


class PredicateTest(unittest.TestCase):
    def test_cart(self):
        path = 'files/cart_data.json'
        start = {path: [{'productId': 'original', 'quantity': 2}]}
        for n in (1, 2):
            end = {path: start[path] + [{'productId': 'prod_012', 'quantity': n}]}
            self.assertEqual(added_ball(start, end), n == 1)
        with self.assertRaises(ValueError):
            added_ball(end, end)
        with self.assertRaises(ValueError):
            added_ball(start, {path: [{'productId': 'prod_012', 'quantity': True}]})

    def test_playlist(self):
        source = [{'id': 4, 'user_id': 1, 'name': 'Walk'}]
        old = {'playlists': source}
        good = {'playlists': source + [{'id': 5, 'user_id': 1, 'name': 'Work'}]}
        self.assertTrue(one_playlist(old, good, 'Work'))
        self.assertFalse(one_playlist(old, good, 'Wrong'))
        self.assertFalse(one_playlist(old, {'playlists': good['playlists'][1:]}, 'Work'))
        with self.assertRaises(ValueError):
            one_playlist(old, good, 'Walk')

    def test_bill_search(self):
        def bill(*rows):
            return {'app': {'billSearchHistory': list(rows)}}
        self.assertTrue(searched(bill(), bill('target'), 'target'))
        self.assertFalse(searched(bill(), bill('other', 'target'), 'target'))
        with self.assertRaises(ValueError):
            searched(bill('target'), bill('target'), 'target')

    def test_chat_requires_a_unique_correct_delta(self):
        def chat(items, *, user='me', signed_in=True, contact=2, chat_id=20, other=()):
            return {'app': {'state:isLoggedIn': signed_in, 'state:currentUser': {'id': user},
                            'state:contacts': [{'id': contact, 'name': '文件传输助手'}],
                            'state:chats': [{'id': chat_id, 'contactId': contact, 'messages': items},
                                            {'id': 30, 'contactId': 3, 'messages': list(other)}]}}

        msg = dict(id=1, type='text', sender='me', text='Sony WH-1000XM5 399.99 USD')
        old = dict(msg, id=100, text='old message')
        self.assertTrue(correct_note(chat([]), chat([msg])))
        self.assertTrue(correct_note(chat([old]), chat([old, msg])))
        self.assertFalse(correct_note(chat([msg]), chat([msg])))
        self.assertFalse(correct_note(chat([]), chat([msg, dict(msg, id=2)])))
        self.assertFalse(correct_note(chat([]), chat([dict(msg, sender='them')])))
        self.assertFalse(correct_note(chat([]), chat([dict(msg, text=msg['text'] + ' only')])))
        self.assertFalse(correct_note(chat([]), chat([dict(msg, type='image')])))
        self.assertFalse(correct_note(chat([]), chat([], other=[msg])))
        self.assertFalse(correct_note(chat([]), chat([msg], other=[old])))
        self.assertFalse(correct_note(chat([old]), chat([msg])))
        self.assertFalse(correct_note(chat([old]), chat([old, dict(msg, id=old['id'])])))
        self.assertFalse(correct_note(chat([]), chat([msg], chat_id=21)))
        for invalid in (chat([msg], user='other'), chat([msg], signed_in=False), chat([msg], contact=99)):
            with self.assertRaises(ValueError):
                correct_note(chat([]), invalid)
