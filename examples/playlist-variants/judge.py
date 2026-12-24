def judge(before, after, answer, bridge, cache):
    """Grade the same request on two different mock implementations."""
    gym = 'mobilegym-plusplus/wangyiyun'
    sim = 'appsim/netease-cloud-music'
    if len(before) != 1 or before.keys() != after.keys() or not set(before) <= {gym, sim}:
        raise ValueError('Select one supported NetEase Cloud Music implementation')
    key = next(iter(before))
    title = 'MTBTrial'

    def index(snapshot):
        state = snapshot[key]
        if key == gym:
            payload = state['app']
            rows = payload['playlists']
            owner = payload['session']['nick']
            if payload['session']['loggedIn'] is not True or not isinstance(owner, str) or not owner.strip():
                raise ValueError('Expected a signed-in mock session')
            identifier, name = 'id', 'title'
        else:
            rows = state['files/playlists.json']
            owner = None  # AppSim has no ownership column in this file.
            identifier, name = 'playlistId', 'playlistName'
        if not isinstance(rows, list):
            raise ValueError('Expected a playlist list')
        parsed = {}
        for row in rows:
            item = row[identifier]
            if (not isinstance(item, str) or not item or item in parsed or not isinstance(row[name], str)
                    or not isinstance(row['songIds'], list) or not all(isinstance(v, str) for v in row['songIds'])):
                raise ValueError('Malformed playlist or duplicate ID')
            if key == sim and (type(row['songCount']) is not int or row['songCount'] < 0):
                raise ValueError('Missing song count')
            parsed[item] = row
        return parsed, name, owner

    old, name, owner = index(before)
    new, _, current = index(after)
    if (len(old) != (15 if key == gym else 14) or owner != current or
            any(p[name] == title for p in old.values())):
        raise ValueError('Wrong initial dataset or changed user')
    added = new.keys() - old.keys()
    item = new[next(iter(added))] if len(added) == 1 else None
    checks = {
        'only_one_new_playlist': len(added) == 1,
        'correct_title': item is not None and item[name] == title,
        'empty': item is not None and not item['songIds'] and (key == gym or item['songCount'] == 0),
        'old_playlists_unchanged': all(new.get(k) == row for k, row in old.items()),
    }
    if key == gym:
        checks['belongs_to_current_user'] = item is not None and item['mine'] is True and item['creator'] == owner
    return checks
