def judge(before, after, answer, bridge, cache):
    """Rebuild eligible rows from incoming text and the ordered rule, SMS and view events."""
    import datetime
    import re

    app = 'local/sms-tables'
    initial, final = before[app]['app'], after[app]['app']
    target = {'sender': 'City Bank', 'category': '扣款', 'table': '交易明细',
              'mapping': ['时间', '金额', '商家'], 'key': '交易号'}
    empty = {'收发存档': [], '交易明细': []}
    history = initial['messages']

    def validate(condition):
        if not condition:
            raise ValueError('Missing or inconsistent SMS workspace evidence')

    validate(initial['rule'] is None and initial['tables'] == empty and initial['events'] == [])
    validate(isinstance(history, list) and len(history) == 2 and isinstance(final['events'], list))
    messages = final['messages']
    tables = final['tables']
    validate(isinstance(messages, list) and messages[:len(history)] == history and set(tables) == set(empty))
    for msg in messages:
        validate(all(isinstance(msg[k], str) and msg[k].strip() for k in ('sender', 'text')))
    for rows in tables.values():
        validate(isinstance(rows, list))
        for row in rows:
            validate(type(row['id']) is int and isinstance(row['cells'], list)
                     and len(row['cells']) == 3 and all(isinstance(c, str) for c in row['cells']))

    def parse(msg):
        lines = msg['text'].split('\n')
        if msg['sender'] != 'City Bank' or lines[0].strip() != '扣款通知':
            return None
        fields = {}
        for line in lines[1:]:
            parts = re.split('[:：]', line, maxsplit=1)
            if len(parts) == 2 and parts[1].strip():
                fields[parts[0].strip()] = parts[1].strip()
        return fields

    def valid_test(fields):
        try:
            datetime.datetime.strptime(fields['时间'], '%Y-%m-%d %H:%M')
        except ValueError:
            return False
        return bool(re.fullmatch(r'(?:[A-Z]{3}\s*|[¥￥$])?\d+(?:\.\d{1,2})?', fields['金额']))

    rule = None
    next_id = len(history)
    expected, seen = [], set()
    correct_results = True
    tested = inspected = False
    for event in final['events']:
        if event['type'] == 'save':
            rule = event['rule']
            if rule is not None:
                validate(isinstance(rule, dict) and rule.keys() == target.keys())
                validate(all(isinstance(rule[k], str) and rule[k] for k in target if k != 'mapping'))
                validate(isinstance(rule['mapping'], list) and len(rule['mapping']) == 3
                         and all(isinstance(f, str) and f for f in rule['mapping']))
            tested = inspected = False
        elif event['type'] == 'sms':
            validate(type(event['id']) is int and event['id'] == next_id and next_id < len(messages))
            validate(event['result'] in ('已写入', '未匹配', '缺少字段', '重复，已跳过', '未启用'))
            fields = parse(messages[next_id])
            if rule == target:
                if fields is None:
                    result = '未匹配'
                elif not all(k in fields for k in ['交易号', *target['mapping']]):
                    result = '缺少字段'
                elif fields['交易号'] in seen:
                    result = '重复，已跳过'
                else:
                    result = '已写入'
                    seen.add(fields['交易号'])
                    cells = [fields[k] for k in target['mapping']]
                    expected.append({'id': next_id, 'cells': cells})
                    tested |= valid_test(fields)
                correct_results &= event['result'] == result
            next_id += 1
        elif event['type'] == 'view':
            validate(event['table'] in tables and type(event['count']) is int and event['count'] >= 0)
            if tested and event['table'] == target['table'] and event['count'] == len(expected):
                inspected = True
        else:
            raise ValueError('Unexpected event type')
    validate(next_id == len(messages) and final['rule'] == rule)

    return {
        'enabled_rule': rule == target,
        'fresh_matching_debit': tested,
        'delivery_results': correct_results,
        'one_exact_row_per_transaction': tables == {**empty, target['table']: expected},
        'inspected_after_delivery': inspected,
    }
