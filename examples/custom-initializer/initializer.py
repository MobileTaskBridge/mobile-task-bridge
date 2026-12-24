TARGETS = {
    'mobilegym-plusplus/spotify': '2d9e93c139977f4809c65f9b',
    'mobilegym-plusplus/wangyiyun': '44ebf39656da8d9da04f1fa8',
}


def initialize(app_id, before, ctx):
    # Fictional recordings. The two players intentionally use unrelated IDs.
    recordings = [
        ('Copper Sky', 'Juno Moss', 'Replays', 205, '翻唱'),
        ('Copper Sky (Live)', 'Mira Vale', 'Night Hall', 249, ''),
        ('Quiet Arc', 'Mira Vale', 'East Shore', 215, ''),
        ('Copper Sky', 'Mira Vale', 'East Shore', 205, ''),
    ]
    state = before['app']
    if app_id == 'mobilegym-plusplus/spotify':
        title, artist, _, seconds, _ = recordings[-1]
        paused = dict(id='sp-91', title=title, artist=artist, cover='',
                      duration=f'{seconds // 60}:{seconds % 60:02d}')
        return ctx.seed(dict(currentTrack=paused, isPlaying=False,
                             queue=[paused, *state['queue']],
                             recentPlays=[paused, *state['recentPlays']]))

    songs, albums, artists = [], {}, {}
    for index, (title, artist, album, seconds, sub) in enumerate(recordings, 1):
        sid = f'wy-{index}'
        seed = f'cover{index}'
        singer = artists.setdefault(artist, dict(
            id=f'singer-{len(artists)}', name=artist, seed=seed, fans='123',
            followed=False, hotSongIds=[], albumIds=[], noteIds=[]))
        release = albums.setdefault(album, dict(
            id=f'release-{len(albums)}', title=album, artist=artist, artistId=singer['id'],
            seed=seed, date='2025.2.6', desc='', songIds=[], collectCount=7))
        singer['hotSongIds'].append(sid)
        if release['id'] not in singer['albumIds']:
            singer['albumIds'].append(release['id'])
        release['songIds'].append(sid)
        songs.append(dict(id=sid, title=title, artist=artist, artistId=singer['id'],
                          album=album, albumId=release['id'], sub=sub, seed=release['seed'],
                          tags=[], durationSec=seconds, likeW='26', commentW='3',
                          lyrics=['♪']))
    # The stock results view offers the first eight songs. Leave all likes,
    # playlists, playback, search history and original songs untouched.
    return ctx.seed(dict(songs=songs + state['songs'],
                         albums=state['albums'] + list(albums.values()),
                         artists=state['artists'] + list(artists.values())))
