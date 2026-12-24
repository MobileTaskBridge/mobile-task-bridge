def judge(before, after, answer, bridge, cache):
    """Read each requested value from its source, then check one exact, new note."""
    from decimal import Decimal
    import re

    preset = bridge.SPEC['example']
    title = bridge.SPEC['parameter']
    pickup = 'mobilegym-plusplus/cainiao'
    bills = 'mobilegym/alipay'
    mail = 'digiworld/email'
    notes = 'foldmobilegym/notes'
    expected = []
    checks = {}

    def records(rows, required):
        if not isinstance(rows, list):
            raise ValueError('Missing rows')
        result = {}
        for row in rows:
            if not all(isinstance(row[k], str) for k in ('id', *required)) or not row['id'] or row['id'] in result:
                raise ValueError('Malformed or duplicate record')
            result[row['id']] = row
        return result

    def snapshots(key):
        for state in (before[key], after[key]):
            family, ref = key.split('/')
            bridge.check_mobilegym_snapshot(dict(id=key, ref=ref, gym_family=family), state)
            yield state['app']

    if preset in ('pickup-log', 'day-brief'):
        old, new = (records(app['packages'], ('status',)) for app in snapshots(pickup))
        code = next((p['pickupCode'] for p in old.values() if p['status'] == '待取件'), None)
        if not isinstance(code, str) or not re.fullmatch(r'[0-9]{6}', code):
            raise ValueError('Expected a pending pickup with a six-digit code')
        expected.append(code)
        checks['parcels_unchanged'] = list(old.values()) == list(new.values())

    if preset in ('refund-log', 'day-brief'):
        start, end = snapshots(bills)
        old, new = (records(s['transferRecords'], ('kind', 'displayTitle')) for s in (start, end))
        matches = [r for r in old.values() if r['kind'] == 'refund' and
                   r['displayTitle'] == '退款-GitHub学生认证指导']
        if len(matches) != 1 or start['billSearchHistory'] != []:
            raise ValueError('Expected a unique initial refund and no prior bill searches')
        value = matches[0]['delta']
        if type(value) not in (int, float):
            raise ValueError('Missing refund amount')
        amount = Decimal(str(value))
        if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal('0.01')):
            raise ValueError('Invalid refund amount')
        history = end['billSearchHistory']
        if not isinstance(history, list) or not all(isinstance(s, str) for s in history):
            raise ValueError('Missing bill search evidence')
        expected.append(format(amount, '.2f'))
        checks['searched_github'] = any(s.strip().casefold() == 'github' for s in history)
        checks['bills_unchanged'] = old == new

    if preset == 'day-brief':
        def inbox(snapshot):
            result = {}
            for row in snapshot[mail]['rows:emails:id,subject,unread,read,folder']:
                key = row['id']
                if type(key) is not int or key in result or (row['read'], row['unread']) not in ((0, 1), (1, 0)):
                    raise ValueError('Invalid email metadata')
                result[key] = (row['subject'], row['folder'], row['read'])
            return result

        original, current = inbox(before), inbox(after)
        target = 10025
        subject, folder, read = original[target]
        opening, sep, venue = subject.rpartition(' at the ')
        if folder != 'inbox' or read or not opening.startswith('Call for artists') or not sep or not venue.strip():
            raise ValueError('Expected the original unread call for artists with a venue')
        expected.append(venue.strip())
        checks['only_target_read'] = current == {**original, target: (subject, folder, 1)}

    initial, final = (records(app['notes'], ('title', 'content', 'folderId')) for app in snapshots(notes))
    if not expected or not title or not initial or any(n['title'] == title for n in initial.values()):
        raise ValueError('Missing source values, unexpected notes seed or title already in use')
    added = final.keys() - initial.keys()
    note = final[next(iter(added))] if len(added) == 1 else None
    checks.update(
        existing_notes_preserved=all(final.get(k) == v for k, v in initial.items()),
        one_new_active_note=note is not None and note.get('trashedAt') is None,
        title=note is not None and note['title'] == title,
        exact_body=note is not None and note['content'] == ' '.join(expected),
        plain_text_only=note is not None and not any(note.get(k) for k in
                                                   ('hasImage', 'images', 'hasVoice', 'checklist')),
    )
    return checks
