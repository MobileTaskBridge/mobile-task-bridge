# Save a price · 记录耳机价格

Find the price of the black Sony WH-1000XM5 on Amazon. Save a new note titled `Sony WH-1000XM5` with just the price to two decimals, a space and `USD`. Leave the cart and existing notes unchanged.

[完整中文任务](selection.json)要求从 Amazon 查到黑色款的美元标价，新建一条纯文本笔记。不要改动购物车或原有笔记。

## Why this combination? · 为什么选择这个组合？

The catalog currently has one exportable Amazon app, from AppSim. It has no standalone Notes app. MobileGym++ provides Notes. Another shopping site, a chat draft or a different catalog could change the comparison.

当前目录中能导出的 Amazon 来自 AppSim，该项目没有独立笔记应用。这个组合补入 MobileGym++ 笔记。换购物平台或改成发消息都需要另定比较范围。

## Run · 运行

Use a [dedicated test emulator](../../docs/running.md) with `ANDROID_SERIAL` set. 在仓库根目录导出并初始化，在 Amazon 搜索 Sony，核对型号、颜色和价格，随后切换至笔记应用并保存。

```sh
python3 -m mtb export --sample price-watch/selection --out out/price-watch
cd out/price-watch
python3 setup.py prepare
python3 setup.py init --offline
# Find the price on the Amazon results screen.
python3 setup.py open mobilegym-plusplus/notes
# Save the new note before grading.
python3 evaluator.py --save result.json
python3 evaluator.py --replay result.json
```

The [judge](judge.py) checks a single new active plain-text note, exact title and price, original notes and the cart. The pinned listing showed `399.99 USD`. The evaluator uses that fixed value. It cannot prove a visit to the listing. Recheck the price if you change the release.

[价格示例的判分器](judge.py)从界面读取价格，判分器按固定版本的已核对标价比较。即使未访问商品页，直接写对结果也可能通过。
