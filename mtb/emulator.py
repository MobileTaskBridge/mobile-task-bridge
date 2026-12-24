"""Start a disposable, network-disabled test AVD without changing existing AVDs."""
import os
from pathlib import Path
import platform
import secrets
import shutil
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir
import time

from .runtime.assets import adb_path, run_command, sdk_root


def configure(parser):
    parser.add_argument('--port', type=int, help='Even emulator port (auto-select from 5592 if omitted)')
    parser.add_argument('--api', type=int, default=33)
    parser.add_argument('--compact', action='store_true', help='Use a fresh smaller ext4 test image (API 33)')
    parser.add_argument('--disk-mb', type=int, help='Data partition in MiB (default 6144 or 2304 with --compact)')
    parser.add_argument('--tag', default='google_apis', choices=['google_apis', 'default', 'google_apis_playstore'])
    parser.add_argument('--abi', choices=['arm64-v8a', 'x86_64'],
                        default='arm64-v8a' if platform.machine().lower() in ('arm64', 'aarch64') else 'x86_64')
    parser.add_argument('--headless', action='store_true', help='Run without a desktop window')


def choose_port(requested, online):
    if requested is not None and (not 5554 <= requested <= 5682 or requested % 2):
        raise ValueError('Choose an even emulator port from 5554 through 5682')
    for port in ([requested] if requested is not None else range(5592, 5683, 2)):
        if 'emulator-' + str(port) in online:
            continue
        try:
            with socket.socket() as a, socket.socket() as b:
                a.bind(('127.0.0.1', port))
                b.bind(('127.0.0.1', port + 1))
                return port
        except OSError:
            continue
    raise ValueError('Emulator port unavailable. Choose another free even --port.')


