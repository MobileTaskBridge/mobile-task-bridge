def judge(before, after, answer, bridge, cache):
    calendar, notes = 'mobilegym-plusplus/calendar', 'mobilegym-plusplus/notes'
    events = before[calendar]['app']['events']
    titles = sorted(e['title'] for e in events if e['calendarAccount'] == 'Classes')
    if len(set(titles)) < 2 or len(titles) == len(events):
        raise ValueError('Expected distinct classes and a non-class event')

    def todos(state):
        items = state[notes]['app']['todos']
        indexed = {t['id']: t for t in items}
        if len(items) != len(indexed) or any(type(t['completed']) is not bool for t in items):
            raise ValueError('Invalid task records')
        return indexed

    old, current = todos(before), todos(after)
    if any(t['text'] in titles for t in old.values()):
        raise ValueError('Pre-existing class task')
    additions = [t for k, t in current.items() if k not in old]
    return {
        'only_class_titles': sorted(t['text'] for t in additions) == titles,
        'separate_open_tasks': len(additions) == len(titles) and all(
            not t['completed'] and t.get('trashedAt') is None for t in additions),
        'old_tasks_preserved': all(current.get(k) == v for k, v in old.items()),
        'notes_preserved': before[notes]['app']['notes'] == after[notes]['app']['notes'],
        'calendar_preserved': after[calendar]['app']['events'] == events,
    }
