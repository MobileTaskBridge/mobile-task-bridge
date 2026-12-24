"""Exercise Android session ownership without running Docker or ADB."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from mtb.runtime import gma_android as gma


class MeituanSessionTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.device = Mock()
        self.args = SimpleNamespace(cache=self.root, reset=True)
        self.port = b'UsbFfs tcp:8050 tcp:42910\n'

    def test_reset_cannot_replace_foreign_reverse(self):
        self.device.adb.return_value = self.port
        with patch.object(gma, 'meituan_preflight'), patch.object(gma, 'meituan_port', return_value=42911):
            with self.assertRaisesRegex(ValueError, 'already forwarded'):
                gma.gma_connect(self.device, self.args, self.root, 'epoch')
            gma._gma_detach(self.device, 42911)
        self.assertEqual(self.device.adb.call_args_list, [call('reverse', '--list')] * 2)

    def test_only_current_forward_can_read_server_state(self):
        self.device.adb.side_effect = [self.port, b'', self.port]
        with patch.object(gma, 'meituan_port', side_effect=[42911, 42910, 42910]), \
                patch.object(gma, 'meituan_state', return_value={'ok': True}) as read:
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, 'disconnected'):
                    gma.gma_live_state(self.device, self.root)
            read.assert_not_called()
            self.assertEqual(gma.gma_live_state(self.device, self.root), {'ok': True})
            read.assert_called_once_with(self.root)

    def test_cleanup_on_abort_respects_changed_forward(self):
        def abort(args, identifier, spec, templates):
            gma.gma_connect(self.device, args, self.root, identifier)
            raise RuntimeError('login timeout')

        for foreign in (False, True):
            with self.subTest(foreign=foreign), patch.object(gma, 'meituan_preflight'), \
                    patch.object(gma, 'meituan_port', return_value=None), \
                    patch.object(gma, 'start_meituan', return_value=42910), patch.object(gma, 'stop_meituan') as stop:
                self.device.reset_mock()
                final = self.port.replace(b'42910', b'42911') if foreign else self.port
                self.device.adb.side_effect = [b'', b'', self.port, final, b'']
                with self.assertRaisesRegex(RuntimeError, 'login timeout'):
                    gma.gma_backend_init(abort, self.args, 'epoch', {}, {}, self.root)
                stop.assert_called_once_with(self.root, 'epoch')
                calls = self.device.adb.call_args_list
                self.assertIn(call('reverse', '--no-rebind', 'tcp:8050', 'tcp:42910'), calls)
                self.assertEqual(call('reverse', '--remove', 'tcp:8050') in calls, not foreign)
                self.assertFalse(hasattr(self.args, '_gma_cleanup'))

    def test_replay_rejects_stale_epochs_and_duplicate_or_invalid_quantities(self):
        before = dict(epoch='a' * 32, user_id=9901, restaurants=70, categories=104, foods=229,
                      orders=0, cart=[])
        item = dict(restaurant_id=36, sku_id=1824, num=1, price=19.9, name='Fries', user_id=9901)
        after = dict(before, cart=[item])
        gma.gma_pair(before, after)
        for change in (dict(epoch='b' * 32), dict(user_id=9999), dict(cart=[item, item]),
                       dict(cart=[dict(item, num=True)]), dict(cart=[dict(item, num=-1)])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                gma.gma_pair(before, dict(after, **change))
