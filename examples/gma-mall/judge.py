def judge(before, after, answer, bridge, cache):
    """Check both the catalog product and the exact variant in the active cart."""
    start, end = before['gma/mall'], after['gma/mall']
    if start['cart'] or start['orders']:
        raise ValueError('Expected an empty cart and no orders')
    expected = {'product': 94, 'sku': 291, 'name': 'iPhone 17 Pro', 'quantity': 2}
    return {'two_phones_only': end['cart'] == [expected], 'no_order': end['orders'] == 0}
