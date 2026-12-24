def judge(before, after, answer, bridge, cache):
    """Use the original mail subject and the calendar's local start-of-day timestamp."""
    calendar = 'mobilegym-plusplus/calendar'
    email = 'digiworld/email'
    control = 'mobilegym-plusplus/mail'
    title = 'Prepare portfolio'
    if set(before) not in ({calendar, email}, {calendar, control}) or before.keys() != after.keys():
        raise ValueError('Expected Calendar and one supported mailbox')

    def gym(state, key):
        bridge.check_mobilegym_snapshot({'id': key, 'ref': key.split('/')[1]}, state[key])
        return state[key]['app']

    def mailbox(state):
        native = email in state
        rows = (state[email]['rows:emails:id,subject,unread,read,folder'] if native
                else gym(state, control)['mails'])
        if not isinstance(rows, list) or not rows:
            raise ValueError('Missing mailbox data')
        messages = {}
        for row in rows:
            key = row['id']
            if type(key) is not (int if native else str) or not key or key in messages:
                raise ValueError('Malformed or duplicate message ID')
            if native:
                flags = row['read'], row['unread']
                if not all(type(x) is int for x in flags) or flags not in ((0, 1), (1, 0)):
                    raise ValueError('Inconsistent email read flags')
                read = bool(flags[0])
            else:
                read = row['isRead']
                if type(read) is not bool:
                    raise ValueError('Malformed mail read flag')
            messages[key] = row['folder'], row['subject'], read
        return messages

    old = mailbox(before)
    if email in before:
        # Stable ID of Liam's call for artists in the pinned DigiWorld session.
        target = 10025
    else:
        if len(old) != 45:
            raise ValueError('Unexpected default mailbox size')
        matches = [r['id'] for r in gym(before, control)['mails']
                   if r['from']['name'].split()[0] == 'Liam' and r['subject'].startswith('Call for artists')]
        if not matches:
            raise ValueError('Missing call for artists in default mailbox')
        if len(matches) != 1:
            raise ValueError('Ambiguous call for artists')
        target = matches[0]
    folder, subject, was_read = old.get(target, (None, '', False))
    prefix, sep, venue = subject.rpartition(' at the ')
    if folder != 'inbox' or was_read or not prefix.startswith('Call for artists') or not sep or not venue.strip():
        raise ValueError('Expected an unread call for artists with a venue')
    current = mailbox(after)

    def timestamp(value):
        # The WebView bridge can serialize an integral JavaScript timestamp as a float.
        return type(value) in (int, float) and 0 < value < 2**53 and value == int(value)

    def events(app):
        result = {}
        if not isinstance(app['events'], list):
            raise ValueError('Missing calendar events')
        for event in app['events']:
            key = event['id']
            if (not isinstance(key, str) or not key or key in result
                    or not isinstance(event['title'], str) or not isinstance(event['type'], str)
                    or type(event['allDay']) is not bool or not timestamp(event['startTs'])
                    or not timestamp(event['endTs'])):
                raise ValueError('Invalid calendar event')
            result[key] = event
        return result

    initial = gym(before, calendar)
    today = initial['selectedDateTs']
    original = events(initial)
    final = events(gym(after, calendar))
    if not timestamp(today) or any(e['title'] == title for e in original.values()):
        raise ValueError('Invalid initial day or pre-existing portfolio event')
    added = final.keys() - original.keys()
    new = final[next(iter(added))] if len(added) == 1 else None
    return {
        'call_read': current.get(target) == (folder, subject, True),
        'other_messages_preserved': {k: v for k, v in old.items() if k != target}
                                    == {k: v for k, v in current.items() if k != target},
        'existing_events_preserved': all(final.get(k) == event for k, event in original.items()),
        'one_new_event': new is not None and new['type'] == 'event',
        'portfolio_title': new is not None and new['title'] == title,
        'all_day_today': new is not None and new['allDay'] and new['startTs'] == today
                         and new['endTs'] - today in (23 * 3600000, 24 * 3600000, 25 * 3600000),
        'venue_in_notes': new is not None and new.get('description') == venue.strip(),
    }
