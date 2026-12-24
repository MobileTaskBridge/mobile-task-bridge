TARGETS = {
    'mobilegym-plusplus/notes': '1d8d9ca855fc73ed1fb37d58',
    'mobilegym-plusplus/mail': 'a35be4384251174efd24f786',
    'mobilegym-plusplus/sms': '183e2e9eb599045913d7c444',
}


def initialize(app_id, before, ctx):
    from datetime import datetime
    import re

    def instant(value):
        # fromisoformat accepts overflowing offset minutes. Check them before conversion.
        if not re.fullmatch(r'20\d\d-\d\d-\d\dT\d\d:\d\d[+-](?:[01]\d|2[0-3]):[0-5]\d', value, re.ASCII):
            raise ValueError('Expected YYYY-MM-DDTHH:MM with an explicit UTC offset')
        return datetime.fromisoformat(value)

    def text(value, limit=160):
        if not isinstance(value, str) or not value.strip() or len(value) > limit or '\x00' in value:
            raise ValueError('Expected nonempty text up to ' + str(limit) + ' characters')
        return value

    ids = set()

    def record_id(name):
        if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,59}', name) or name in ids:
            raise ValueError('Use unique lowercase record IDs')
        ids.add(name)
        return 'l1-' + name

    if app_id == 'mobilegym-plusplus/notes':
        def note(name, title, body, when):
            return dict(id=record_id(name), title=text(title), content=text(body, 4096), folderId='unfiled',
                        updatedAt=int(instant(when).timestamp()) * 1000)

        def todo(name, label, when):
            return dict(id=record_id(name), text=text(label), completed=False,
                        updatedAt=int(instant(when).timestamp()) * 1000)

        return ctx.seed(dict(notes=[
            note('meal', 'Pasta', 'Tomatoes\nBasil', '2026-12-17T10:00+08:00'),
            note('soup', 'Soup', 'Tomatoes\nBeans', '2026-12-17T09:00+08:00'),
        ], todos=[todo('keep', 'Water plants', '2026-12-16T09:20+08:00')]))

    # Align both synthetic receipts, leaving the target note for the user.
    amount = '28.45 USD'
    if app_id == 'mobilegym-plusplus/mail':
        def mail(name, sender, address, subject, body, when):
            if not re.fullmatch(r'[a-zA-Z0-9_.+-]+@(?:[a-zA-Z0-9-]+\.)*(?:example\.(?:org|com|net)|test|invalid)',
                                text(address)):
                raise ValueError('Use a synthetic address at example.org or .test')
            return {
                'id': record_id(name), 'from': dict(name=text(sender), address=address),
                'subject': text(subject), 'preview': body[:100], 'body': [dict(kind='p', text=text(body, 4096))],
                'accountId': 'school', 'folder': 'inbox', 'cc': [], 'attachments': [],
                'to': [dict(name='Chen Yu', address='chenyu@stu.example.edu.cn')],
                'receivedAt': int(instant(when).timestamp()) * 1000, 'category': 'primary',
                'isRead': False, 'isReplied': False, 'isFlagged': False,
            }

        return ctx.seed(dict(mails=[
            mail('charge', 'Demo Bank', 'notices@bank.example.org', 'Payment receipt',
                 'Approved ' + amount + ' at Willow Cafe.', '2026-12-18T08:30+08:00'),
        ]))

    if app_id != 'mobilegym-plusplus/sms':
        raise ValueError('Unexpected app')

    # Messages live under os.providers, separate from the app's own view state.
    provider = before['provider']
    old_threads = provider['conversations']
    conversations, messages = [], {}

    def incoming(name, sender, phone, stamp, content):
        thread = record_id(name)
        if (not re.fullmatch(r'\+?[0-9]{3,16}', phone)
                or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', stamp)):
            raise ValueError('Expected a synthetic phone number and HH:MM')
        if thread in provider['messagesByConversationId'] or any(
                c['id'] == thread or c['sender'] == sender or c['phoneNumber'] == phone
                for c in old_threads + conversations):
            raise ValueError('Conflicting SMS thread, sender or phone number')
        conversations.append(dict(id=thread, sender=text(sender), phoneNumber=phone, timestamp=stamp,
                                  isUnread=True, simSlot=1, avatarText=sender[0], avatarColor='#3482FF'))
        messages[thread] = [dict(id=thread + '-msg', content=text(content, 2048), timestamp=stamp, isOutgoing=False)]

    incoming('charge', 'Demo Bank', '12025550162', '08:31', 'Payment at Willow Cafe: ' + amount + '.')
    incoming('where', 'Jordan', '12025550161', '08:32', 'Where are you now?')
    return ctx.seed(dict(conversations=conversations + old_threads,
                         messagesByConversationId={**provider['messagesByConversationId'], **messages}),
                    store='provider')
