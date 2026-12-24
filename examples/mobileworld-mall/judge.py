def judge(before, after, answer, bridge, cache):
    """Compare the entire basket by SKU so changing a different item cannot pass."""
    key = 'mobileworld/mall'
    target = '22001'
    original = before[key]['app']['cart']
    current = after[key]['app']['cart']
    if original.get(target) != 1:
        raise ValueError('Expected one standard pajama set in the initial cart')
    return {
        'two_standard_pajama_sets': current.get(target) == 2,
        'other_items_unchanged': {k: v for k, v in current.items() if k != target}
                                 == {k: v for k, v in original.items() if k != target},
    }
