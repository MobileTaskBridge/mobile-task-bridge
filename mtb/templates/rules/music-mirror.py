def judge(before, after, answer, bridge, cache):
    sonora = 'maigym/sonora_music'
    music = 'digiworld/music'
    netease = 'appsim/netease-cloud-music'
    plan = next(p for p in bridge.SPEC['apps'] if p['id'] == sonora)
    task_id = plan['mai_task']
    song = before[sonora]['state']['derived']['nowPlaying']
    prefix = bridge.SPEC['parameter']
    if (task_id != 'T03_like_current' or not isinstance(song, str) or not song.strip()
            or not isinstance(prefix, str) or not prefix.strip()):
        raise ValueError('Expected the Sonora like task, an initial song and a playlist prefix')
    title = prefix + ' ' + song
    files = bridge.host_files(plan, cache)
    if bridge.grade_mai(plan, files, task_id, before[sonora])['passed']:
        raise ValueError('MAI task was already satisfied at initialization')
    liked = bridge.grade_mai(plan, files, task_id, after[sonora], answer)['passed']

    def index(snapshot):
        rows = snapshot[netease].get('files/playlists.json')
        if not isinstance(rows, list):
            raise ValueError('Expected the NetEase playlist file')
        playlists = {}
        for row in rows:
            key = row['playlistId']
            if (not isinstance(key, str) or not key or key in playlists
                    or not isinstance(row['playlistName'], str)
                    or not isinstance(row['songIds'], list) or not all(isinstance(v, str) for v in row['songIds'])
                    or type(row['songCount']) is not int or row['songCount'] < 0):
                raise ValueError('Malformed NetEase playlist or duplicate ID')
            playlists[key] = row
        return playlists

    old, new = index(before), index(after)
    if len(old) != 14 or any(row['playlistName'] == title for row in old.values()):
        raise ValueError('Expected seeded NetEase state without the requested playlist')
    added = new.keys() - old.keys()
    item = new[next(iter(added))] if len(added) == 1 else None
    return {
        'liked_only_current': liked,
        'digiworld_playlist': bridge.one_playlist(before[music], after[music], title),
        'netease_one_new_playlist': len(added) == 1,
        'netease_correct_title': item is not None and item['playlistName'] == title,
        'netease_empty': item is not None and not item['songIds'] and item['songCount'] == 0,
        'netease_old_playlists_unchanged': all(new.get(k) == row for k, row in old.items()),
    }
