"""Exercise the playlist judge against altered copies of the live snapshots, entirely offline."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def variations(sample, gym):
    key, = sample['before']
    def rows(data, phase='after'):
        states = data[phase][key]
        return states['app']['playlists'] if gym else states['files/playlists.json']

    uid = 'id' if gym else 'playlistId'
    name = 'title' if gym else 'playlistName'
    previous = {item[uid] for item in rows(sample, 'before')}
    added, = [item for item in rows(sample) if item[uid] not in previous]
    yield 'control', sample, 'pass'
    for label in ['extra', 'renamed_old', 'removed_old', 'nonempty', 'duplicate_id', 'missing_state',
                  'stale_seed'] + (['other_owner', 'other_process'] if gym else []):
        data = copy.deepcopy(sample)
        items = rows(data)
        old = next(v for v in items if v[uid] in previous)
        new = next(v for v in items if v[uid] == added[uid])
        if label == 'extra':
            items.append({**new, uid: 'extra_copy'})
        elif label == 'renamed_old':
            old[name] += '_changed'
        elif label == 'removed_old':
            items.remove(old)
        elif label == 'nonempty':
            new['songIds'].append('extra')
            if not gym:
                new['songCount'] = 1
        elif label == 'duplicate_id':
            new[uid] = old[uid]
        elif label == 'missing_state':
            data['after'].clear()
        elif label == 'stale_seed':
            rows(data, 'before')[0][name] = new[name]
        elif label == 'other_owner':
            new['creator'] = 'other'
        elif label == 'other_process':
            data['after'][key]['epoch'] = 'restarted'
        invalid = label in {'duplicate_id', 'missing_state', 'stale_seed', 'other_process'}
        yield label, data, 'invalid' if invalid else 'fail'


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('path', type=Path, help='Private --output folder from check_playlist_android.py')
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        path = Path(folder) / 'altered.json'
        for variant in ('appsim', 'mobilegym'):
            source = args.path.resolve() / variant
            sample = json.loads((source / 'positive.json').read_bytes())
            for change, altered, expected in variations(sample, variant == 'mobilegym'):
                path.write_text(json.dumps(altered), encoding='utf-8')
                result = subprocess.run([sys.executable, '-B', source / 'evaluator.py', '--replay', path],
                                        stdout=subprocess.PIPE, timeout=40)
                status = json.loads(result.stdout)['status']
                if status != expected or result.returncode != {'pass': 0, 'fail': 1, 'invalid': 2}[expected]:
                    raise RuntimeError(f'Unexpected score for {variant} {change} = {status}')
                print(json.dumps(dict(case=variant, change=change, observed=status, expected=expected)))


if __name__ == '__main__':
    main()
