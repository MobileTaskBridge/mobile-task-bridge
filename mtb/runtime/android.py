"""Explicit-device Android transport and per-package run markers."""
import hashlib
import os
from pathlib import Path
import re
import shlex
import shutil
from tempfile import TemporaryDirectory
import time

from .assets import adb_path, digest, note, run_command


class Device:
    def __init__(self, serial, test_device=False, read_only=False):
        if not serial or not re.fullmatch(r'[a-zA-Z0-9.:_-]{1,127}', serial):
            raise ValueError('Specify --serial or ANDROID_SERIAL, even with only one connected device.')
        self.serial = serial
        if self.adb('get-state').strip() != b'device':
            raise ValueError('Device must be online and authorized for adb')
        if not read_only and not test_device:
            if not re.fullmatch(r'emulator-\d+', serial) or self.shell('getprop', 'ro.kernel.qemu') != '1':
                raise ValueError('For a dedicated physical test device, use --test-device explicitly.')
        if self.shell('am', 'get-current-user') != '0':
            raise ValueError('This adapter supports Android user 0 only. No user profiles were changed.')
        self.sdk = int(self.shell('getprop', 'ro.build.version.sdk'))

    def adb(self, *args, check=True, timeout=40):
        return run_command([adb_path(), '-s', self.serial, *args],
                           check=check, timeout=timeout)

    def shell(self, *args, check=True, timeout=40):
        command = shlex.join([str(x) for x in args])
        return self.adb('shell', command, check=check, timeout=timeout).decode('utf-8', 'replace').strip()

    def installed_digest(self, pkg):
        result = self.shell('pm', 'path', '--user', '0', pkg, check=False)
        if not result:
            return None
        paths = [s.removeprefix('package:') for s in result.splitlines() if s.startswith('package:')]
        if len(paths) != 1 or not paths[0].startswith('/data/app/'):
            raise RuntimeError(f'Expected a single test APK for {pkg}, found {result[:200]!r}')
        return self.shell('sha256sum', paths[0]).split()[0]

    def provision(self, packages, reset):
        # Validate *all* existing packages and reset permissions before any mutation.
        installed = {}
        for pkg, item in packages.items():
            old = self.installed_digest(pkg)
            if old and old != item['sha256']:
                raise RuntimeError(f'{pkg} is installed with a different hash. Use a clean AVD. Nothing overwritten.')
            if old and not reset:
                raise RuntimeError(f'{pkg} exists. Re-run with --reset to clear the listed test packages.')
            if old and item.get('native'):
                stamp = self.shell('cat', self.marker_path(pkg), check=False)
                if not re.fullmatch(r'[a-f0-9]{32}', stamp):
                    raise RuntimeError(f'Refusing to clear an unmarked native install of {pkg}. Use a fresh test AVD.')
            installed[pkg] = bool(old)
        for pkg, item in packages.items():
            if installed[pkg]:
                continue
            note('Installing ' + pkg)
            with TemporaryDirectory() as stage:
                apk = Path(stage) / 'mock.apk'
                try:
                    os.link(item['path'], apk)
                except OSError:
                    shutil.copyfile(item['path'], apk)
                if digest(apk) != item['sha256']:
                    raise ValueError(f'Input changed for {pkg}')
                response = self.adb('install', '--user', '0', '--no-incremental', apk, timeout=240)
                if b'Success' not in response or self.installed_digest(pkg) != item['sha256']:
                    raise RuntimeError('Installation check failed for ' + pkg)
        for pkg, present in installed.items():
            if present:
                note('Resetting test package ' + pkg)
                if self.shell('pm', 'clear', '--user', '0', pkg) != 'Success':
                    raise RuntimeError('Could not reset ' + pkg)

    @staticmethod
    def marker_path(pkg):
        key = hashlib.sha256(pkg.encode()).hexdigest()[:24]
        return '/data/local/tmp/mtb-' + key + '.run'

    def mark(self, pkg, nonce):
        if not re.fullmatch('[a-f0-9]{32}', nonce):
            raise ValueError('Malformed run identifier')
        self.adb('shell', f'echo {nonce} > {self.marker_path(pkg)}')

    def verify_run(self, record, check_apk=True):
        for pkg, fingerprint in record['packages'].items():
            if self.shell('cat', self.marker_path(pkg), check=False) != record['run']:
                raise RuntimeError(f'{pkg} no longer belongs to this run. Initialize again.')
            if check_apk and self.installed_digest(pkg) != fingerprint:
                raise RuntimeError(f'{pkg} changed or was removed after initialization.')

    def component(self, plan):
        pkg = plan['package']
        if plan.get('activity'):
            return pkg + '/' + plan['activity']
        lines = self.shell('cmd', 'package', 'resolve-activity', '--brief', '--user', '0',
                           '-a', 'android.intent.action.MAIN', '-c', 'android.intent.category.LAUNCHER', pkg)
        found = [s for s in lines.splitlines() if s.startswith(pkg + '/')]
        if len(found) != 1:
            raise RuntimeError(f'Cannot resolve launcher activity for {pkg}')
        return found[0]

    def start(self, *args):
        output = self.shell('am', 'start', '-W', '--user', '0', *args)
        if 'Status: ok' not in output or 'Error:' in output:
            raise RuntimeError('Android launch failed: ' + output[:350])

    def launch(self, plan, *extras):
        target = self.component(plan)
        if not plan.get('wait_for_focus'):
            self.start('-n', target, *extras)
            return
        # Some native launchers redirect before the first activity can finish drawing.
        # Do not treat just dispatching the request as a successful launch.
        output = self.shell('am', 'start', '--user', '0', '-n', target, *extras)
        if 'Starting: Intent' not in output or 'Error:' in output:
            raise RuntimeError('Android launch failed: ' + output[:350])
        package = re.escape(plan['package'])

        def focused():
            lines = self.shell('dumpsys', 'window').splitlines()
            if any('mCurrentFocus=' in line and re.search(r'\s' + package + '/', line) for line in lines):
                return True
            return None

        wait_for(focused, 14, 'the foreground app ' + plan['id'])

    def screenshot(self, target):
        data = self.adb('exec-out', 'screencap', '-p')
        if not data.startswith(b'\x89PNG'):
            raise RuntimeError('Android did not return a screenshot')
        with Path(target).open('xb') as f:
            f.write(data)

    def input(self, action, args):
        if action in ('tap', 'swipe'):
            count = (2,) if action == 'tap' else (4, 5)
            if len(args) not in count or not all(str(v).isdigit() for v in args):
                raise ValueError('Expected tap X Y or swipe X1 Y1 X2 Y2 [MS]')
        elif action == 'text':
            if len(args) != 1 or not re.fullmatch(r'[a-zA-Z0-9 .,!?@_+\-]{1,160}', args[0]):
                raise ValueError('Use the Android keyboard for non-ASCII or longer text.')
            args = [args[0].replace(' ', '%s')]
        elif action in ('home', 'back', 'enter') and not args:
            action, args = 'keyevent', ['KEYCODE_' + action.upper()]
        else:
            raise ValueError('Unsupported input command')
        self.shell('input', action, *args)


def wait_for(read, timeout, label, delay=.25):
    end = time.monotonic() + timeout
    while True:
        value = read()
        if value is not None:
            return value
        if time.monotonic() >= end:
            raise RuntimeError(f'Timeout waiting for {label}. Check the app, process and run ID.')
        time.sleep(delay)
