"""Test cross-source playlist checks with synthetic snapshots and a stub for MAI's verifier."""
from copy import deepcopy
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest

from mtb.catalog import MUSIC, SONORA
from mtb.runtime.rules import one_playlist

RULE = Path(__file__).resolve().parents[1] / 'mtb/templates/rules/music-mirror.py'
JUDGE = runpy.run_path(str(RULE))['judge']
NETEASE = 'appsim/netease-cloud-music'
FILE = 'files/playlists.json'


class MusicMirrorTest(unittest.TestCase):
    def setUp(self):
        plan = dict(id=SONORA, mai_task='T03_like_current')

        def grade(app, files, task, snapshot, answer=None):
            self.assertEqual((app, task), (plan, 'T03_like_current'))
            return {'passed': snapshot['likes'] == ['previous', 'current']}

        self.bridge = SimpleNamespace(SPEC=dict(apps=[plan], parameter='Trip'),
                                      grade_mai=grade, host_files=lambda app, cache: {},
                                      one_playlist=one_playlist)
        self.before = {
            SONORA: dict(state=dict(derived=dict(nowPlaying='Blue Sky')), likes=['previous']),
            MUSIC: dict(playlists=[dict(id=1, user_id=1, name='Old')]),
            NETEASE: {FILE: [dict(playlistId=str(i), playlistName=str(i), songIds=['a'], songCount=1)
                             for i in range(14)]},
        }
        self.after = deepcopy(self.before)
        self.after[SONORA]['likes'].append('current')
        self.after[MUSIC]['playlists'].append(dict(id=2, user_id=1, name='Trip Blue Sky'))
        self.after[NETEASE][FILE].append(dict(playlistId='new', playlistName='Trip Blue Sky',
                                             songIds=[], songCount=0))

    def grade(self):
        return JUDGE(self.before, self.after, None, self.bridge, None)

    def test_exact_title_uses_prefix_and_initial_song(self):
        self.assertTrue(all(self.grade().values()))
        self.after[SONORA]['state']['derived']['nowPlaying'] = 'Next'
        self.bridge.SPEC['parameter'] = 'On tour'
        self.assertFalse(self.grade()['digiworld_playlist'])
        self.assertFalse(self.grade()['netease_correct_title'])
        self.after[MUSIC]['playlists'][-1]['name'] = 'On tour Blue Sky'
        self.after[NETEASE][FILE][-1]['playlistName'] = 'On tour Blue Sky'
        self.assertTrue(all(self.grade().values()))

    def test_each_action_required(self):
        for app in self.before:
            with self.subTest(app=app):
                after = {**self.after, app: self.before[app]}
                self.assertFalse(all(JUDGE(self.before, after, None, self.bridge, None).values()))
        self.after[SONORA]['likes'].append('wrong')
        self.assertFalse(self.grade()['liked_only_current'])

    def test_incorrect_names_owners_contents_and_extra_playlists_fail(self):
        digi = self.after[MUSIC]['playlists']
        netease = self.after[NETEASE][FILE]
        for row, field, bad, check in [
            (digi[-1], 'user_id', 2, 'digiworld_playlist'),
            (digi[-1], 'name', 'Blue Sky', 'digiworld_playlist'),
            (digi[0], 'name', 'Changed', 'digiworld_playlist'),
            (netease[-1], 'playlistName', 'Trip Blue Sky ', 'netease_correct_title'),
            (netease[-1], 'songIds', ['extra'], 'netease_empty'),
            (netease[-1], 'songCount', 1, 'netease_empty'),
            (netease[0], 'songIds', ['changed'], 'netease_old_playlists_unchanged'),
        ]:
            with self.subTest(check=check, field=field):
                original, row[field] = row[field], bad
                self.assertFalse(self.grade()[check])
                row[field] = original
        netease.append(dict(netease[-1], playlistId='extra'))
        self.assertFalse(self.grade()['netease_one_new_playlist'])

    def test_bad_evidence_and_preexisting_goals_are_invalid(self):
        for row, field, bad in [
            (self.before[SONORA], 'likes', ['previous', 'current']),
            (self.before[SONORA]['state']['derived'], 'nowPlaying', None),
            (self.before[MUSIC]['playlists'][0], 'name', 'Trip Blue Sky'),
            (self.before[NETEASE][FILE][0], 'playlistName', 'Trip Blue Sky'),
            (self.after[NETEASE][FILE][-1], 'playlistId', '0'),
            (self.after[NETEASE][FILE][-1], 'songCount', False),
            (self.after[NETEASE][FILE][-1], 'songIds', 'not a list'),
        ]:
            with self.subTest(field=field, bad=bad):
                original, row[field] = row[field], bad
                with self.assertRaises(ValueError):
                    self.grade()
                row[field] = original
        del self.after[NETEASE][FILE]
        with self.assertRaises(ValueError):
            self.grade()
