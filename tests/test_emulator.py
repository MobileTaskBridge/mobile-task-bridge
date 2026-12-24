import argparse
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from mtb import emulator


class DisposableAvdTest(unittest.TestCase):
    def setUp(self):
        parser = argparse.ArgumentParser()
        emulator.configure(parser)
        self.args = parser.parse_args(['--port', '5596', '--headless', '--disk-mb', '6144'])
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        sdk = Path(temp.name)
        binary = sdk / 'emulator' / ('emulator.exe' if os.name == 'nt' else 'emulator')
        image = sdk / 'system-images' / 'android-33' / 'google_apis' / self.args.abi / 'system.img'
        for file in (binary, image):
            file.parent.mkdir(parents=True)
            file.touch()
        self.commands = []
        self.actual_name = 'MTB_1234567890'
        self.proc = Mock()
        self.proc.poll.return_value = None
        self.proc.wait.return_value = 0
        for mocked in (patch.object(emulator, 'sdk_root', return_value=sdk),
                       patch.object(emulator, 'adb_path', return_value='adb'),
                       patch.object(emulator, 'choose_port', return_value=5596),
                       patch.object(emulator.secrets, 'token_hex', return_value='1234567890'),
                       patch.object(emulator.subprocess, 'Popen', return_value=self.proc),
                       patch.object(emulator, 'run_command', side_effect=self.run_command)):
            mocked.start()
            self.addCleanup(mocked.stop)

    def run_command(self, argv, **kwargs):
        self.commands.append(argv)
        if argv == ['adb', 'devices']:
            return b'List of devices attached\n'
        self.assertEqual(argv[:3], ['adb', '-s', 'emulator-5596'])
        if argv[3:] == ['emu', 'avd', 'name']:
            return self.actual_name.encode() + b'\nOK\n'
        return {'sys.boot_completed': b'1',
                'settings get global airplane_mode_on': b'1',
                'settings get global wifi_on': b'0',
                'settings get secure immersive_mode_confirmations': b'confirmed'}.get(argv[-1], b'')

    def test_tutorial_only_on_our_new_avd(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(emulator.start(self.args), 0)
        self.assertIn('Ready', output.getvalue())
        commands = [c[-1] for c in self.commands]
        self.assertLess(commands.index('name'), commands.index('settings put secure immersive_mode_confirmations confirmed'))
        self.proc.terminate.assert_called_once()

    def test_wrong_avd_is_never_configured(self):
        self.actual_name = 'unrelated'
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, 'identity mismatch'):
            emulator.start(self.args)
        self.assertFalse(any('settings' in c[-1] for c in self.commands))
        self.proc.terminate.assert_called_once()
