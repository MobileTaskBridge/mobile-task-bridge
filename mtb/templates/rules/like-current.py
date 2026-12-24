def judge(before, after, answer, bridge, cache):
    plan = next(p for p in bridge.SPEC['apps'] if p.get('mai_task'))
    files = bridge.host_files(plan, cache)
    task_id = plan['mai_task']
    if bridge.grade_mai(plan, files, task_id, before[plan['id']])['passed']:
        raise ValueError('MAI task was already satisfied at initialization')
    result = bridge.grade_mai(plan, files, task_id, after[plan['id']], answer)
    return {task_id: result['passed']}
