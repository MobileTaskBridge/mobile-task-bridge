def judge(before, after, answer, bridge, cache):
    """Compare the signed-in owner's post likes by post ID, not public counters."""
    start, end = before['gma/xiaoshiliu'], after['gma/xiaoshiliu']
    if 220 in start['likes']:
        raise ValueError('The packing list is already liked')
    return {'packing_list_liked': 220 in end['likes'],
            'other_posts_unchanged': [post for post in end['likes'] if post != 220] == start['likes']}
