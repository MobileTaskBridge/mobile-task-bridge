def judge(before, after, answer, bridge, cache):
    """Check the first and last name separately on the same Travel profile."""
    start, current = before['gma/travel'], after['gma/travel']
    return {
        'same_account': all(current[k] == start[k] for k in ('user_id', 'email', 'username')),
        'first_name': current['first_name'] == 'Avery',
        'last_name': current['last_name'] == 'Chen',
    }
