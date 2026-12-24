"""Only use temporary app inputs. Nothing here touches Android or calls the network."""
from contextlib import redirect_stdout
from io import StringIO
import hashlib
import os
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mtb import extensions
from mtb.__main__ import main
from mtb.catalog import records
from mtb.export import choose, scripts, zip_bytes
from mtb.runtime.patches import apply_extensions

APP = 'maigym/sonora_music'
NAME = APP + '/demo'


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


class LocalTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        env = mock.patch.dict(os.environ, MTB_HISTORY_DIR=str(self.root / 'history'))
        env.start()
        self.addCleanup(env.stop)
        self.registry = self.root / 'extensions'
        check = mock.patch.object(extensions, 'REGISTRY', self.registry)
        check.start()
        self.addCleanup(check.stop)

    def put(self, slug='demo', app=APP, path='index.html', before='alpha', after='beta', **overrides):
        dest = self.registry / app / slug
        data = dict(level='L2', base=records()[app]['fingerprint'], summary='Example patch',
                    capabilities=['示例操作', 'example action'])
        data.update(overrides)
        save(dest / 'manifest.json', data)
        save(dest / 'changes.json', [dict(path=path, before=before, after=after)])
        return app + '/' + slug

    def cli(self, *args):
        buf = StringIO()
        with mock.patch.object(sys, 'argv', ['mtb', *map(str, args)]), redirect_stdout(buf):
            self.assertEqual(main(), 0)
        return json.loads(buf.getvalue())


