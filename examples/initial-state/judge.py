def judge(before, after, answer, bridge, cache):
    import re
    mail, sms, notes = ('mobilegym-plusplus/' + k for k in ('mail', 'sms', 'notes'))
    messages = before[mail]['app']['mails']
    receipt, = [m for m in messages if m['from']['name'] == 'Demo Bank' and m['subject'] == 'Payment receipt']
    provider = before[sms]['provider']
    thread, = [c for c in provider['conversations'] if c['sender'] == 'Demo Bank']
    text, = provider['messagesByConversationId'][thread['id']]
    pattern = r'\b\d+\.\d{2} USD\b'
    amount, = re.findall(pattern, receipt['body'][0]['text'])
    if (receipt['isRead'] or not thread['isUnread'] or text['isOutgoing']
            or re.findall(pattern, text['content']) != [amount]):
        raise ValueError('Expected two unread, matching receipts')

    def indexed(rows):
        by_id = {item['id']: item for item in rows}
        if len(by_id) != len(rows):
            raise ValueError('Duplicate note ID')
        return by_id

    old = indexed(before[notes]['app']['notes'])
    if any(n['title'] == 'Receipt' for n in old.values()):
        raise ValueError('Receipt already present')
    current = indexed(after[notes]['app']['notes'])
    new = [n for key, n in current.items() if key not in old]
    expected_mail = [dict(m, isRead=True) if m == receipt else m for m in messages]
    expected_sms = [dict(c, isUnread=False) if c == thread else c for c in provider['conversations']]
    return {
        'only_receipt_read': after[mail]['app']['mails'] == expected_mail,
        'only_bank_thread_read': after[sms]['provider'] == dict(provider, conversations=expected_sms),
        'existing_notes_preserved': all(current.get(k) == v for k, v in old.items()),
        'todos_preserved': before[notes]['app']['todos'] == after[notes]['app']['todos'],
        'one_active_note': len(new) == 1 and new[0].get('trashedAt') is None,
        'receipt_title': len(new) == 1 and new[0]['title'] == 'Receipt',
        'matching_amount': len(new) == 1 and new[0]['content'] == amount,
    }
