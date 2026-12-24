# Compare checkout prices · 比较淘宝和京东的到手价

我想在淘宝和京东比价同一规格的 256GB iPhone 16。请分别确认同一颜色的全新国行标准版到手价，把较便宜的平台和两个价格告诉我。买不到完全相同的规格就不要拿别的型号替代。

## 1. Prepare the host · 准备主机

Use the matching Mobile Task Bridge checkout or portable release. The task source ZIP alone lacks the CLI. Review `NOTICE.md` and the scripts before running them.

使用同版 Mobile Task Bridge 仓库或便携包。任务源码 ZIP 本身不含 CLI。运行前请检查 `NOTICE.md` 和脚本。

| Tools · 工具 | Requirements · 运行条件 |
| --- | --- |
| Host · 主机 | Python 3.10+, JDK 21 (tested · 实测), `javac` and `keytool` on PATH |
| Android SDK | Platform 36, Build-Tools 36.0.0, Platform-Tools (`adb`), Android Emulator |
| System image · 系统镜像 | Android 13 (API 33) Google APIs, `arm64-v8a` or `x86_64` for your CPU · 与主机架构匹配 |

Set `ANDROID_HOME` to the SDK directory. Use npm and Node.js 24 (20.19+ on 20.x or 22.12+ also works). Run `prepare` online to fetch build dependencies and the pinned apps from MobileGym++ (Taobao and JD).

将 `ANDROID_HOME` 指向 SDK 目录。安装 npm 和 Node.js 24（也支持 20.x 中的 20.19 及以上版本，或 22.12 及以上版本）。首次运行 `prepare` 需联网获取 MobileGym++ 淘宝和京东的固定版本和构建依赖。

In terminal 1 at the project root, check the tools and start a dedicated offline emulator. Keep it running. Replace `SERIAL` below with the serial on its `Ready` line.

在终端一进入项目根目录，检查工具并启动专用离线模拟器。保持运行，把下文的 `SERIAL` 换成 `Ready` 行中的序列号。

```sh
python3 -m mtb doctor
python3 -m mtb emulator
```

## 2. First run · 首次运行

In terminal 2 at the same root, export once to a new directory. If you already have the task ZIP, skip export and enter the folder containing both scripts. Keep this terminal in that folder. Wait for `init` to return `ready`.

在终端二从同一根目录导出到新目录，只需导出一次。已有任务 ZIP 时跳过导出，解压并进入双脚本所在目录。后续命令都在这个目录运行。等 `init` 返回 `ready` 后再操作。

```sh
python3 -m mtb community export prices@1 --out out/prices
cd out/prices
python3 setup.py describe
python3 setup.py prepare
python3 setup.py init --offline --serial SERIAL
```

On Taobao, choose one new black 256 GB iPhone 16 (standard mainland China edition). Tap 立即购买 on the item and again on the variant screen. Record the total. Switch to JD using recent apps or the command below. Search for `iPhone`, match the variant, tap 立即购买 → 确定, then select the coupon and confirm the discount. Record the new total. **Stop before payment on both platforms.**

在淘宝选一部黑色 256 GB 的全新国行标准版 iPhone 16，在详情和规格页各点一次「立即购买」，记下合计。通过最近任务界面或下面的命令切换到京东。搜索 `iPhone`，选同款同色，点「立即购买」和「确定」。在结算页选通用券，确认后记下合计。**两边都停在结算预览，不要下单或支付。**

```sh
python3 setup.py open mobilegym-plusplus/jingdong --serial SERIAL
```

## 3. Score and replay · 判分与复判

Pass the actual reply in Chinese with `--answer`. Use three comma-separated clauses giving the Taobao price, JD price and cheaper platform. Write yuan amounts without thousands separators. Both commands below show a passing example for this fixture. Supply the **same reply** for replay, even for a wrong answer. The evidence file omits the reply.

用 `--answer` 提交实际回答。用逗号分隔三部分，分别写淘宝到手价、京东到手价和更便宜的平台。金额单位为元，数字中不要加千位分隔符。下方两条命令用了本题的正确回答示例。证据文件不含回答，复判时需**原样再传一次**，即使原回答有误。

Save the current state **before resetting**. Replay the same private JSON file without a device. Compare `status` and `checks`. A failed task returns `fail` (exit 1). An `invalid` result (exit 2) has no score.

**重置前**先保存当前状态。用同一份私有 JSON 文件离线复判，无需连接设备。对照两次的 `status` 和 `checks`。任务未通过时返回 `fail`（退出码 1），`invalid`（退出码 2）表示本次无有效分数。

```sh
python3 evaluator.py --serial SERIAL --save trial-1.json --answer "淘宝5699元，京东券后价5599元，京东更便宜。"
python3 evaluator.py --replay trial-1.json --answer "淘宝5699元，京东券后价5599元，京东更便宜。"
```

## 4. Next trial · 再跑一轮

Use `--reset` only on the same dedicated emulator. Verify its serial and the package names listed by `describe`. **Reset clears data for matching test packages** and creates a new baseline. Keep the same build cache. If an APK hash differs, start a fresh emulator and use step 2’s first-run `init` with the new serial.

只在同一台专用模拟器上用 `--reset`。先核对序列号和 `describe` 列出的包名。**重置会清除匹配的测试应用数据**并建立新基线。保留原构建缓存。若 APK 摘要不同，请另启全新模拟器，换用新序列号，执行第 2 步的首次初始化命令。

```sh
python3 setup.py init --offline --serial SERIAL --reset
```

Repeat the GUI actions and step 3 using a new filename such as `trial-2.json` in both commands. To test the reset itself, score the untouched state separately with another new filename. Expect `fail`. Stop the emulator with Ctrl+C in terminal 1 when finished.

再次操作界面，重复第 3 步。两条命令都改用新文件名，例如 `trial-2.json`。要验证重置，可在操作前另选一个新文件名，单独判一次，应为 `fail`。全部结束后在终端一按 Ctrl+C 关闭模拟器。

## Grading and prior checks · 判分与已有验证

Prices are synthetic. The trial checked the last checkout previews and a structured answer. It did not test a missing match.

Match both checkout items, coupon and totals. Check the reply and confirm no order was placed.

- `fail` Give the right numbers without opening checkout
- `fail` Compare different colors
- `fail` Skip the coupon and pick Taobao
- `pass` Find Taobao at ¥5,699 and JD at ¥5,599 after the coupon. Pick JD.
- `invalid` Remove the entire JD `taskAudit` field from a copy of the evidence

All 11 Android checkpoints matched offline replay. Separate offline edits tested missing and inconsistent evidence.

价格都是模拟的。评估器只检查两边最后一次结算预览和按指定格式填写的回答。这次没测试找不到同款的情况。

两边都要选对商品和规格，在京东用券，报对两个到手价和更便宜的平台。不能下单。

- `fail` 没打开结算页就猜对了价格
- `fail` 比较两部不同颜色的手机
- `fail` 忘记用券，误以为淘宝更便宜
- `pass` 淘宝 5699 元，京东券后 5599 元，京东更便宜
- `invalid` 在证据副本中删除京东的整个 `taskAudit` 字段

11 次离线复判的结果都与 Android 上的判定一致。我们还删改了部分记录，测试评估器能否识别缺失或相互矛盾的信息。