class ExtensionsTest(LocalTest):
    def test_private_search_and_validation_stamps(self):
        self.put()
        row, = self.cli('extensions', '示例操作', '--app', APP)
        self.assertEqual(row['status'], 'unverified')
        self.assertNotIn('changes', row)
        self.assertEqual([row], self.cli('search', '示例操作', '--json')['local_extensions'])
        self.assertEqual([], self.cli('search', '示例操作', '--json', '--verified')['local_extensions'])
        self.assertEqual([row], self.cli('show', APP)['local_extensions'])
        self.assertNotIn('local_extensions', records()[APP])
        save(self.registry / NAME / 'validation.json', dict(digest=row['digest'], evidence='Private GUI run'))
        self.assertEqual(extensions.listings()[0]['status'], 'local-evidence')
        self.put(after='v2')
        self.assertEqual(extensions.listings()[0]['status'], 'unverified')
        with self.assertRaisesRegex(ValueError, 'changed'):
            extensions.resolve([row['pin']])

    def test_reproduction_without_registry_and_immutable_base(self):
        raw = {'apps': [APP]}
        stock = scripts(raw)
        self.put()
        self.assertEqual(stock, scripts(raw))
        plan = self.cli('plan', '--app', APP, '--extension', NAME)
        result = self.cli('export', '--app', APP, '--extension', NAME, '--allow', 'L2', '--out', self.root / 'task')
        self.assertEqual(result['extensions'], [NAME + '@' + plan['apps'][0]['extensions'][0]['digest']])
        self.registry.rename(self.root / 'removed')
        env = runpy.run_path(result['files'][0])
        self.assertEqual(env['SPEC'], plan)
        description = env['describe'](env['SPEC'])
        self.assertNotIn('changes', description['apps'][0]['extensions'][0])
        self.assertIn(env['EXPORT_ID'], Path(result['files'][1]).read_text(encoding='utf-8'))
        self.assertNotIn(env['EXPORT_ID'], stock['evaluator.py'])
        html = self.root / 'index.html'
        html.write_bytes(b'alpha\r\n')
        env['apply_extensions'](env['SPEC']['apps'][0], self.root)
        self.assertEqual(html.read_bytes(), b'beta\r\n')

    def test_dependency_pins_order_and_conflicts(self):
        self.put()
        second = self.put('second', before='beta', after='gamma', requires=['demo'], level='L3')
        entries = extensions.resolve([second, NAME])
        self.assertEqual([x['id'] for x in entries], [NAME, second])
        html = self.root / 'index.html'
        html.write_bytes(b'alpha')
        apply_extensions({'extensions': entries}, self.root)
        self.assertEqual(html.read_bytes(), b'gamma')
        self.put(summary='new base edit')
        with self.assertRaisesRegex(ValueError, 'changed'):
            extensions.resolve([second + '@' + entries[-1]['digest']])
        self.put(conflicts=['second'])
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            extensions.resolve([second])
        self.put(requires=['second'])
        with self.assertRaisesRegex(ValueError, 'Circular'):
            extensions.resolve([NAME])
        self.put(requires=['missing'])
        self.assertTrue(all(r['status'] == 'invalid' for r in extensions.listings()))

    def test_reject_unsafe_unavailable_stale_or_ambiguous(self):
        for name in ('../demo', NAME + '/bad', APP + '/..'):
            with self.assertRaises(ValueError):
                extensions.resolve([name])
        self.put(base='old')
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            extensions.resolve([NAME])
        for path in ('other.html', '../index.html', '/index.html', 'probe.txt'):
            self.put(path=path)
            with self.assertRaises(ValueError):
                extensions.resolve([NAME])
        self.put()
        more = self.put('second')
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            extensions.resolve([NAME, more])
        plan = {'extensions': extensions.resolve([NAME])}
        for content in (b'no match', b'alpha and alpha'):
            (self.root / 'index.html').write_bytes(content)
            with self.assertRaisesRegex(ValueError, 'exactly one'):
                apply_extensions(plan, self.root)
        plan['extensions'][0]['changes'][0]['after'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'digest'):
            apply_extensions(plan, self.root)

    def test_source_scoping_and_prebuilt_rejection(self):
        for app, path in [('phoneworld/mjd', 'assets/seed.json'),
                          ('mobilegym-plusplus/alipay', 'apps/Alipay/AlipayApp.tsx'),
                          ('mobilegym-plusplus/cainiao', 'apps/Cainiao/CainiaoApp.tsx'),
                          ('mobilegym/notes', 'system/Notes/NotesApp.tsx'),
                          ('foldmobilegym/notes', 'system/Notes/NotesApp.tsx'),
                          ('scalewob/cainiao', 'index.html')]:
            name = self.put(app=app, path=path)
            self.assertIn('apply_extensions(', scripts({'apps': [app]}, extensions=[name])['setup.py'])
        for app, path in [('appsim/amazon', 'index.html'), ('digiworld/email', 'index.html'),
                          ('phoneworld/mjd', 'AndroidManifest.xml'), ('mobilegym/notes', 'os/index.ts')]:
            with self.assertRaises(ValueError):
                extensions.resolve([self.put(app=app, path=path)])

    def test_patches_cannot_be_injected_by_web_or_applied_to_another_app(self):
        self.put()
        with self.assertRaises(ValueError):
            zip_bytes({'apps': [APP], 'extensions': [NAME]})
        for raw in ({'example': 'like-current'}, {'apps': [APP], 'mai_task': 'T03_like_current'},
                    {'apps': ['mobilegym/notes']}):
            with self.assertRaises(ValueError):
                choose(raw, extensions=[NAME])

    def exported(self, app, target):
        ref = self.put(app=app, path=target)
        ns = {'__name__': 'offline_test'}
        exec(scripts({'apps': [app]}, extensions=[ref])['setup.py'], ns)
        return ns, ns['SPEC']['apps'][0]

    def test_scale_edits_apply_after_freezing_before_packaging(self):
        ns, plan = self.exported('scalewob/cainiao', 'index.html')
        ns['freeze_scale'] = lambda *args: self.root
        ns['scale_site'] = lambda *args: {'index.html': b'alpha'}
        ns['frozen_photos'] = lambda *args: {}

        def compile_site(root, package, name, java, target):
            target.write_bytes((root / 'assets/site/index.html').read_bytes())

        ns['compile_apk'] = compile_site
        patched = ns['build_web'](plan, {}, self.root, ns['TEMPLATES'], True, None)
        self.assertEqual(patched.read_bytes(), b'beta')
        plan.pop('extensions')
        stock = ns['build_web'](plan, {}, self.root, ns['TEMPLATES'], True, None)
        self.assertEqual(stock.read_bytes(), b'alpha')
        self.assertNotEqual(stock, patched)

    def test_phone_edits_apply_after_source_verification(self):
        ns, plan = self.exported('phoneworld/mjd', 'assets/seed.json')
        def materialize(root, name, files, dest, adjustments):
            (dest / 'assets').mkdir(parents=True)
            (dest / 'assets/seed.json').write_bytes(b'alpha')

        def gradle(args, cwd, **kwargs):
            if '--version' in args:
                return b'Gradle 9.5.1'
            result = cwd / 'app/build/outputs/apk/debug/app-debug.apk'
            result.parent.mkdir(parents=True)
            result.write_bytes((cwd / 'app/src/main/assets/seed.json').read_bytes())

        ns.update(phone_sources=materialize, run_command=gradle, phone_apk=lambda *args: None)
        apk = ns['build_phoneworld'](plan, self.root, ns['TEMPLATES'], True, self.root)
        self.assertEqual(apk.read_bytes(), b'beta')

    def test_gym_edits_apply_before_frontend_build(self):
        app = 'mobilegym/notes'
        target = 'system/Notes/NotesApp.tsx'
        ns, plan = self.exported(app, target)
        gym = ns['TEMPLATES']['gyms']['mobilegym']
        gym['common'] = {}
        gym['apps']['notes']['blobs'] = {target: hashlib.sha1(b'blob 5\0alpha').hexdigest()}
        src = self.root / target
        src.parent.mkdir(parents=True)
        src.write_bytes(b'alpha')

        def cmd(args, cwd=None, **kwargs):
            if 'build.mjs' in args:
                site = Path(args[-1])
                self.assertEqual((site / target).read_bytes(), b'beta')
                (site / 'dist').mkdir()
            return b'24.0.0'

        ns.update(run_command=cmd, compile_apk=lambda *args: args[-1].write_bytes(b'apk'))
        with mock.patch('shutil.which', return_value='node'):
            ns['build_web'](plan, {}, self.root, ns['TEMPLATES'], True, self.root)
        self.assertEqual(src.read_bytes(), b'alpha')

    def test_project_registration_never_installs(self):
        save(self.registry / 'local/demo/manifest.json',
             dict(summary='Independent local app', level='L4', project='local repo',
                  revision='abc123', capabilities=['calendar']))
        self.assertEqual(extensions.listings('calendar')[0]['status'], 'registered-only')
        with self.assertRaisesRegex(ValueError, 'registered project'):
            extensions.resolve(['local/demo'])


