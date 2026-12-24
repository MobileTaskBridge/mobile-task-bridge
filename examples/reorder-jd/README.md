# Repeat a purchase on JD.com · 京东历史订单复购

The user wants one more case of the bottled water they bought before, left in the cart. They also want the total paid last time in yuan, as a number. The original request is in [selection.json](selection.json).

**Why this case matters**

The historical order contains three cases. The current listing is priced per case. The order screen exposes the prior purchase but lacks a direct reorder action. The GUI replay visits completed orders, returns to search, opens the matching 550 ml × 24 product and adds one case. The judge compares the historical amount, cart contents, addition event and order history. It cannot prove the agent saw the history screen.

**Research access**

Use the [PhoneWorld Research Source Edition](https://github.com/EthanLeo-LYX/PhoneWorld/tree/7d3868adf4163aebb9a3f51babc124a81994d729/apps_source) only for non-commercial academic research under the [authors’ license](https://github.com/EthanLeo-LYX/PhoneWorld/blob/7d3868adf4163aebb9a3f51babc124a81994d729/LICENSE). Cite the [paper](https://arxiv.org/abs/2605.29486) when applicable. Keep APKs local. This is a locally built example with no official benchmark score.

## Run

Set `ANDROID_HOME` to the SDK and `MTB_GRADLE` to Gradle 9.5.1 if needed. See the [toolchain](../../docs/running.md#phoneworld-research-source-edition). Run the commands from the repository root and use a disposable test emulator.

On first use, `prepare` retrieves the pinned JD source and notices from the official GitHub project, verifies the inputs, then builds locally. To use an existing checkout, pass `--phoneworld-src PATH` to `prepare` or set `MTB_PHONEWORLD_SRC` to the root containing `apps_source`. Gradle may also need network access. Keep the same cache for `init --offline`. See the [download and cache guide](../../docs/running.md#phoneworld-research-source-edition).

```sh
python3 -m mtb plan --selection examples/reorder-jd/selection.json
python3 -m mtb export --selection examples/reorder-jd/selection.json --judge examples/reorder-jd/judge.py --out out/reorder
python3 out/reorder/setup.py prepare
python3 -m mtb emulator
```

Use a second terminal. Supply its serial through `ANDROID_SERIAL`. Complete the task through the UI after initialization. Supply the model's numeric reply with `--answer` in both grading and replay.

```sh
python3 out/reorder/setup.py init --offline
python3 out/reorder/evaluator.py --answer 69 --save out/reorder/evidence.json
python3 out/reorder/evaluator.py --answer 69 --replay out/reorder/evidence.json
```

## 中文复核记录

本例仅限非商业学术研究。首次准备会按需获取官方京东研究源码与声明，在本机编译。已有匹配源码时可传 `--phoneworld-src`。离线初始化前，请先在同一缓存中准备好构建产物。请勿分发安装包。

选中的是已有订单中 550 ml × 24 瓶的同款水。原来三箱共 69 元，本次仅加一箱，页面单价 23 元。核对新增商品的 ID、名称、商家、数量、受理事件和未改变的订单，不抓取地址或账号。缺少列、输入类型错误或初态不符时返回 invalid。判分要求正确终态和数字回答，两项缺一均失败。

| GUI 检查点 | 预期 |
| --- | --- |
| 未操作、只答金额、只看商品详情 | 失败 |
| 只加购、答当前单价 23、加购两箱、错商品 | 失败 |
| 只加一箱、未下单、答原订单总价 69 | 通过 |
| 两次重置后 | 失败 |

[Validation · 验证范围](../../docs/validation.md#examples)。用测试专用的新 AVD，1080 × 2400、480 dpi。先用相同缓存完成 prepare。以下工具通过 GUI 回放并独立验证离线反例。

```sh
python3 tools/check_reorder_android.py --serial SERIAL --output out/verify-jd --offline
python3 tools/check_reorder_cases.py out/verify-jd/reorder-jd
```
