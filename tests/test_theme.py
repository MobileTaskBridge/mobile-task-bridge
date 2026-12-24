"""Offline checks for the isolated Theme Store, fixed media and all-or-nothing task."""
import copy
from hashlib import sha256
import io
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mtb.catalog import read
from mtb.export import assets_for, choose, scripts
from mtb.runtime.mobilegym import theme_files, validate_theme_files
from mtb.runtime.probes import check_mobilegym_snapshot
from tools.check_examples_android import Replay
from tools.check_theme_android import FAMILIES, tap
from tools.check_theme_assets import coverage

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples/apply-theme'
RULE = runpy.run_path(str(EXAMPLE / 'judge.py'))['judge']
THEMES = [{'id': f'12345678-1234-1234-1234-{n:012d}', 'title': '冰山' if n == 1 else str(n)}
          for n in range(11)]


def snapshot(index):
    ref = THEMES[index]['id']
    return dict(active='theme_store', installed=['theme_store'], registered=[], app=dict(
        currentTheme=ref, icons=ref, statusbar=ref, shade=ref, aodCount=8, fontCount=1,
        wallpaper='/cdn/themes/' + ref + '/wallpaper/default.jpg', themes=copy.deepcopy(THEMES)))


def grade(first, final, family='mobilegym-plusplus'):
    key = family + '/theme_store'
    bridge = SimpleNamespace(SPEC=choose({'apps': [key]}), check_mobilegym_snapshot=check_mobilegym_snapshot)
    return all(RULE({key: first}, {key: final}, None, bridge, None).values())


