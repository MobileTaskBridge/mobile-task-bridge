def judge(before, after, answer, bridge, cache):
    # Verifies a single new message, not the path taken to discover the price.
    app = 'scalewob/wechat'
    return {'one_correct_message_to_file_assistant': bridge.correct_note(before[app], after[app])}
