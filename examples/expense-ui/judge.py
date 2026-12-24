def judge(before, after, answer, bridge, cache):
    """Grade only what this version of the native app exposes on the requested screen."""
    key = 'upstream/pro-expense'
    prefix = 'com.arduia.expense:id/'

    def fields(snapshot):
        nodes = snapshot[key]['ui:visible']
        if not isinstance(nodes, list) or not nodes:
            raise ValueError('Missing native UI')
        values = {}
        for i, node in enumerate(nodes):
            name = node['id']
            text = node['text']
            parent = node['parent']
            if (not isinstance(text, str) or not isinstance(name, str) or
                    (parent is not None and (type(parent) is not int or not 0 <= parent < i))):
                raise ValueError('Invalid UI node')
            if name.startswith(prefix):
                values.setdefault(name[len(prefix):], []).append((i, text))
        return nodes, values

    _, initial = fields(before)
    if 'tv_welcome' not in initial or 'tv_language_name' not in initial or 'ml_home' in initial:
        raise ValueError('Expected first-run language selection')
    nodes, current = fields(after)

    def matches(name, expected, ancestor=None):
        entries = current.get(name, [])
        if len(entries) != 1 or entries[0][1] != expected:
            return False
        index = entries[0][0]
        while ancestor is not None and index is not None:
            if nodes[index]['id'] == prefix + ancestor:
                return True
            index = nodes[index]['parent']
        return ancestor is None

    return {
        'home_in_english': 'ml_home' in current and matches('tv_recent_lists', 'Recent') and
                           matches('tv_title', 'Expenses in this Week'),
        'recent_lunch': matches('tv_name', 'Lunch', 'cd_expense') and len(current.get('cd_expense', [])) == 1,
        'recent_amount': matches('tv_amount', '12', 'cd_expense') and matches('tv_currency_symbol', 'EUR', 'cd_expense'),
        'weekly_spending': matches('tv_outcome_value', '12') and matches('tv_outcome_symbol', 'EUR'),
        'weekly_income': matches('tv_income_value', '0') and matches('tv_income_symobol', 'EUR'),
    }
