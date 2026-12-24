"""Run a trusted initializer only during init. Check its effects with the ordinary reader."""
import base64
import hashlib
import json
import secrets
import time

from .android import wait_for
from .probes import snapshot, maybe_json


def _seed_json(value):
    # WebView writes 89.0 as 89 even in nested arrays. Preserve the bool/number distinction.
    encoded = json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))
    canonical = json.loads(encoded, parse_float=lambda n: int(float(n)) if float(n).is_integer() else float(n))
    return json.dumps(canonical, sort_keys=True, allow_nan=False, separators=(',', ':'))


def _assert_fields(actual, expected):
    if not isinstance(expected, dict) or not expected or not isinstance(actual, dict):
        raise ValueError('Initializer must return nonempty expected snapshot fields')
    for name, value in expected.items():
        if name not in actual or not isinstance(name, str):
            raise ValueError('Missing initializer field ' + str(name))
        if isinstance(value, dict) and value:
            _assert_fields(actual[name], value)
        elif _seed_json(actual[name]) != _seed_json(value):
            raise ValueError('Initializer readback mismatch for ' + name)


def verify_seed(plan, baseline):
    proof = baseline.get('_mtb_seed')
    if not isinstance(proof, dict) or proof.get('sha256') != plan['initializer']['sha256']:
        raise ValueError('Missing or stale initializer evidence for ' + plan['id'])
    expected = proof.get('expected')
    if not isinstance(expected, dict) or expected.keys() & {'epoch', 'pageStart', '_mtb_seed'}:
        raise ValueError('Expected observable task fields')
    _assert_fields(baseline, expected)


class SeedContext:
    """Helpers for a trusted initializer on the selected, newly installed package."""

    def __init__(self, device, plan, directory):
        self.device, self.plan, self.directory = device, plan, directory
        self.package = plan['package']
        self.written = None

    def read(self):
        return snapshot(self.device, self.plan, self.directory, 'initial')

    def input(self, action, *args):
        windows = self.device.shell('dumpsys', 'window')
        if not any('mCurrentFocus=' in line and self.package + '/' in line for line in windows.splitlines()):
            raise ValueError('Initializer lost app focus')
        self.device.input(action, list(map(str, args)))

    def seed(self, fields, *, store='app'):
        """Seed the active app or its same-ID simulated OS provider."""
        if store != 'app' and not (store == 'provider' and self.plan['driver'] == 'mobilegym'):
            raise ValueError('Use the app store or a matching MobileGym provider')
        if self.plan['driver'] == 'mw_mail':  # mw_mail
            from .mw_mail import mw_mail_seed
            self.written = mw_mail_seed(self.device, self.plan, fields, self.written)  # mw_mail
            return self.written  # mw_mail
        if self.plan['driver'] not in ('mobilegym', 'local_web') or self.written is not None:
            raise ValueError('seed() requires one MobileGym or local WebView store write')
        if not isinstance(fields, dict) or not fields:
            raise ValueError('Expected app fields')
        def check(data):
            if isinstance(data, dict):
                for key, child in data.items():
                    if not isinstance(key, str) or key in ('__proto__', 'constructor', 'prototype'):
                        raise ValueError('Invalid seed key')
                    check(child)
            elif isinstance(data, list):
                for child in data:
                    check(child)
        check(fields)
        expected = _seed_json({store: fields})
        payload = base64.b64encode(expected.encode()).decode()
        if len(payload) > 262144:
            raise ValueError('Seed exceeds 192 KiB of ASCII JSON')
        self.written = json.loads(expected)
        for offset in range(0, len(payload), 3000):
            redirect = '>>' if offset else '>'
            self.device.shell('run-as', self.package, 'sh', '-c',
                              'printf %s ' + payload[offset:offset+3000] + ' ' + redirect + ' files/mtb-seed.b64')
        request = secrets.token_hex(8)
        self.device.shell('am', 'broadcast', '-a', self.package + '.READ', '-p', self.package,
                          '--es', 'request', request, '--ez', 'mtb_seed', 'true')

        def acknowledged():
            raw = self.device.adb('exec-out', 'run-as', self.package, 'cat', 'files/state.json', check=False)
            result = maybe_json(raw)
            if not isinstance(result, dict) or result.get('request') != request:
                return None
            if result.get('value') is not True:
                raise ValueError('App seed hook unavailable or failed on ' + self.plan['id'])
            return True

        wait_for(acknowledged, 10, 'app seed acknowledgement')
        time.sleep(.55)
        return {store: fields}


def run_initializer(device, plan, directory, original, source):
    if hashlib.sha256(source.encode()).hexdigest() != plan['initializer']['sha256']:
        raise ValueError('Initializer changed after export')
    scope = {}
    exec(compile(source, '<trusted initializer>', 'exec'), scope)
    ctx = SeedContext(device, json.loads(json.dumps(plan)), directory)
    expected = scope['initialize'](plan['id'], json.loads(json.dumps(original)), ctx)
    if ctx.written is not None and _seed_json(expected) != _seed_json(ctx.written):
        raise ValueError('Return the full result of ctx.seed()')
    actual = snapshot(device, plan, directory, 'initial')
    if original.get('epoch') and actual.get('epoch') != original['epoch']:
        raise ValueError('WebView restarted during initialization')
    actual['_mtb_seed'] = dict(sha256=plan['initializer']['sha256'], expected=expected)
    verify_seed(plan, actual)
    return actual
