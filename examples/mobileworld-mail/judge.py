def judge(before, after, answer, bridge, cache):
    """Grade only the last outgoing message, using the matching incoming mail as the source."""
    key = 'mobileworld/mail'
    target = [row for row in before[key]['app']['mails']
              if row['headers']['from'] == 'Case Lab' and row['headers']['subject'] == 'Bridge check']
    if len(target) != 1 or before[key]['last_sent'] is not None:
        raise ValueError('Expected a single Bridge check message and an empty outbox')
    source = target[0]
    prefix = 'The test code is '
    code = source['body'].removeprefix(prefix).removesuffix('.')
    if not code.isalnum() or source['body'] != prefix + code + '.':
        raise ValueError('Unexpected code format in the source message')
    outgoing = after[key]['last_sent']
    if outgoing is None:
        return {'sent': False}
    return {
        'sent': True,
        'recipient': outgoing['to'] == source['headers']['sender'],
        'subject': outgoing['subject'] == 'RE: ' + source['headers']['subject'],
        'body': outgoing['body'] == code,
        'no_attachments': outgoing['attachments'] == [],
    }