class BatchTest(LocalTest):
    def setUp(self):
        super().setUp()
        self.put()
        self.path = self.root / 'batch.json'
        self.output = self.root / 'results'
        self.rule = self.root / 'judge.py'
        self.rule.write_text("def judge(before, after, answer, bridge, cache):\n"
                             "    return {'edited': before != after}\n", encoding='utf-8')
        self.jobs = [
            dict(id=key, task='Keep task ' + key, needs=needs, selection={'apps': [APP]}, judge='judge.py')
            for key, needs in [('one', ['bug']), ('two', ['bug']), ('three', ['goal']), ('ready', [])]
        ]
        self.data = dict(tasks=self.jobs, gaps={
            'bug': dict(app=APP, extension=NAME, reason='Broken action', recommendation='Apply demo patch'),
            'goal': dict(reason='Missing path', recommendation='Allow another path', replacement='Change path')
        })

    def report(self, **options):
        from mtb.batch import review_batch
        save(self.path, self.data)
        return review_batch(self.path, **options)

    def test_shared_approval_and_independent_rewrite(self):
        review = self.report()
        self.assertEqual(review['review'], ['bug', 'goal'])
        self.assertEqual(review['counts'], {'unresolved': 3, 'ready': 1})
        self.assertFalse(self.output.exists())
        bug, goal = review['gaps']
        self.assertEqual(bug['tasks'], ['one', 'two'])
        self.assertEqual(goal['original'], 'Keep task three')
        self.assertEqual(self.report(mode='ask')['review'], ['bug'])
        self.assertEqual(self.report(mode='skip')['counts'], {'skipped': 3, 'ready': 1})
        selected = self.cli('batch', self.path, '--out', self.output, '--approve', bug['token'])
        self.assertEqual(selected['counts'], {'exported': 3, 'unresolved': 1})
        self.assertFalse((self.output / 'three').exists())
        self.assertEqual({f.name for f in (self.output / 'one').iterdir()}, {'setup.py', 'evaluator.py'})
        self.assertEqual(selected['tasks'][1]['extensions'], [bug['extension']])
        applied = self.report(out=self.output, approve=[bug['token'], goal['token']])
        self.assertEqual(applied['counts'], {'unchanged': 3, 'exported': 1})
        self.assertEqual(applied['tasks'][2]['task'], 'Change path')
        self.assertEqual(applied['tasks'][2]['original'], 'Keep task three')
        self.assertEqual(self.report()['counts']['unresolved'], 3)

    def test_approvals_expire_with_edits_or_scope_changes(self):
        bug, goal = self.report()['gaps']
        self.put(after='new patch')
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.report(approve=[bug['token']])
        self.jobs[2]['task'] += ' using a new target'
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.report(approve=[goal['token']])
        self.jobs[1]['needs'].append('goal')
        self.assertEqual(self.report()['counts']['invalid'], 2)

    def test_missing_evidence_and_drafts_cannot_be_approved_away(self):
        self.data['gaps']['bug'] = dict(reason='Need more evidence', recommendation='Inspect the device')
        self.jobs += [dict(id='draft', task='Collect more info'),
                      dict(id='missing', task='Check title', selection=dict(apps=[APP]))]
        result = self.report(out=self.output)
        self.assertEqual(result['counts'], dict(unresolved=3, exported=1, **{'needs-analysis': 1, 'needs-judge': 1}))
        self.assertNotIn('token', result['gaps'][0])
        self.assertEqual([p.name for p in self.output.iterdir()], ['ready'])

    def test_batch_never_overwrites_or_silently_substitutes(self):
        self.report(out=self.output)
        file = self.output / 'ready/setup.py'
        file.write_bytes(b'changed')
        self.assertEqual(self.report(out=self.output)['counts']['invalid'], 1)
        self.assertEqual(file.read_bytes(), b'changed')
        self.jobs[-1]['selection']['task'] = 'other'
        self.assertIn('exactly', self.report()['tasks'][-1]['error'])
        self.jobs[-1]['selection'].pop('task')
        self.jobs[-1]['judge'] = '../judge.py'
        self.assertEqual(self.report()['counts']['invalid'], 1)
        for bad_id in ('ready', '../one', 'a/b'):
            self.jobs[0]['id'] = bad_id
            with self.assertRaises(ValueError):
                self.report()

    def test_real_batch_distinguishes_shared_switch_from_a_rewritten_goal(self):
        example = Path(__file__).resolve().parents[1] / 'examples/batch-review.json'
        report = self.cli('batch', example, '--out', self.output)
        self.assertEqual(report['counts'], {'exported': 1, 'unresolved': 3})
        change, alternative = report['gaps']
        self.assertEqual(change['tasks'], ['brief', 'calendar'])
        updated = self.cli('batch', example, '--approve', change['token'], '--out', self.output)
        self.assertEqual(updated['counts'], {'unchanged': 1, 'exported': 2, 'unresolved': 1})
        self.assertFalse((self.output / 'pickup').exists())
        for task, selection in [('brief', 'day-brief/two-source.json'), ('calendar', 'venue-calendar/selection.json')]:
            source = example.parent / selection
            expected = scripts(json.loads(source.read_bytes()), judge=source.with_name('judge.py').read_text('utf-8'))
            for name, content in expected.items():
                self.assertEqual((self.output / task / name).read_bytes(), content.encode())
        revised = self.cli('batch', example, '--approve', alternative['token'])
        self.assertEqual(revised['counts'], {'ready': 2, 'unresolved': 2})
        self.assertNotEqual(revised['tasks'][1]['task'], revised['tasks'][1]['original'])

    def test_switch_checks_original_versions_before_issuing_token(self):
        self.jobs[0]['selection']['fingerprints'] = {APP: 'previous'}
        self.data['gaps']['bug'] = dict(app=APP, reason='Example', recommendation='Change app',
                                        switch_to=dict(app='digiworld/music'))
        report = self.report()
        self.assertEqual(report['counts']['invalid'], 2)
        self.assertNotIn('token', report['gaps'][0])
