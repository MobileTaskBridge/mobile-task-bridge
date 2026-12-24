# MobileWorld Taodian · 淘店

[Sources · 来源](sources.md) · [Android setup · 运行环境](running.md) · [Example · 示例](../examples/mobileworld-mall/selection.json) · [Judge · 判分代码](../examples/mobileworld-mall/judge.py)

## Change one item in a cart

The `mobileworld/mall` adapter builds [MobileWorld’s pinned H5 client](https://github.com/qykong/mall_fork/tree/a2f25aaf3907946ebc8a093bfab1f4c974675eff) as a local Android WebView, `org.mtb.mobileworld.taodian`. It runs without the full MobileWorld image. The build uses a local configuration for the demo account, skips the splash ad and starts with one unit of each of 20 different SKUs.

In the example, open **购物车** and change the quantity of **男式纯棉短袖睡衣套装** (standard variant **标准款**) from one to two. All other items and quantities must stay the same. Increasing another item also brings the total to 21, so the judge compares the entire cart by SKU.

### Run the example · 运行示例

Use Python 3.10+, JDK 21, the [Android SDK and a dedicated emulator](running.md) on API 33 or later. Our build used Node.js 24.11.1 and npm 11.11.0. Put `node`, `npm` and the JDK on `PATH`. Set `ANDROID_HOME` and `ANDROID_SERIAL`. Review the upstream [license](https://github.com/qykong/mall_fork/blob/a2f25aaf3907946ebc8a093bfab1f4c974675eff/LICENSE) and [usage notice](https://github.com/qykong/mall_fork/blob/a2f25aaf3907946ebc8a093bfab1f4c974675eff/README.md#L9) first. The source includes AGPLv3 and its README asks commercial users to contact the author.

```sh
python3 -m mtb export --selection examples/mobileworld-mall/selection.json \
  --judge examples/mobileworld-mall/judge.py --out out/taodian
cd out/taodian
python3 setup.py prepare
python3 setup.py init --offline
# Change the item on the emulator. 在模拟器上调整指定商品的数量。
python3 evaluator.py --save cart.json
python3 evaluator.py --replay cart.json
# Start another run and clear the test app's data. 清除测试应用的数据，开始下一轮。
python3 setup.py init --offline --reset
```

The first `prepare` fetches the pinned source archive and npm packages. The exported setup includes a dependency lock and a read-only probe. It runs `npm ci` with lifecycle scripts disabled, builds the H5 client, verifies the resulting file tree and signs the APK locally. Subsequent runs can reuse the verified APK from the same `MTB_CACHE`. Keep that cache and saved snapshots private. If you move to a different host, prepare the pair there before going offline. Use a new filename for each `--save`.

### What the judge can establish

- `before['mobileworld/mall']['app']['cart']` and its `after` counterpart map string SKU IDs to integer quantities. [SKU 22001](https://github.com/qykong/mall_fork/blob/a2f25aaf3907946ebc8a093bfab1f4c974675eff/src/data/mockData.js#L649-L660) identifies the target. The adapter rejects malformed or duplicate rows. No extra `observe` field is needed.
- The [upstream login routine](https://github.com/qykong/mall_fork/blob/a2f25aaf3907946ebc8a093bfab1f4c974675eff/src/utils/http.js#L810-L819) normally refills the basket at each login. In the local build this happens once per fresh profile. Restarting the WebView preserves edits, including an empty basket. Resetting or clearing app data creates a new profile. The evaluator rejects observations spanning different profiles. If the process has stopped, reading the cart can bring the app to the foreground.
- This check covers final cart contents. It cannot establish the sequence of taps, checkout, payment or message delivery. The build only emulates the configuration endpoint. SMS login and the original task callback service are unavailable. Some remote images may be missing offline.

## 只改一件商品的数量

`mobileworld/mall` 使用 MobileWorld 固定版本的网页源码，在本地打包成独立的 Android 应用 `org.mtb.mobileworld.taodian`，无需下载整机镜像。应用会自动登录演示账号，跳过开屏广告。购物车初始有 20 种商品规格，每种各一件。

示例要求在**购物车**中找到**男式纯棉短袖睡衣套装**的**标准款**，把数量从 1 改成 2，其他商品和数量保持不变。改错商品也会让总数变成 21 件，因此判分器会逐项核对整个购物车。

按照上面的命令运行。请使用 Python 3.10+、JDK 21、Android SDK 和专用的 Android 13 或更高版本模拟器。确认 `PATH` 中有 Node.js、npm 和 JDK，设置 `ANDROID_HOME`、`ANDROID_SERIAL`。本轮使用 Node.js 24.11.1 和 npm 11.11.0。上游附有 AGPLv3 许可文件，README 另有学习用途说明，商用前请按上游说明联系作者。

- 首次 `prepare` 联网获取固定源码和已锁定的 npm 依赖，禁用安装脚本，构建并校验网页文件，最后在本地签名。后续可在同一 `MTB_CACHE` 下离线复用。换机器后请先重新准备。缓存和快照应留在本机，每次 `--save` 使用新的文件名。
- `before['mobileworld/mall']['app']['cart']` 和对应的 `after` 按规格编号保存数量，键为字符串，值为正整数。目标规格是 `22001`。无需另填 `observe`。编号重复或数据损坏时，本轮证据无效。
- 上游每次登录都会重填购物车。适配器只在首次启动时填充，重启后仍保留购物车的修改，即使已清空也不会重新填充。`--reset` 或手动清除数据会更换本地标记，判分器拒绝跨轮证据。进程已停止时，判分可能把淘店切换到前台。
- 这里只验证购物车最终状态，无法证明操作顺序、订单、支付或短信发送。本地仅提供启动配置，未接入短信登录及上游的任务回调。部分外部图片离线时可能缺失。
