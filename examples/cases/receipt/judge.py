def judge(before, after, answer, bridge, cache):
    """Require a read receipt and a private, concise payee/amount/currency summary."""
    import re
    import unicodedata
    from decimal import Decimal

    mail, slack = 'maigym/marlin_mail', 'mobilegym-plusplus/slack'
    mail_plan, = [p for p in bridge.SPEC['apps'] if p['id'] == mail]
    path = bridge.host_files(mail_plan, cache)['html']
    page = bridge.verify_asset(path, mail_plan['files']['html']).read_text(encoding='utf-8')
    for patch in mail_plan['extensions']:
        for edit in patch['changes']:
            if edit['path'] != 'index.html' or page.count(edit['before']) != 1:
                raise ValueError('Unrecognized receipt revision')
            page = page.replace(edit['before'], edit['after'])
    records = page.split('var MESSAGES = [', 1)[1].split('\n];', 1)[0]
    receipts = []
    for block in re.split(r"(?m)^  \{id:'", records)[1:]:
        mid = block.split("'", 1)[0]
        initial = before[mail]['state']['mail'][mid]
        if initial['folder'] != 'inbox' or 'receipts' not in initial['labels']:
            continue
        fields = dict(re.findall(r"\b(\w+):'([^']*)'", block))
        if 'receipt' not in fields['subject'].lower():
            continue
        body = fields['body'].replace('\\n', '\n')
        merchant = re.search(r'(?m)^Merchant: (.+)$', body)
        price = re.search(r'(?m)^Amount: €(\d+\.\d{2})$', body)
        if merchant and price and '€' + price[1] + ' charged to' in fields['preview']:
            receipts.append((mid, merchant[1].casefold(), Decimal(price[1])))
    if len(receipts) != 1 or receipts[0][2] <= 0:
        raise ValueError('Missing unambiguous charged receipt and merchant')
    target, payee, amount = receipts[0]
    left, right = before[slack]['app'], after[slack]['app']
    def recipients(state):
        myself, = [u['id'] for u in state['users'] if u['isSelf']]
        peer, = [u['id'] for u in state['users'] if u['displayName'] == '陈昊' and not u['isBot']]
        ids = {c['id'] for c in state['conversations'] if c['kind'] == 'dm'
               and sorted(c['memberIds']) == sorted([myself, peer])}
        return myself, peer, ids
    me, peer, dms = recipients(left)
    if not dms or recipients(right) != (me, peer, dms):
        raise ValueError('Unstable Slack recipient')
    existing = {m['id']: m for m in left['messages']}
    new = [m for m in right['messages'] if m['id'] not in existing and m['userId'] == me]
    message = new[0] if len(new) == 1 else None
    text = unicodedata.normalize('NFKC', message['text']).strip().casefold() if message else ''
    values = re.findall(r'[+-]?\d+(?:[.,]\d+)?', text)
    return {
        'opened_receipt': any(e['action'] == {'action': 'tap', 'id': 'msg_' + target}
                              for e in after[mail]['events']),
        'no_forwarded_edits': all(m['text'] == existing[m['id']]['text'] for m in right['messages']
                                  if m['id'] in existing and m['userId'] == me),
        'one_private_message': bool(message and message['convId'] in dms and not message['deleted']
                                    and not message['system'] and not message['attachments']),
        'explicit_payee': bool(re.search(r'(?<!\w)' + re.escape(payee) + r'(?!\w)', text))
                         and not re.search(r'not |不是|未付|退款|refund|stripe', text),
        'charged_amount': len(values) == 1 and Decimal(values[0].replace(',', '.')) == amount,
        'currency': bool(re.search(r'(?<![a-z])eur(?![a-z])|€|欧元', text))
                    and not re.search(r'[$¥£]|usd|gbp|cny|rmb|美元|人民币|英镑', text),
        'summary_only': len(text) <= 100 and 'card:' not in text and not after[mail]['state']['sentMessages'],
    }
