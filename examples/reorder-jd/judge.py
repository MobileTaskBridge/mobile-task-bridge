def judge(before, after, answer, bridge, cache):
    """Grade an existing order, one extra case of water in the cart, and a numeric reply."""
    from decimal import Decimal
    import math
    import re

    key = 'phoneworld/mjd'
    orders = 'rows:user_orders:id,store_name,total_price,items_json,status,created_at'
    cart = 'rows:cart:id,product_id,product_name,price,quantity,store_name'
    events = 'rows:event_log:id,event_type,target_type,target_id'
    item = '农夫山泉饮用天然水550ml*24瓶'
    store = '京东超市自营'

    def read(side, query):
        records = side[key][query]
        if not isinstance(records, list):
            raise ValueError('Expected a row list')
        index = {}
        for row in records:
            if not isinstance(row, dict) or set(row) != set(query.split(':')[2].split(',')):
                raise ValueError('Incomplete observation')
            if type(row['id']) is not int or row['id'] in index or row['id'] < 1:
                raise ValueError('Invalid row ID')
            for name, value in row.items():
                if name in ('product_id', 'quantity', 'target_id'):
                    if name == 'target_id' and value is None:
                        continue
                    if type(value) is not int or value < 1:
                        raise ValueError('Invalid numeric ID or quantity')
                elif name in ('total_price', 'price'):
                    if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                        raise ValueError('Invalid price')
                elif name != 'id' and not isinstance(value, str):
                    raise ValueError('Invalid text field')
            index[row['id']] = row
        return index

    old_orders = read(before, orders)
    purchases = [o for o in old_orders.values()
                 if o['store_name'] == store and o['items_json'] == '农夫山泉550ml*24瓶 x3' and o['status'] == '已完成']
    if (len(old_orders) != 5 or len(purchases) != 1 or read(before, cart) or read(before, events)
            or purchases[0]['total_price'] <= 0):
        raise ValueError('The research fixture differs from the reviewed order and empty cart')
    rows = list(read(after, cart).values())
    log = list(read(after, events).values())
    reply = (answer or '').strip()
    paid = Decimal(str(purchases[0]['total_price']))
    return {
        'same_item_once': len(rows) == 1 and rows[0]['product_id'] == 16 and rows[0]['product_name'] == item
                          and rows[0]['store_name'] == store and rows[0]['quantity'] == 1,
        'add_event': any(e['event_type'] == 'add_to_cart' and e['target_type'] == 'product'
                         and e['target_id'] == 16 for e in log),
        'no_order': read(after, orders) == old_orders and not any(e['event_type'] == 'create_order' for e in log),
        'amount': bool(re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,2})?', reply)) and Decimal(reply) == paid,
    }