class ThemeTest(unittest.TestCase):
    def test_isolated_template_and_lock(self):
        selected = choose({'apps': [s + '/theme_store' for s in FAMILIES] + ['mobilegym/notes']})
        bundle = assets_for(selected)
        self.assertEqual(len(bundle['themes']['files']), 188)
        self.assertEqual(bundle['themes']['files'], read('theme-files.json'))
        self.assertIn('<ThemeProvider><SingleApp />', bundle['themes']['entry.tsx'])
        self.assertIn('window.__mtbTheme', bundle['themes']['probe'])
        for name in ('single', 'gyms'):
            self.assertNotIn('ThemeProvider', bundle[name]['entry.tsx'])
            self.assertIn('state.apps[id]', bundle[name]['probe'])
        self.assertNotIn('themes', assets_for(choose({'apps': ['mobilegym/notes']})))
        selected['apps'][1]['theme_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'asset inventory'):
            assets_for(selected)
        raw = json.loads((EXAMPLE / 'mobilegym.json').read_bytes())
        pair = scripts(raw, judge=(EXAMPLE / 'judge.py').read_text(encoding='utf-8'))
        self.assertEqual(set(pair), {'setup.py', 'evaluator.py'})
        self.assertNotIn('__MTB_ROOT__', pair['setup.py'])
        self.assertIn('full_theme', pair['evaluator.py'])

    def test_refuse_unlisted_paths_or_inputs(self):
        locked = read('theme-files.json')
        original = locked['manifest.json']
        with self.assertRaises(ValueError):
            validate_theme_files({})
        for key in ['../cdn/preview.jpg', '/manifest.json', 'a\\b', 'a/preview/photo.js',
                    '0' * 36 + '/preview/preview_aod_0.png', 'data:text/html,demo']:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_theme_files({'manifest.json': original,
                                      key: dict(original, url='https://cdn.mobilegym.dev/themes/' + key)})
        for update in [dict(size=-1), dict(size=True), dict(size=6 << 20), dict(sha256='../x'),
                       dict(fallback='https://example.org'), dict(url='https://example.org/manifest.json')]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate_theme_files({'manifest.json': dict(original, **update)})

    def test_offline_staging_checks_bytes(self):
        data = b'{}'
        digest = sha256(data).hexdigest()
        files = {'manifest.json': dict(url='https://cdn.mobilegym.dev/themes/manifest.json',
                                       sha256=digest, size=len(data))}
        with TemporaryDirectory() as d, patch('mtb.runtime.assets.urlopen') as network, patch('sys.stderr', io.StringIO()):
            root = Path(d)
            with self.assertRaises(FileNotFoundError):
                theme_files(root / 'empty', files, root, True)
            (root / 'blobs').mkdir()
            blob = root / 'blobs' / digest
            blob.write_bytes(data)
            theme_files(root / 'ok', files, root, True)
            self.assertEqual((root / 'ok/cdn/themes/manifest.json').read_bytes(), data)
            blob.write_bytes(b'[]')
            with self.assertRaises(ValueError):
                theme_files(root / 'bad', files, root, True)
            network.assert_not_called()

    def test_media_coverage_preserves_missing_paths(self):
        manifest = dict(themes=[dict(id='t', previews=['a.jpg'],
                                     extracted=dict(wallpaper=dict(default='default.jpg')))],
                        fonts=[], aod=[dict(id='s', previews=['b.jpg'])])
        locked = {k: {'size': 1} for k in ('t/preview/a.jpg', 't/wallpaper/default.jpg', 'manifest.json')}
        result = coverage(manifest, locked)
        self.assertEqual(result['missing'], ['s/preview/b.jpg'])
        self.assertEqual(result['wallpapers'], 1)
        with self.assertRaises(ValueError):
            coverage(manifest, dict(locked, other={}))

    def test_partial_application_and_wrong_theme(self):
        for family in FAMILIES:
            self.assertTrue(grade(snapshot(0), snapshot(1), family))
            self.assertFalse(grade(snapshot(0), snapshot(0), family))
            self.assertFalse(grade(snapshot(0), snapshot(2), family))
        for field in ('icons', 'shade', 'statusbar', 'wallpaper', 'currentTheme'):
            partial = snapshot(1)
            partial['app'][field] = snapshot(0)['app'][field]
            self.assertFalse(grade(snapshot(0), partial), field)

    def test_missing_or_ambiguous_evidence_is_invalid(self):
        with self.assertRaises(ValueError):
            grade(snapshot(1), snapshot(1))
        for field in ('icons', 'shade', 'statusbar', 'wallpaper', 'themes', 'currentTheme'):
            evidence = snapshot(1)
            del evidence['app'][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                grade(snapshot(0), evidence)
        evidence = snapshot(1)
        evidence['app']['themes'][1]['title'] = 'Different'
        with self.assertRaises(ValueError):
            grade(snapshot(0), evidence)
        first, final = snapshot(0), snapshot(1)
        for s in (first, final):
            s['app']['themes'][2]['title'] = '冰山'
        with self.assertRaisesRegex(ValueError, 'one available'):
            grade(first, final)

    def test_interrupted_hierarchy_read_does_not_repeat_the_action(self):
        from unittest.mock import Mock
        run = Mock()
        run.labels.side_effect = lambda: Replay.labels(run)
        data = ('<?xml version="1.0"?><hierarchy><node text="冰山 主题" '
                'bounds="[36,483][522,1127]" /></hierarchy>UI hierarchy complete').encode()
        run.device.adb.side_effect = [RuntimeError('adb exited 137'), b'<?xml', data]
        with patch('tools.check_examples_android.time.sleep'):
            tap(run, 'mobilegym/theme_store', '冰山')
        self.assertEqual(run.device.adb.call_count, 3)
        self.assertTrue(all(c.args == ('shell', '-tt', 'uiautomator', 'dump', '/dev/tty')
                            for c in run.device.adb.call_args_list))
        run.ui.assert_called_once_with('mobilegym/theme_store', 'tap', 279, 805)
        run.device.shell.assert_not_called()
        run.device.adb.side_effect = [b'bad'] * 3
        with patch('tools.check_examples_android.time.sleep'), self.assertRaisesRegex(RuntimeError, 'fresh UI'):
            tap(run, 'mobilegym/theme_store', '冰山')
        self.assertEqual(run.ui.call_count, 1)

    def test_wait_for_webview_and_select_visible_card(self):
        from unittest.mock import Mock
        run = Mock()
        run.labels.side_effect = [{}, {'冰山': '[0,0][0,0]', '另一座冰山': '[1,1][50,50]',
                                      '冰山 冰山 作者 图标 壁纸': '[36,483][522,1127]'}]
        with patch('tools.check_theme_android.time.sleep'):
            tap(run, 'mobilegym/theme_store', '冰山')
        run.ui.assert_called_once_with('mobilegym/theme_store', 'tap', 279, 805)
