def judge(before, after, answer, bridge, cache):
    plan = next(p for p in bridge.SPEC['apps'] if p.get('mai_task'))
    files = bridge.host_files(plan, cache)
    task_id = plan['mai_task']
    if bridge.grade_mai(plan, files, task_id, before[plan['id']])['passed']:
        raise ValueError('MAI task was already satisfied at initialization')
    result = bridge.grade_mai(plan, files, task_id, after[plan['id']], answer)
    song = before[plan['id']]['state']['derived']['nowPlaying']
    music = 'digiworld/music'
    return {
        'liked_only_current': result['passed'],
        'one_playlist_named_after_initial_song': bridge.one_playlist(before[music], after[music], song),
    }
