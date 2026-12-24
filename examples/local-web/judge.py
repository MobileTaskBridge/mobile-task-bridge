def judge(before, after, answer, bridge, cache):
    def parcels(state):
        items = state['local/parcel-desk']['app']['parcels']
        if not isinstance(items, list) or not items:
            raise ValueError('Missing parcels')
        by_id = {}
        for row in items:
            key = row['id']
            if not key or key in by_id or type(row['collected']) is not bool:
                raise ValueError('Invalid parcel record')
            by_id[key] = row
        return by_id

    original, current = parcels(before), parcels(after)
    target = original.pop('A27')
    if target['location'] != 'North lobby' or target['collected'] or not original:
        raise ValueError('Expected pending A27 and other parcels')
    return {
        'target_collected': current.pop('A27', None) == dict(target, collected=True),
        'other_parcels_unchanged': current == original
    }
