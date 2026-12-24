def judge(before, after, answer, bridge, cache):
    app = 'digiworld/music'
    return {'one_new_playlist': bridge.one_playlist(before[app], after[app], bridge.SPEC['parameter'])}
