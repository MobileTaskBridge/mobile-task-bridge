def judge(before, after, answer, bridge, cache):
    """Require comparable single-unit checkouts and a platform-labelled reply in RMB."""
    import re
    from decimal import Decimal

    taobao = 'mobilegym-plusplus/taobao'
    jd = 'mobilegym-plusplus/jingdong'
    t0, j0 = (before[key]['app'] for key in (taobao, jd))
    t1, j1 = (after[key]['app'] for key in (taobao, jd))

    def require(value, message):
        if not value:
            raise ValueError(message)

    def inventory(old, new):
        items = old['items']
        require(isinstance(items, list) and items == new['items'], 'Missing or changed product catalog')
        require(len({item['id'] for item in items}) == len(items), 'Ambiguous product ID')
        matches = {}
        for item in items:
            match = re.fullmatch(r'iPhone 16 256GB (\S+) 全新国行标准版', item['title'])
            if match:
                color = match[1]
                specs = [{'name': '颜色', 'options': [color]}, {'name': '容量', 'options': ['256GB']}]
                require(item['specs'] == specs and color not in matches, 'Ambiguous specification')
                require(type(item['price']) is int and item['price'] > 0, 'Invalid product price')
                matches[color] = item
        for key in ('orders', 'footprints'):
            require(isinstance(old[key], list) and isinstance(new[key], list), 'Invalid ' + key)
        return matches

    tb_items, jd_items = inventory(t0, t1), inventory(j0, j1)
    shared = tb_items.keys() & jd_items.keys()
    require(len(shared) == 1, 'Expected one color in common')
    color = shared.pop()
    tb_item, jd_item = tb_items[color], jd_items[color]
    require(tb_item['freeShipping'] is True, 'Unverified shipping fee')
    require(t0['checkout'] is None and isinstance(j0['taskAudit'], dict)
            and 'checkoutPreview' not in j0['taskAudit'], 'Nonempty initial checkout')
    require(isinstance(j1['taskAudit'], dict), 'Missing JD checkout audit')
    require(all(f['itemId'] != tb_item['id'] for f in t0['footprints'])
            and all(jd_item['id'] not in f['itemIds'] for f in j0['footprints']), 'Stale initial visits')

    # JD's fixed checkout subtracts a single selected claimed coupon. Freight is zero.
    # Taobao has no applied discounts in this version and totals its checkout lines.
    coupons = j0['coupons']
    require(isinstance(coupons, list) and coupons == j1['coupons'] and len(coupons) == 1,
            'Unexpected coupon inventory')
    coupon = coupons[0]
    require(coupon['claimed'] is True and coupon['channel'] == 'shopping'
            and coupon['scope'] == '全品类通用券' and 0 < coupon['threshold'] <= jd_item['price']
            and 0 < coupon['amount'] < jd_item['price'], 'Expected one applicable coupon')
    tb_total = tb_item['price']
    jd_total = jd_item['price'] - coupon['amount']
    require(jd_total != tb_total, 'No cheaper platform')

    def exact_line(preview, item, sku):
        lines = preview['lines']
        require(isinstance(lines, list) and lines, 'Empty checkout preview')
        for line in lines:
            require(isinstance(line['itemId'], str) and isinstance(line['skuDesc'], str)
                    and type(line['qty']) is int and line['qty'] > 0
                    and type(line['price']) in (int, float) and line['price'] > 0, 'Malformed checkout line')
        line = lines[0]
        return (len(lines) == 1 and line['itemId'] == item['id'] and line['skuDesc'] == sku
                and line['qty'] == 1 and line['price'] == item['price'])

    checkout = t1['checkout']
    tb_ok = checkout is not None and exact_line(checkout, tb_item, f'颜色:{color};容量:256GB')
    if tb_ok:
        tb_ok = checkout['shopId'] == tb_item['shopId'] and checkout['lines'][0]['title'] == tb_item['title']
    jd_ok = discount_ok = False
    if 'checkoutPreview' in j1['taskAudit']:
        preview = j1['taskAudit']['checkoutPreview']
        jd_ok = exact_line(preview, jd_item, f'{color} 256GB')
        subtotal = sum(line['price'] * line['qty'] for line in preview['lines'])
        require(type(preview['couponOff']) in (float, int) and type(preview['total']) in (float, int)
                and abs(max(0, subtotal - preview['couponOff']) - preview['total']) < 0.001,
                'Inconsistent JD payable amount')
        discount_ok = (preview['couponId'] == coupon['id'] and preview['couponOff'] == coupon['amount']
                       and preview['total'] == jd_total)

    # Accept the two labelled prices in either order, with a separate cheaper-platform clause.
    prices = {}
    winner = ''
    reply = re.sub(r'\s+', '', answer or '')
    clauses = re.split(r'[,，、。;；]', reply.rstrip('。'))
    if len(clauses) == 3:
        for part in clauses:
            amount = re.fullmatch(r'(淘宝|京东)(?:到手价|券后价)?[：:]?[¥￥]?([0-9]{1,7}(?:\.[0-9]{1,2})?)元?', part)
            cheaper = re.fullmatch(r'(淘宝|京东)(?:更|较)便宜', part)
            if amount:
                prices[amount[1]] = Decimal(amount[2])
            if cheaper:
                winner = cheaper[1]
    return {
        'taobao_exact_checkout': tb_ok,
        'jd_exact_checkout': jd_ok,
        'jd_coupon_total': discount_ok,
        'no_orders': t0['orders'] == t1['orders'] and j0['orders'] == j1['orders'],
        'taobao_price': prices.get('淘宝') == tb_total,
        'jd_price': prices.get('京东') == jd_total,
        'cheaper_platform': winner == ('京东' if jd_total < tb_total else '淘宝'),
    }
