TARGETS = {
    'mobilegym-plusplus/calendar': 'f50ac1d486a212a644e15642',
    'mobilegym-plusplus/notes': '1d8d9ca855fc73ed1fb37d58',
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

    if app_id != 'mobilegym-plusplus/calendar':
        raise ValueError('Unexpected app')

    def event(name, title, account, start, end, location=None, description=None):
        first, last = instant(start), instant(end)
        if last <= first:
            raise ValueError('Event end must follow start')
        row = dict(id=record_id(name), type='event', title=text(title), calendarAccount=text(account, 1000),
                   startTs=int(first.timestamp()) * 1000, endTs=int(last.timestamp()) * 1000,
                   allDay=False, alarmEnabled=False, reminderMinutesBefore=None)
        if location is not None:
            row['location'] = text(location, 1000)
        if description is not None:
            row['description'] = text(description, 1000)
        return row

    day = '2026-12-18'
    offset = '+08:00'

    def at(clock):
        return day + 'T' + clock + offset

    return ctx.seed(dict(selectedDateTs=int(instant(at('00:00')).timestamp()) * 1000, events=[
        event('lab', 'Physics', 'Classes', at('14:00'), at('15:00'), location='Lab 8'),
        event('art', 'Art', 'Classes', at('16:00'), at('17:00')),
        event('team', 'Staff', 'Work', at('18:00'), at('18:30')),
    ]))
