"""Deterministic predicates used by the editable evaluator examples."""
from collections import Counter
import re


def cart_counts(state):
    rows = state['files/cart_data.json']
    if not isinstance(rows, list):
        raise ValueError('Missing Amazon cart')
    result = Counter()
    for row in rows:
        key, count = row['productId'], row['quantity']
        if not isinstance(key, str) or not key or type(count) is not int or count < 1:
            raise ValueError('Invalid Amazon cart row')
        result[key] += count
    return result


def added_ball(before, after):
    old = cart_counts(before)
    if not old or 'prod_012' in old:
        raise ValueError('The test ball must be absent from a seeded cart.')
    return cart_counts(after) == old + Counter({'prod_012': 1})


def playlist_rows(state):
    rows = state['playlists']
    if not isinstance(rows, list):
        raise ValueError('Expected Music playlists')
    result = {}
    for row in rows:
        key = row['id']
        if key in result or type(key) is not int or type(row['user_id']) is not int or not isinstance(row['name'], str):
            raise ValueError('Invalid or duplicate playlist ID, owner or title')
        result[key] = (row['user_id'], row['name'])
    return result


def one_playlist(before, after, name):
    old, new = playlist_rows(before), playlist_rows(after)
    target = (1, name)
    if not name or not any(user == 1 for user, _ in old.values()) or target in old.values():
        raise ValueError('Expected seeded Music state without the requested playlist')
    additions = new.keys() - old.keys()
    return (len(additions) == 1 and new[next(iter(additions))] == target
            and all(new.get(k) == v for k, v in old.items()))


def searched(before, after, keyword):
    def history(snapshot):
        h = snapshot['app']['billSearchHistory']
        if not isinstance(h, list) or not all(isinstance(item, str) for item in h):
            raise ValueError('No valid bill search history')
        return h
    if history(before) or not keyword:
        raise ValueError('Bill search needs empty initial history and a keyword')
    return history(after)[:1] == [keyword]


def chat_messages(snapshot):
    data = snapshot['app']
    if data['state:isLoggedIn'] is not True or data['state:currentUser']['id'] != 'me':
        raise ValueError('Wrong WeChat user')
    target = []
    sent = Counter()
    contacts = [c['id'] for c in data['state:contacts'] if c['name'] == '文件传输助手']
    if contacts != [2]:
        raise ValueError('Unexpected file assistant contact')
    for chat in data['state:chats']:
        if chat['contactId'] == contacts[0]:
            target.append(chat['id'])
        for m in chat['messages']:
            if m['sender'] == 'me':
                sent[chat['id'], m['id'], m['type'], m.get('text')] += 1
    if len(target) != 1:
        raise ValueError('Cannot identify a unique file assistant chat')
    return target[0], sent


def correct_note(before, after):
    target, old = chat_messages(before)
    current_target, current = chat_messages(after)
    added = current - old
    if current_target != target or old - current or sum(added.values()) != 1:
        return False
    chat, mid, kind, text = next(iter(added))
    return (chat == target and kind == 'text' and isinstance(text, str)
            and all(mid != k[1] for k in old if k[0] == target)
            and re.fullmatch(r'Sony\s+WH-1000XM5\s+399\.99\s+USD', text.strip(), re.I) is not None)
