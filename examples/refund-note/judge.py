def judge(before, after, answer, bridge, cache):
    """Check the bill query, the source record and the single new note on all three builds."""
    from decimal import Decimal

    families = ('mobilegym', 'mobilegym-plusplus', 'foldmobilegym')
    source, = (key for key in before if key in {f + '/alipay' for f in families})
    dest, = (key for key in before if key in {f + '/notes' for f in families})
    if set(before) != {source, dest} or before.keys() != after.keys():
        raise ValueError('Expected one supported Alipay and one Notes app')

    def rows(items, strings):
        if not isinstance(items, list):
            raise ValueError('Missing records')
        result = {}
        for row in items:
            if not all(isinstance(row[k], str) for k in ('id', *strings)):
                raise ValueError('Invalid record')
            if not row['id'] or row['id'] in result:
                raise ValueError('Empty or duplicate ID')
            result[row['id']] = row
        return result

    def inspect(snapshot):
        for key in (source, dest):
            ref = key.split('/')[1]
            bridge.check_mobilegym_snapshot(dict(id=key, ref=ref, gym_family=key.split('/')[0]), snapshot[key])
        pay = snapshot[source]['app']
        bills = rows(pay['transferRecords'], ('kind', 'displayTitle'))
        history = pay['billSearchHistory']
        if not isinstance(history, list) or not all(isinstance(s, str) and s.strip() for s in history):
            raise ValueError('Invalid bill search history')
        for bill in bills.values():
            if type(bill['delta']) not in (int, float) or not Decimal(str(bill['delta'])).is_finite():
                raise ValueError('Invalid transaction amount')
        notes = rows(snapshot[dest]['app']['notes'], ('title', 'content', 'folderId'))
        return bills, history, notes

    bills, old_history, notes = inspect(before)
    current, searches, final = inspect(after)
    if len(bills) != 62 or set(notes) != {f'xn_{n}' for n in range(1, 6)} or old_history:
        raise ValueError('Unexpected initial dataset or prior query')
    if any(r['title'] == 'GitHub' for r in notes.values()):
        raise ValueError('Target title already exists')
    candidates = [r for r in bills.values() if r['kind'] == 'refund' and
                  r['displayTitle'] == '退款-GitHub学生认证指导']
    if len(candidates) != 1:
        raise ValueError('Expected a unique refund')
    amount = Decimal(str(candidates[0]['delta']))
    if amount <= 0 or amount != amount.quantize(Decimal('0.01')):
        raise ValueError('Expected a positive refund in whole cents')
    added = final.keys() - notes.keys()
    note = final[next(iter(added))] if len(added) == 1 else None
    return {
        'searched_bills': any(q.strip().casefold() == 'github' for q in searches),
        'bills_unchanged': bills == current,
        'one_new_active_note': note is not None and note.get('trashedAt') is None,
        'title': note is not None and note['title'] == 'GitHub',
        'refund_amount_only': note is not None and note['content'] == format(amount, '.2f')
                              and not any(note.get(k) for k in ('hasImage', 'images', 'hasVoice', 'checklist')),
        'other_notes_unchanged': all(final.get(k) == v for k, v in notes.items()),
    }
