def judge(before, after, answer, bridge, cache):
    import re

    src = before['mobilegym-plusplus/spotify']['app']
    key = 'mobilegym-plusplus/wangyiyun'
    start, end = before[key]['app'], after[key]['app']
    track = src['currentTrack']
    if src['isPlaying'] is not False or not track:
        raise ValueError('Expected one paused Spotify track')
    title, artist = track['title'], track['artist']
    if not title.strip() or not artist.strip() or not re.fullmatch(r'\d+:[0-5]\d', track['duration']):
        raise ValueError('Missing recording metadata')
    minutes, seconds = map(int, track['duration'].split(':'))
    length = minutes * 60 + seconds

    def by_id(rows):
        if not isinstance(rows, list):
            raise ValueError('Expected a list')
        result = {row['id']: row for row in rows}
        if len(result) != len(rows) or any(not isinstance(i, str) or not i for i in result):
            raise ValueError('Ambiguous identifiers')
        return result

    catalog = by_id(start['songs'])
    if by_id(end['songs']) != catalog:
        raise ValueError('Song metadata changed')
    artists = by_id(start['artists'])
    matches = [s for s in catalog.values() if s['title'] == title and s['artist'] == artist
               and not s.get('sub') and s['durationSec'] == length]
    if len(matches) != 1 or artists[matches[0]['artistId']]['name'] != artist:
        raise ValueError('Expected a unique matching recording')
    target = matches[0]['id']
    versions = {sid for sid, song in catalog.items() if sid != target and
                (song['title'] == title or song['title'].startswith(title + ' ('))}

    def ids(items):
        if not isinstance(items, list) or len(set(items)) != len(items) or not set(items) <= catalog.keys():
            raise ValueError('Invalid song IDs')
        return set(items)

    def favorites(app):
        owner = app['session']
        if owner['loggedIn'] is not True or not owner['nick'].strip():
            raise ValueError('No active listener')
        lists = by_id(app['playlists'])
        liked = [p for p in lists.values() if p.get('isLiked') is True]
        if len(liked) != 1:
            raise ValueError('Missing or ambiguous built-in favorites')
        p = liked[0]
        if p['mine'] is not True or p['creator'] != owner['nick'] or p['title'] != '我喜欢的音乐':
            raise ValueError('Could not identify the listener’s favorites')
        return p['id'], ids(app['likedSongIds']), ids(p['songIds'])

    old_id, old_hearts, old_list = favorites(start)
    new_id, hearts, songs = favorites(end)
    if old_hearts != old_list or target in old_hearts:
        raise ValueError('Inconsistent or already completed initial state')
    return {
        'same_listener_and_system_playlist': (
            old_id == new_id and start['session']['nick'] == end['session']['nick']),
        'new_heart_for_matching_recording': target in hearts - old_hearts,
        'added_to_my_liked_music': target in songs - old_list,
        'no_new_cover_or_other_version': not (versions & ((hearts - old_hearts) | (songs - old_list))),
    }
