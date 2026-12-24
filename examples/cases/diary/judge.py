def judge(before, after, answer, bridge, cache):
    def read(snapshot):
        state = snapshot['maigym/sonora_music']['state']
        likes = state['liked']
        if (not isinstance(likes, list) or not all(isinstance(i, str) and i for i in likes)
                or len(set(likes)) != len(likes) or state['derived']['likedCount'] != len(likes)):
            raise ValueError('Invalid liked track IDs')
        rows = snapshot['mobilegym-plusplus/notes']['app']['notes']
        if not isinstance(rows, list):
            raise ValueError('Invalid notes collection')
        notes = {}
        for row in rows:
            key = row['id']
            if (not isinstance(key, str) or not key or key in notes
                    or not all(isinstance(row[field], str) for field in ('title', 'content', 'folderId'))
                    or not isinstance(row['updatedAt'], (int, float))):
                raise ValueError('Incomplete or duplicate note')
            notes[key] = row
        return notes, set(likes)

    old, liked = read(before)
    final, current_likes = read(after)
    track = before['maigym/sonora_music']['state']['derived']['nowPlaying']
    if (not isinstance(track, str) or not track.strip()
            or set(old) != {'xn_1', 'xn_2', 'xn_3', 'xn_4', 'xn_5'}
            or liked != {'t_03', 't_16', 't_24'}):
        raise ValueError('Unexpected starting data')
    added = final.keys() - old.keys()
    note = final[next(iter(added))] if len(added) == 1 else None
    return {
        'one_new_note': len(added) == 1,
        'active': note is not None and note.get('trashedAt') is None,
        'title': note is not None and note['title'] == 'Now Playing',
        'track_only': note is not None and note['content'] == track and not any(
            note.get(k) for k in ('hasImage', 'images', 'hasVoice', 'checklist')),
        'old_notes_unchanged': all(final.get(k) == row for k, row in old.items()),
        'liked_songs_unchanged': liked == current_likes,
    }
