def judge(before, after, answer, bridge, cache):
    """Match the restaurant, SKU and quantity on the seeded owner's server-side cart."""
    start, end = before['gma/meituan'], after['gma/meituan']
    if start['cart'] or start['orders']:
        raise ValueError('Expected the empty GMA cart and order history')
    items = [(r['restaurant_id'], r['sku_id'], r['num']) for r in end['cart']]
    return {'only_french_fries_trio': items == [(36, 1824, 1)], 'no_order': end['orders'] == 0}
