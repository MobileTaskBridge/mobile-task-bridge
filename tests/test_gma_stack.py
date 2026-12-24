"""Exercise shared GMA lifecycle and cache boundaries without a Docker daemon, network or device."""

import hashlib
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch
import zlib

from mtb.runtime import gma_android as android, gma_stack as stack


EPOCH = 'a' * 32
HMDP = {'id': 'gma/hmdp', 'driver': 'gma_hmdp'}
MALL = {'id': 'gma/mall', 'driver': 'gma_mall'}


class GmaLifecycleTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.objects = {}
        self.address = '127.0.0.1:41234'
        self.running = 'true'
        self.docker = Mock(side_effect=self.command)
        for stub in (patch.object(stack, '_stack_local'), patch.object(android, '_stack_local'),
                     patch.object(stack.GmaStack, 'docker', self.docker)):
            stub.start()
            self.addCleanup(stub.stop)

    def command(self, *cmd, **options):
        # Keep several labels in the same registry. An unscoped removal destroys the sentinel.
        if cmd[:2] == ('network', 'create') or cmd[0] == 'create':
            net = cmd[0] == 'network'
            label = cmd[cmd.index('--label') + 1]
            name = cmd[-1] if net else cmd[cmd.index('--name') + 1]
            identifier = hashlib.sha256(name.encode()).hexdigest()
            self.objects[identifier] = (net, label, name)
            return identifier
        if cmd[:2] == ('network', 'ls') or cmd[0] == 'ps':
            scope = cmd[cmd.index('--filter') + 1]
            return '\n'.join(f'{i} {name}' for i, (net, label, name) in self.objects.items()
                             if net == (cmd[0] == 'network') and scope == 'label=' + label)
        if cmd[:2] in (('container', 'rm'), ('network', 'rm')):
            for identifier in cmd[2:]:
                if not identifier.startswith('--'):
                    self.objects.pop(identifier)
            return ''
        if cmd[0] == 'port':
            return self.address
        if cmd[0] == 'inspect':
            return self.running
        if cmd[0] == 'start' or cmd[:2] == ('network', 'connect'):
            return ''
        self.fail(cmd)

    def launch(self, key='hmdp'):
        service = stack.GmaStack(key, self.root)
        service.begin(EPOCH)
        service.create('frontend', 'pinned', port=80)
        service.start('frontend')
        service.commit()
        return service

    def test_publish_one_loopback_port_and_stop_only_current_epoch(self):
        other = self.launch('travel')
        sentinel = self.objects.copy()
        service = self.launch()
        self.assertIn('127.0.0.1::80', next(c.args for c in self.docker.call_args_list if c.args[0] == 'create'))
        with self.assertRaises(ValueError):
            service.create('mysql', 'pinned', port=3306)
        self.assertEqual(stack.GmaStack('hmdp', self.root).connect().port, 41234)
        self.docker.reset_mock()
        service.stop('b' * 32)
        self.docker.assert_not_called()
        service.stop(EPOCH)
        self.assertFalse(service.path.exists())
        self.assertTrue(other.path.exists())
        self.assertEqual(self.objects, sentinel)
        self.docker.reset_mock()
        service.stop()
        self.docker.assert_not_called()

    def test_reconnect_rejects_missing_network_stopped_container_and_port_drift(self):
        service = self.launch()
        network = next(i for i, (net, _, _) in self.objects.items() if net)
        for problem in ('network', 'stopped', 'public', 'remapped'):
            with self.subTest(problem=problem), patch.dict(self.objects):
                self.running = 'false' if problem == 'stopped' else 'true'
                self.address = {'public': '0.0.0.0:41234', 'remapped': '127.0.0.1:41235'}.get(problem, '127.0.0.1:41234')
                if problem == 'network':
                    self.objects.pop(network)
                with self.assertRaises(RuntimeError):
                    stack.GmaStack('hmdp', self.root).connect()

    def test_replaced_network_or_container_blocks_reconnect_and_stop_but_missing_is_releasable(self):
        service = self.launch()
        record = service.record()
        self.assertEqual(set(record['networks']), {i for i, (net, _, _) in self.objects.items() if net})
        for original in (service.id('frontend'), *record['networks']):
            with self.subTest(replaced=original), patch.dict(self.objects):
                self.objects['b' * 64] = self.objects.pop(original)
                untouched = self.objects.copy()
                with self.assertRaises(RuntimeError):
                    stack.GmaStack('hmdp', self.root).connect()
                with self.assertRaises(RuntimeError):
                    service.stop()
                self.assertEqual(self.objects, untouched)
                self.assertEqual(service.record(), record)
        self.objects.pop(record['networks'][0])
        self.objects.pop(service.id('frontend'))
        service.stop()
        self.assertEqual(self.objects, {})
        self.assertFalse(service.path.exists())

    def test_multi_stop_still_releases_safe_app_after_replacement_in_another(self):
        first = self.launch('hmdp')
        second = self.launch('mall')
        self.objects['d' * 64] = self.objects.pop(second.id('frontend'))
        args = SimpleNamespace(serial='emulator', test_device=True)
        with patch.object(android, 'Device') as device:
            device.return_value.adb.return_value = b'UsbFfs tcp:8040 tcp:49999\n'
            with self.assertRaises(RuntimeError):
                android.gma_stop(args, self.root, {'apps': [HMDP, MALL]})
            self.assertTrue(all(c.args == ('reverse', '--list') for c in device.return_value.adb.call_args_list))
        self.assertFalse(first.path.exists())
        self.assertTrue(second.path.exists())
        self.assertEqual(set(self.objects), {'d' * 64, *second.record()['networks']})

    def test_label_alone_is_insufficient_to_remove_unexpected_resources(self):
        service = self.launch()
        for net in (False, True):
            with self.subTest(network=net), patch.dict(self.objects):
                self.objects['c' * 64] = (net, service.tag, 'foreign')
                untouched = self.objects.copy()
                with self.assertRaises(RuntimeError):
                    service.stop()
                self.assertEqual(self.objects, untouched)
                self.assertTrue(service.path.exists())

    def test_second_app_init_failure_unwinds_both_stacks_and_respects_reassigned_tunnel(self):
        self.launch('travel')
        sentinel = self.objects.copy()
        device = Mock()
        args = SimpleNamespace(cache=self.root, reset=True)
        plans = {'apps': [HMDP, MALL]}

        def start(service, archive):
            service.create('frontend', 'pinned', port=80)
            service.start('frontend')
            if service.key == 'mall':
                raise RuntimeError('seed failed')

        def initialize(request, epoch, spec, templates):
            android.gma_connect(device, request, self.root, epoch)

        for foreign in (False, True):
            with self.subTest(foreign=foreign), patch.object(android, '_gma_archive'), \
                    patch.object(android, '_gma_handlers', return_value=(None, start)):
                device.reset_mock()
                own = b'UsbFfs tcp:8070 tcp:41234\n'
                device.adb.side_effect = [b'', b'', b'', own, own.replace(b'41234', b'49999') if foreign else own, b'']
                with self.assertRaisesRegex(RuntimeError, 'seed failed'):
                    android.gma_backend_init(initialize, args, EPOCH, plans, {}, self.root)
                self.assertIn(call('reverse', '--no-rebind', 'tcp:8070', 'tcp:41234'), device.adb.call_args_list)
                self.assertEqual(call('reverse', '--remove', 'tcp:8070') in device.adb.call_args_list, not foreign)
                self.assertEqual(self.objects, sentinel)
                self.assertEqual(list(self.root.glob('*.json')), [self.root / 'travel.json'])
                self.assertFalse(hasattr(args, '_gma_cleanup'))

    def test_foreign_tunnel_blocks_all_initialization_and_stale_evidence_cannot_score(self):
        device = Mock()
        device.adb.return_value = b'UsbFfs tcp:8040 tcp:42222\n'
        args = SimpleNamespace(cache=self.root, reset=True, _gma_plans={'hmdp': HMDP, 'mall': MALL})
        with self.assertRaisesRegex(ValueError, 'already forwarded'):
            android.gma_connect(device, args, self.root, EPOCH)
        self.docker.assert_not_called()
        self.launch('mall')
        with patch.object(android, '_gma_handlers') as handlers:
            with self.assertRaisesRegex(ValueError, 'disconnected'):
                android.gma_live_state(device, self.root, MALL)
            with self.assertRaisesRegex(ValueError, 'Stale'):
                android.gma_pair({'epoch': EPOCH}, {'epoch': 'b' * 32}, MALL)
            handlers.assert_not_called()


class GmaPrepareTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_offline_miss_and_digest_failure_do_not_publish_archive(self):
        payload = b'test archive'
        header = tarfile.TarInfo('app/dev/example.tar.gz')
        header.size = len(payload)
        encoder = zlib.compressobj(wbits=-15)
        raw = encoder.compress(b'prefix' + header.tobuf() + payload) + encoder.flush()
        deployment = dict(member='example.tar.gz', offset=6, size=len(payload), range=[100, 99 + len(raw)], sha256='0' * 64)
        plan = dict(MALL, deployment=deployment)
        with patch.object(android, 'gma_blocks', return_value=[raw[:9], raw[9:]]) as fetch:
            with self.assertRaisesRegex(FileNotFoundError, 'prepare'):
                android._gma_archive(plan, self.root, True)
            fetch.assert_not_called()
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                android._gma_archive(plan, self.root, False)
            self.assertEqual(list((self.root / 'blobs').iterdir()), [])
            deployment['sha256'] = hashlib.sha256(payload).hexdigest()
            self.assertEqual(android._gma_archive(plan, self.root, False).read_bytes(), payload)
            fetch.reset_mock()
            self.assertEqual(android._gma_archive(plan, self.root, True).read_bytes(), payload)
            fetch.assert_not_called()

    def test_native_image_is_pinned_and_offline_never_pulls(self):
        manifest, config = 'sha256:' + '1' * 64, 'sha256:' + '2' * 64
        ref = 'docker.io/library/mongo@' + manifest
        with patch.object(stack, '_stack_local'), patch.object(stack, '_stack_docker') as docker:
            docker.side_effect = ['arm64', '']
            with self.assertRaisesRegex(FileNotFoundError, 'prepare'):
                stack.gma_native_image('mongo', manifest, config, True)
            self.assertFalse(any(c.args[0] == 'pull' for c in docker.call_args_list))
            docker.side_effect = ['aarch64', '', '', config + ' arm64']
            self.assertEqual(stack.gma_native_image('mongo', manifest, config, False), ref)
            self.assertIn(call('pull', '--platform', 'linux/arm64', ref, timeout=900), docker.call_args_list)
            docker.side_effect = ['arm64', config + ' amd64']
            with self.assertRaisesRegex(ValueError, 'Unexpected'):
                stack.gma_native_image('mongo', manifest, config, True)

    @staticmethod
    def bundle():
        stream = io.BytesIO()
        tags = ['site:latest', 'mysql:8']
        rows = [{'RepoTags': [name], 'Config': 'blobs/sha256/' + cfg * 64} for name, cfg in zip(tags, 'ab')]
        index = [{'digest': 'sha256:' + digest * 64, 'annotations': {'io.containerd.image.name': 'docker.io/library/' + name}}
                 for name, digest in zip(tags, 'cd')]
        with tarfile.open(fileobj=stream, mode='w:gz') as archive:
            for name, body in [('manifest.json', rows), ('index.json', {'manifests': index[::-1]}), ('repositories', {})]:
                data = json.dumps(body).encode()
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        stream.seek(0)
        return stream

    def test_before_load_rename_docker_and_reordered_oci_entries_then_verify_both_ids(self):
        service = stack.GmaStack('hmdp', self.root, self.root)
        roles = {'site:latest': 'frontend', 'mysql:8': 'mysql'}
        tags = ['mtb/gma-hmdp:frontend-' + 'c' * 20, 'mtb/gma-hmdp:mysql-' + 'd' * 20]
        ids = ['sha256:' + 'a' * 64, 'sha256:' + 'd' * 64]
        loaded = {}

        def docker(*cmd, **kwargs):
            if cmd[:2] == ('image', 'inspect'):
                return loaded.get(cmd[-1], '')
            self.assertEqual(cmd[:3], ('image', 'load', '--input'))
            with tarfile.open(cmd[-1]) as archive:
                self.assertNotIn('repositories', archive.getnames())
                rows = json.load(archive.extractfile('manifest.json'))
                index = json.load(archive.extractfile('index.json'))['manifests']
                self.assertEqual([r['RepoTags'] for r in rows], [[tag] for tag in tags])
                self.assertEqual([r['annotations']['io.containerd.image.name'] for r in index], ['docker.io/' + t for t in tags[::-1]])
                self.assertEqual([r['annotations']['org.opencontainers.image.ref.name'] for r in index], [t.split(':')[-1] for t in tags[::-1]])
            loaded.update(zip(tags, ids))

        service.docker = Mock(side_effect=docker)
        self.assertEqual(service.images(self.bundle(), roles), dict(zip(roles.values(), ids)))
        self.assertFalse((self.root / 'images.tar').exists())
        loaded[tags[0]] = 'sha256:' + 'e' * 64
        service.docker.reset_mock()
        with self.assertRaisesRegex(RuntimeError, 'Unexpected local Docker tag'):
            service.images(self.bundle(), roles)
        self.assertTrue(all(c.args[:2] == ('image', 'inspect') for c in service.docker.call_args_list))
        self.assertFalse((self.root / 'images.tar').exists())


