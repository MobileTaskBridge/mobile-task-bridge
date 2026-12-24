def judge(before, after, answer, bridge, cache):
    app = 'appsim/amazon'
    return {'only_one_ball_added': bridge.added_ball(before[app], after[app])}
