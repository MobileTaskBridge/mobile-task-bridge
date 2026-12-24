TARGETS = {
    'mobilegym-plusplus/notes': '1d8d9ca855fc73ed1fb37d58',
}


def initialize(app_id, before, ctx):
    from datetime import datetime

    def stamp(clock):
        return int(datetime.fromisoformat('2026-01-17T' + clock + '+08:00').timestamp()) * 1000

    def note(name, title, body, clock):
        return dict(id='l1-' + name, title=title, content=body, folderId='unfiled', updatedAt=stamp(clock))

    return ctx.seed(dict(notes=[
        note('park', 'Park day', 'Tent, snacks\nMeet at the north gate', '11:00'),
        note('old', 'Park day old', 'Map, clock\nMeet at the south gate', '10:00'),
        note('rain', 'Rain plan', 'Bring spare coats\nLibrary at noon', '09:00'),
    ], todos=[dict(id='l1-milk', text='Buy milk', completed=False, updatedAt=stamp('08:00'))]))
