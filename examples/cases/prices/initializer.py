TARGETS = {
    'mobilegym-plusplus/taobao': '1f0e97c424b3f9ea415fd40a',
    'mobilegym-plusplus/jingdong': '266de12a0d66be3f18966ef1',
}


def initialize(app_id, before, ctx):
    """Add independent mock listings and one JD shopping coupon."""
    from urllib.parse import quote

    app = before['app']
    jd = app_id == 'mobilegym-plusplus/jingdong'
    prefix = 'jd' if jd else 'tb'
    shop = 'shop_self' if jd else 's_lanjing'
    if not any(s['id'] == shop for s in app['shops']) or any('iPhone 16' in i['title'] for i in app['items']):
        raise ValueError('The original store catalog has changed')

    def listing(code, size, color, fill, price):
        # An original product icon. It is stored in the fixture, without a network dependency.
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">'
            '<rect width="200" height="200" fill="#eff1f6"/>'
            f'<rect x="59" y="14" width="82" height="147" rx="13" fill="{fill}" stroke="#797e86"/>'
            '<rect x="65" y="20" width="24" height="44" rx="12" fill="#606576"/>'
            '<circle cx="77" cy="32" r="9" fill="#131525"/><circle cx="77" cy="52" r="9" fill="#131525"/>'
            f'<text x="100" y="184" text-anchor="middle" font-family="sans-serif" font-size="16">{size}GB</text>'
            '</svg>'
        )
        icon = 'data:image/svg+xml,' + quote(svg, safe='')
        item = dict(
            id=f'{prefix}_device_{code}', shopId=shop,
            title=f'iPhone 16 {size}GB {color} 全新国行标准版',
            specs=[dict(name='颜色', options=[color]), dict(name='容量', options=[f'{size}GB'])],
            image=icon, gallery=[icon], detailImages=[icon], price=price, originPrice=price + 500,
            sold='已售100+', reviewCount=0,
        )
        if jd:
            item.update(category='手机', self=True, jdLogistics=True, tags=['自营', '京东物流'],
                        baitiaoPeriods=[], guobu=False, guobuOff=0, goodRate='暂无', reviewTags=[])
        else:
            item.update(category='数码', freeShipping=True, tags=['包邮'], limitPerOrder=None,
                        favCount=12, reviewAiTags=[])
        return item

    offers = [
        listing('a', 128, '黑色', '#242530', 4699 if jd else 4799),
        listing('b', 256, '黑色', '#242530', 5799 if jd else 5699),
        listing('c', 256, '粉色' if jd else '白色', '#f0c9ce' if jd else '#faf9f7', 5299 if jd else 5399),
    ]
    fields = {'items': offers + app['items']}
    if jd:
        fields.update(
            coupons=[dict(id='c_digital', amount=200, threshold=5500, scope='全品类通用券',
                          claimed=True, expire='今日有效', channel='shopping')],
            couponCenter=[], user={**app['user'], 'couponCount': 1},
        )
    return ctx.seed(fields)
