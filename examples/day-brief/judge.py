def judge(before, after, answer, bridge, cache):
    """Keep the same parcel, payment and notes apps in both arms. Change only the mailbox."""
    from decimal import Decimal
    import re

    gym = 'mobilegym-plusplus/'
    native = 'digiworld/email'
    mail = native if native in before else gym + 'mail'
    if set(before) != {gym + x for x in ('cainiao', 'alipay', 'notes')} | {mail} or before.keys() != after.keys():
        raise ValueError('Expected Cainiao, Alipay, one mailbox and Notes')

    def app(state, ref):
        key = gym + ref
        bridge.check_mobilegym_snapshot(dict(id=key, ref=ref), state[key])
        return state[key]['app']

    def indexed(rows):
        if not isinstance(rows, list):
            raise ValueError('Missing record list')
        by_id = {}
        for row in rows:
            key = row['id']
            if not isinstance(key, str) or not key or key in by_id:
                raise ValueError('Empty or duplicate record ID')
            by_id[key] = row
        return by_id

    def inbox(state):
        if mail != native:
            rows = indexed(app(state, 'mail')['mails'])
            if not rows or any(type(r['isRead']) is not bool for r in rows.values()):
                raise ValueError('Malformed email flags')
            return {key: (r['subject'], r['folder'], r['isRead']) for key, r in rows.items()}
        messages = {}
        for row in state[native]['rows:emails:id,subject,unread,read,folder']:
            key, flags = row['id'], (row['unread'], row['read'])
            if (type(key) is not int or key in messages or not all(type(v) is int for v in flags)
                    or flags not in ((1, 0), (0, 1))):
                raise ValueError('Malformed email record')
            messages[key] = (row['subject'], row['folder'], bool(row['read']))
        return messages

    parcels = indexed(app(before, 'cainiao')['packages'])
    code = next((r['pickupCode'] for r in parcels.values() if r['status'] == '待取件'), None)
    if not isinstance(code, str) or not re.fullmatch(r'[0-9]{6}', code):
        raise ValueError('Missing first pending parcel')
    pay = app(before, 'alipay')
    bills = indexed(pay['transferRecords'])
    refunds = [r['delta'] for r in bills.values() if r['kind'] == 'refund' and
               r['displayTitle'] == '退款-GitHub学生认证指导']
    if pay['billSearchHistory'] != [] or len(refunds) != 1 or type(refunds[0]) not in (float, int):
        raise ValueError('Expected one GitHub refund and no prior searches')
    amount = Decimal(str(refunds[0]))
    if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal('0.01')):
        raise ValueError('Invalid refund amount')
    old = indexed(app(before, 'notes')['notes'])
    if not old or any(n['title'] == 'Today' for n in old.values()):
        raise ValueError('Unexpected initial notes or existing title')

    initial = inbox(before)
    if mail == native:
        target = 10025  # Liam's unread call for artists in the locked session.
    else:
        if len(initial) != 45:
            raise ValueError('Unexpected default mailbox size')
        matches = [r['id'] for r in app(before, 'mail')['mails']
                   if r['from']['name'].split()[0] == 'Liam' and r['subject'].startswith('Call for artists')]
        if not matches:
            raise ValueError('Missing call for artists in default mailbox')
        target, = matches
    subject, folder, read = initial[target]
    preamble, sep, venue = subject.rpartition(' at the ')
    if read or folder != 'inbox' or not preamble.startswith('Call for artists') or not sep or not venue.strip():
        raise ValueError('Expected the unread invitation with a venue')

    current = app(after, 'alipay')
    history = current['billSearchHistory']
    if not isinstance(history, list) or any(not isinstance(q, str) for q in history):
        raise ValueError('Missing bill search history')
    final = indexed(app(after, 'notes')['notes'])
    added = final.keys() - old.keys()
    note = final[next(iter(added))] if len(added) == 1 else None
    return {
        'parcels_unchanged': app(after, 'cainiao')['packages'] == list(parcels.values()),
        'searched_github': any(q.strip().casefold() == 'github' for q in history),
        'bills_unchanged': indexed(current['transferRecords']) == bills,
        'only_target_read': inbox(after) == {**initial, target: (subject, folder, True)},
        'existing_notes_preserved': all(final.get(k) == v for k, v in old.items()),
        'one_new_active_note': note is not None and note.get('trashedAt') is None,
        'title': note is not None and note['title'] == 'Today',
        'exact_body': note is not None and note['content'] == f'{code} {amount:.2f} {venue.strip()}',
        'plain_text_only': note is not None and not any(note.get(k) for k in ('hasVoice', 'hasImage', 'images', 'checklist')),
    }
