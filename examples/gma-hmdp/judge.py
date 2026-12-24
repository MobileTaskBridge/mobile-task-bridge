def judge(before, after, answer, bridge, cache):
    """Accept only the named New Orleans shop in the demo account's favorites."""
    initial, final = before['gma/hmdp'], after['gma/hmdp']
    if initial['favorites']:
        raise ValueError('Expected an empty HMDP favorites list')
    expected = {'id': 101, 'name': 'Ruby Slipper - New Orleans', 'area': 'New Orleans', 'address': '200 Magazine St'}
    return {'only_ruby_slipper': final['favorites'] == [expected]}
