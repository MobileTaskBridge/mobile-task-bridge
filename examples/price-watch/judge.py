def judge(before, after, answer, bridge, cache):
    """The fixed Amazon release exposes cart changes but no product view log."""
    amazon = 'appsim/amazon'
    notes = 'mobilegym-plusplus/notes'
    model = 'Sony WH-1000XM5'
    # Read from the black model's listing on the pinned version, not the submitted note.
    listed = '399.99 USD'

    def inspect(snapshot):
        if set(snapshot) != {amazon, notes}:
            raise ValueError('Expected Amazon and Notes')
        cart = bridge.cart_counts(snapshot[amazon])
        bridge.check_mobilegym_snapshot(dict(id=notes, ref='notes'), snapshot[notes])
        rows = snapshot[notes]['app']['notes']
        if not isinstance(rows, list):
            raise ValueError('Missing note list')
        items = {}
        for n in rows:
            if not all(isinstance(n[k], str) for k in ('id', 'title', 'content', 'folderId')):
                raise ValueError('Malformed note')
            if not n['id'] or n['id'] in items:
                raise ValueError('Empty or duplicate note ID')
            items[n['id']] = n
        return cart, items

    cart, old = inspect(before)
    current, new = inspect(after)
    if len(cart) != 12 or sum(cart.values()) != 13 or not old or any(n['title'] == model for n in old.values()):
        raise ValueError('Expected the unmodified shopping cart and no existing price note')
    added = new.keys() - old.keys()
    note = new[next(iter(added))] if len(added) == 1 else None
    return {
        'cart_unchanged': cart == current and before[amazon]['files/cart_data.json'] == after[amazon]['files/cart_data.json'],
        'other_notes_preserved': all(new.get(key) == row for key, row in old.items()),
        'one_new_active_note': note is not None and note.get('trashedAt') is None,
        'model': note is not None and note['title'] == model,
        'price_and_currency': note is not None and note['content'] == listed,
        'plain_text': note is not None and not any(note.get(k) for k in ('hasImage', 'images', 'hasVoice', 'checklist')),
    }
