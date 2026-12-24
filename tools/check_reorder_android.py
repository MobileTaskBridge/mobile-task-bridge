"""Play the reviewed JD repeat-purchase example through the Android GUI in a clean, offline AVD."""
import argparse
import json
from pathlib import Path
import re
import sys
import time
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtb.catalog import DRIVERS
from mtb.export import write_pair
from tools.check_examples_android import Replay


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--serial', required=True)
    cli.add_argument('--output', type=Path, required=True, help='Fresh private folder for the run')
    cli.add_argument('--offline', action='store_true')
    cli.add_argument('--reset', action='store_true', help='Allow resetting a matching test install')
    cli.add_argument('--diagnostic', action='store_true', help='Print visible app labels to stderr for local review')
    args = cli.parse_args()
    run = Replay(args)
    source = Path(__file__).resolve().parents[1] / 'examples/reorder-jd'
    raw = json.loads((source / 'selection.json').read_bytes())
    key, = raw['apps']
    package = DRIVERS[key]['package']
    run.folder = run.root / 'reorder-jd'
    write_pair(raw, run.folder, judge=(source / 'judge.py').read_text(encoding='utf-8'))
    options = list(run.options)

    def init():
        if run.invoke('setup.py', 'init', *options)['status'] != 'ready':
            raise ValueError('Research app not ready')
        if '--reset' not in options:
            options.append('--reset')

    def screen():
        xml = run.device.adb('shell', '-tt', 'uiautomator', 'dump', '/dev/tty')
        root = ElementTree.fromstring(xml[xml.index(b'<?xml'):xml.index(b'</hierarchy>') + len(b'</hierarchy>')])
        labels = {}
        for node in root.iter('node'):
            if node.get('package') != package:
                continue
            text = node.get('text') or node.get('content-desc')
            if text:
                labels.setdefault(text, list(map(int, re.findall(r'\d+', node.get('bounds', '')))))
        if args.diagnostic:
            print(str(labels)[:960], file=sys.stderr, flush=True)
        return labels

    def tap(label):
        for _ in range(3):
            labels = screen()
            if label in labels:
                left, top, right, bottom = labels[label]
                run.ui(key, 'tap', (left + right) // 2, (top + bottom) // 2)
                return
            time.sleep(.6)
        raise RuntimeError('Expected visible control ' + label)

    init()
    run.check('no-op', False)
    tap('我的')
    tap('全部订单 >')
    tap('已完成')
    labels = screen()
    if '农夫山泉550ml*24瓶 x3' not in labels or not any('69.00' in label for label in labels):
        raise ValueError('Cannot confirm the historical order on screen')
    run.check('answer-only', False, '--answer', '69')
    run.ui(key, 'back')
    tap('首页')
    tap('搜索商品')
    tap('搜索商品')
    run.ui(key, 'text', '550ml')
    tap('搜索')
    tap('农夫山泉饮用天然水550ml*24瓶')
    run.check('detail-only', False, '--answer', '69')
    tap('加入购物车')
    run.check('cart-only', False)
    run.check('unit-price', False, '--answer', '23')
    run.check('positive', True, '--answer', '69')
    tap('加入购物车')
    run.check('quantity', False, '--answer', '69')
    init()
    run.check('reset', False, '--answer', '69')
    tap('Apple iPhone 15 Pro Max 256GB 原色钛金属')
    tap('加入购物车')
    run.check('wrong-product', False, '--answer', '69')
    init()
    run.check('final-reset', False)


if __name__ == '__main__':
    main()
