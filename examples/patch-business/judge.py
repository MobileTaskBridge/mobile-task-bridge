def judge(before, after, answer, bridge, cache):
    """Check saved results. The same result created by hand is also accepted."""
    from collections import Counter

    def notes(snapshot):
        state = snapshot['mobilegym-plusplus/notes']['app']
        entries = {n['id']: n for n in state['notes']}
        if len(entries) != len(state['notes']) or not all(entries):
            raise ValueError('Missing or duplicate note IDs')
        return state, entries

    original, old = notes(before)
    final, new = notes(after)
    wanted = []
    for title in ('Park day', 'Rain plan'):
        rows = [n for n in old.values() if n['title'] == title]
        if len(rows) != 1:
            raise ValueError('Ambiguous or missing source note')
        wanted.append((title + ' (copy)', rows[0]['content'], rows[0]['folderId']))
    additions = [n for key, n in new.items() if key not in old]
    return {
        'originals_unchanged': all(new.get(k) == n for k, n in old.items()),
        'same_text_and_folders': Counter((n['title'], n['content'], n['folderId']) for n in additions) == Counter(wanted),
        'copies_visible': bool(additions) and all(
            not (n.get('locked') or n.get('isPrivate') or n.get('trashedAt') is not None) for n in additions
        ),
        'todos_unchanged': original['todos'] == final['todos'],
    }
