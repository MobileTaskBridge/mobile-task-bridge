def judge(before, after, answer, bridge, cache):
    app = 'mobilegym-plusplus/alipay'
    return {'latest_bill_search': bridge.searched(before[app], after[app], bridge.SPEC['parameter'])}
