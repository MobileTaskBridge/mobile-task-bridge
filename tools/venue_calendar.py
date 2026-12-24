"""Replay a new event using the visible email subject on a disposable MTB emulator."""


def run_calendar(run, venue, *, title='Prepare portfolio', all_day=True):
    """Fill the Calendar editor. Replay.ui checks the foreground package before each action."""
    app = 'mobilegym-plusplus/calendar'
    run.focus(app)
    run.ui(app, 'tap', 791, 200)
    if all_day:
        run.ui(app, 'tap', 945, 866)
    run.ui(app, 'tap', 231, 690)
    run.ui(app, 'text', title)
    if 'mInputShown=true' in run.device.shell('dumpsys', 'input_method'):
        run.ui(app, 'back')
    run.ui(app, 'tap', 230, 1946)
    run.ui(app, 'text', venue)
    if 'mInputShown=true' in run.device.shell('dumpsys', 'input_method'):
        run.ui(app, 'back')
    run.ui(app, 'tap', 972, 177)
