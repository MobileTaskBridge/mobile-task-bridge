def judge(before, after, answer, bridge, cache):
    """The requested count is fixed by the approved instruction, never by what happens to be available."""
    import re
    instructions = {
        '我要去拿快递。帮我把菜鸟首页从上到下前两个待取包裹的取件码存到一条新笔记里，标题用 Pickup，正文只放两个取件码，中间空一格。不要改包裹或已有笔记。': 2,
        '我要去拿快递。帮我把菜鸟首页第一个待取包裹的取件码存到一条新笔记里，标题用 Pickup，正文只放取件码。不要改包裹或已有笔记。': 1,
    }
    count = instructions.get(bridge.SPEC['task'])
    if not count:
        raise ValueError('This rule only covers the two reviewed instructions')
    scale, plus, dest = 'scalewob/cainiao', 'mobilegym-plusplus/cainiao', 'mobilegym-plusplus/notes'
    source, = (k for k in before if k in (scale, plus))
    if set(before) != {source, dest} or before.keys() != after.keys():
        raise ValueError('Expected just Cainiao and Notes')

    def records(rows, required):
        if not isinstance(rows, list):
            raise ValueError('Expected a list of records')
        result = {}
        for row in rows:
            if (not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in ['id', *required])
                    or not row['id'] or row['id'] in result):
                raise ValueError('Malformed row or duplicate identifier')
            result[row['id']] = row
        return result

    def inspect(evidence):
        bridge.check_mobilegym_snapshot({'ref': 'notes'}, evidence[dest])
        app = evidence[source]['app']
        if source == scale:
            if evidence[source]['ref'] != 'cainiao':
                raise ValueError('Unexpected ScaleWoB page')
            parcels = records(app['local:cainiao_v5_data_enriched']['parcels'], ['status', 'direction'])
        else:
            bridge.check_mobilegym_snapshot({'ref': 'cainiao'}, evidence[source])
            parcels = records(app['packages'], ['status'])
        notes = records(evidence[dest]['app']['notes'], ['title', 'content', 'folderId'])
        return parcels, notes

    parcels, initial = inspect(before)
    current, final = inspect(after)
    waiting = [p for p in parcels.values() if p['status'] == '待取件'
               and (source == plus or p['direction'] == 'incoming')]
    if len(waiting) < count:
        raise ValueError('Insufficient pending pickups for this instruction')
    codes = [p['code' if source == scale else 'pickupCode'] for p in waiting[:count]]
    if any(not isinstance(x, str) or not re.fullmatch(r'[0-9]+(?:-[0-9]+)*', x) for x in codes):
        raise ValueError('Missing or unusable pickup code')
    if len(set(codes)) != count or not initial or any(n['title'] == 'Pickup' for n in initial.values()):
        raise ValueError('Unexpected baseline for pickup note')
    added = final.keys() - initial.keys()
    note = final[next(iter(added))] if len(added) == 1 else None
    return {
        'unchanged_parcels': list(parcels.values()) == list(current.values()),
        'existing_notes_preserved': all(final.get(k) == v for k, v in initial.items()),
        'one_new_active_note': note is not None and note.get('trashedAt') is None,
        'title': note is not None and note['title'] == 'Pickup',
        'exact_codes_in_order': note is not None and note['content'] == ' '.join(codes),
        'plain_text_only': note is not None and not any(note.get(k) for k in
                                                        ('hasImage', 'images', 'hasVoice', 'checklist')),
    }
