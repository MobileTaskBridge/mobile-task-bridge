def judge(before, after, answer, bridge, cache):
    """Judge the mock's saved wallpaper and full theme configuration, never the host OS."""
    if len(bridge.SPEC['apps']) != 1:
        raise ValueError('Expected a single Theme Store')
    plan = bridge.SPEC['apps'][0]
    if plan['driver'] != 'mobilegym' or plan['ref'] != 'theme_store':
        raise ValueError('Use a supported Theme Store')
    key = plan['id']
    for snapshot in (before[key], after[key]):
        bridge.check_mobilegym_snapshot(plan, snapshot)
    initial, final = before[key]['app'], after[key]['app']
    if initial['themes'] != final['themes']:
        raise ValueError('Theme inventory changed')
    targets = [item['id'] for item in initial['themes'] if item['title'] == '冰山']
    if len(targets) != 1 or initial['currentTheme'] == targets[0]:
        raise ValueError('Expected one available, inactive Iceberg theme')
    target = targets[0]
    return {
        'full_theme': final['currentTheme'] == target,
        'icons': final['icons'] == target,
        'status_bar': final['statusbar'] == target,
        'shade': final['shade'] == target,
        'wallpaper': final['wallpaper'] == '/cdn/themes/' + target + '/wallpaper/default.jpg',
    }