class GmaExportTest(unittest.TestCase):
    def test_all_31_nonempty_app_subsets_link_selected_drivers(self):
        from itertools import combinations
        from mtb.export import scripts

        keys = ('hmdp', 'mall', 'meituan', 'travel', 'xiaoshiliu')
        for size in range(1, len(keys) + 1):
            for selection in combinations(keys, size):
                with self.subTest(selection=selection):
                    pair = scripts({'apps': ['gma/' + app for app in selection]})
                    scope = {'__name__': 'gma_export_test', '__file__': 'setup.py'}
                    exec(compile(pair['setup.py'], 'setup.py', 'exec'), scope)
                    compile(pair['evaluator.py'], 'evaluator.py', 'exec')
                    self.assertEqual(tuple(scope['_gma_plans'](scope['SPEC'])), selection)
                    ports = [scope['_GMA_PORTS'][key] for key in selection]
                    self.assertEqual(len(set(ports)), size)
                    for key in keys:
                        if key == 'meituan':
                            self.assertEqual('start_meituan' in scope, key in selection)
                        elif key in selection:
                            _, start, read, validate = scope['_gma_handlers'](key)
                            self.assertTrue(all(callable(f) for f in (start, read, validate)))
                        else:
                            with self.assertRaises(ValueError):
                                scope['_gma_handlers'](key)
