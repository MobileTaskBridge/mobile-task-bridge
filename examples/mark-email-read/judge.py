def judge(before, after, answer, bridge, cache):
    """Only check message identity, folders and read flags. Never expose message bodies."""
    app = 'digiworld/email'
    query = 'rows:emails:id,subject,unread,read,folder'

    def index(snapshot):
        result = {}
        for row in snapshot[app][query]:
            key = row['id']
            if key in result or type(key) is not int:
                raise ValueError('Malformed email ID')
            if (row['read'], row['unread']) not in ((0, 1), (1, 0)):
                raise ValueError('Inconsistent read flags')
            result[key] = (row['folder'], row['subject'], row['read'])
        return result

    old, new = index(before), index(after)
    target = 10025
    folder, title, read = old[target]
    if folder != 'inbox' or not title.startswith('Call for artists') or read != 0:
        raise ValueError('Wrong seed or the selected message is already read')
    return {
        'target_now_read': new.get(target) == (folder, title, 1),
        'others_unchanged': {k: v for k, v in old.items() if k != target}
                            == {k: v for k, v in new.items() if k != target},
    }