def start(args):
    sdk = sdk_root()
    suffix = '.exe' if os.name == 'nt' else ''
    free = shutil.disk_usage(gettempdir()).free
    if (args.disk_mb is None and not args.compact and free < 8400 * 1048576 and args.api == 33
            and args.tag == 'google_apis' and (sdk / 'emulator/bin64' / ('mkfs.ext4' + suffix)).is_file()):
        args.compact = True
        print('Using compact temporary storage (2304 MiB) because free disk space is low.', flush=True)
    if args.disk_mb is None:
        args.disk_mb = 2304 if args.compact else 6144
    minimum = 2048 if args.compact else 6144
    if not minimum <= args.disk_mb <= 65536:
        raise ValueError(f'Choose a test partition from {minimum} through 65536 MiB')
    if not 33 <= args.api <= 99:
        raise ValueError('Use API 33 or above')
    emulator = sdk / 'emulator' / ('emulator' + suffix)
    image = f'system-images/android-{args.api}/{args.tag}/{args.abi}/'
    if not emulator.is_file() or not (sdk / image / 'system.img').is_file():
        raise RuntimeError(f'Set ANDROID_HOME and install emulator + {image} in Android Studio first.')
    adb = adb_path()
    online = {line.split()[0] for line in run_command([adb, 'devices']).decode().splitlines() if line.strip()}
    args.port = choose_port(args.port, online)
    serial = 'emulator-' + str(args.port)

    name = 'MTB_' + secrets.token_hex(5)
    arch = 'arm64' if args.abi == 'arm64-v8a' else 'x86_64'
    with TemporaryDirectory(prefix='mtb-avd-') as home:
        root = Path(home)
        avd = root / (name + '.avd')
        avd.mkdir()
        (root / (name + '.ini')).write_text(f'avd.ini.encoding=UTF-8\npath={avd}\ntarget=android-{args.api}\n')
        (avd / 'config.ini').write_text(f"""AvdId={name}
avd.ini.displayname={name}
hw.device.name=pixel_6
hw.device.manufacturer=Google
hw.cpu.arch={arch}
abi.type={args.abi}
tag.id={args.tag}
tag.display=Google APIs
image.sysdir.1={image}
disk.dataPartition.size={args.disk_mb}M
hw.ramSize=2048
hw.cpu.ncore=3
hw.gpu.enabled=yes
hw.gpu.mode=auto
hw.accelerometer=yes
hw.audioInput=no
hw.audioOutput=no
hw.battery=yes
hw.keyboard=yes
hw.mainKeys=no
hw.lcd.width=1080
hw.lcd.height=2400
hw.lcd.density=480
hw.sdCard=no
hw.camera.back=none
hw.camera.front=none
skin.dynamic=yes
skin.name=1080x2400
skin.path=1080x2400
vm.heapSize=256
""")
        launch = [str(emulator), '-avd', name, '-port', str(args.port), '-no-boot-anim',
                  '-partition-size', str(args.disk_mb), '-no-audio', '-no-snapshot', '-gpu', 'swiftshader_indirect', '-no-metrics']
        if args.compact:
            if args.api != 33 or args.tag != 'google_apis':
                raise ValueError('The compact profile targets API 33 Google APIs only.')
            if shutil.disk_usage(root).free < (args.disk_mb * 1.2 + 768) * 1048576:
                raise RuntimeError('Insufficient space for a temporary test image plus headroom.')
            # Only format a new file in this invocation's own temporary directory.
            disk = avd / 'test-data.img'
            with disk.open('xb') as stream:
                stream.truncate(args.disk_mb * 1048576)
            run_command([sdk / 'emulator/bin64' / ('mkfs.ext4' + suffix),
                         '-q', '-F', '-b', '4096', '-I', '256', '-m', '0', '-L', 'data', disk])
            launch += ['-data', str(disk)]
        if args.headless:
            launch.append('-no-window')
        print(f'Booting {name} as {serial}…', flush=True)
        log = root / 'boot.log'
        with log.open('wb') as stream:
            proc = subprocess.Popen(launch, stdout=stream, stderr=subprocess.STDOUT,
                                    env=dict(os.environ, ANDROID_AVD_HOME=home, ANDROID_HOME=str(sdk)))
        def call(*command):
            return run_command([adb, '-s', serial, *command], check=False, timeout=10).decode().strip()
        def stop(*_):
            raise KeyboardInterrupt
        previous = signal.signal(signal.SIGTERM, stop)
        try:
            for _ in range(150):
                if proc.poll() is not None:
                    raise RuntimeError('Emulator exited. ' + log.read_text(errors='replace')[-1400:])
                if call('shell', 'getprop', 'sys.boot_completed') == '1':
                    break
                time.sleep(1)
            else:
                raise RuntimeError('Emulator boot timeout')
            if call('emu', 'avd', 'name').splitlines()[:1] != [name]:
                raise RuntimeError('AVD identity mismatch. No settings applied.')
            # On the disposable image only, mark Android's first-use swipe tutorial as seen.
            # Otherwise it takes focus from WebView and prevents the first GUI action.
            for setting in ('cmd connectivity airplane-mode enable', 'svc wifi disable',
                            'settings put secure immersive_mode_confirmations confirmed',
                            'settings put global window_animation_scale 0',
                            'settings put global transition_animation_scale 0',
                            'settings put global animator_duration_scale 0',
                            'settings put system screen_off_timeout 1800000',
                            'input keyevent KEYCODE_WAKEUP', 'wm dismiss-keyguard'):
                call('shell', setting)
            if (call('shell', 'settings get global airplane_mode_on') != '1'
                    or call('shell', 'settings get global wifi_on') == '1'):
                raise RuntimeError('The test AVD did not enter offline mode.')
            if call('shell', 'settings get secure immersive_mode_confirmations') != 'confirmed':
                print('The first full-screen app may show the Android swipe tutorial.', file=sys.stderr)
            print(f'Ready · {serial} · Android API {args.api} · offline\n'
                  f'Run setup.py --serial {serial} in a second terminal. '
                  'Ctrl+C closes this disposable AVD.', flush=True)
            return proc.wait()
        except KeyboardInterrupt:
            print('Closing disposable AVD.', file=sys.stderr)
            return 0
        finally:
            signal.signal(signal.SIGTERM, previous)
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=18)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
