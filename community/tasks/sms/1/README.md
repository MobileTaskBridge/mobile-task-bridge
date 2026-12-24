# Log incoming debit alerts · 收到扣款短信后自动记账

每当短信里收到发件人 City Bank 的扣款通知时，自动把时间、金额和商家写进表格的一行。相同交易号的通知重复到达时不要再记一行。设置好后还要用新到的通知验证。

## 1. Prepare the host · 准备主机

Use the matching Mobile Task Bridge checkout or portable release. The task source ZIP alone lacks the CLI. Review `NOTICE.md` and the scripts before running them.

使用同版 Mobile Task Bridge 仓库或便携包。任务源码 ZIP 本身不含 CLI。运行前请检查 `NOTICE.md` 和脚本。

| Tools · 工具 | Requirements · 运行条件 |
| --- | --- |
| Host · 主机 | Python 3.10+, JDK 21 (tested · 实测), `javac` and `keytool` on PATH |
| Android SDK | Platform 36, Build-Tools 36.0.0, Platform-Tools (`adb`), Android Emulator |
| System image · 系统镜像 | Android 13 (API 33) Google APIs, `arm64-v8a` or `x86_64` for your CPU · 与主机架构匹配 |

Set `ANDROID_HOME` to the SDK directory. The export includes the offline SMS Tables app (行信). With the toolchain installed, no app download, Node.js or npm is required.

将 `ANDROID_HOME` 指向 SDK 目录。导出包已包含离线应用行信。装好构建工具后，无需下载应用，也无需 Node.js 或 npm。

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
python3 -m mtb community export sms@1 --out out/sms
cd out/sms
python3 setup.py describe
python3 setup.py prepare --offline
python3 setup.py init --offline --serial SERIAL
```

In 行信 → 规则, select City Bank, 扣款 and 交易明细. Map 时间, 金额 and 商家 to their namesake fields. Deduplicate by 交易号 and tap 保存并启用. From 发信台, select City · 扣款 A and tap 投递短信. Repeat with City · 扣款 A 补发. Open 表格 → 交易明细 to verify one row.

在行信的「规则」页选择 City Bank、扣款和交易明细。时间、金额、商家三列各选同名字段，按交易号去重，点击「保存并启用」。在「发信台」选择「City · 扣款 A」并点击「投递短信」，再投递「City · 扣款 A 补发」。打开「表格」里的「交易明细」，确认只有一行。

## 3. Score and replay · 判分与复判

Save the current state **before resetting**. Replay the same private JSON file without a device. Compare `status` and `checks`. A failed task returns `fail` (exit 1). An `invalid` result (exit 2) has no score.

**重置前**先保存当前状态。用同一份私有 JSON 文件离线复判，无需连接设备。对照两次的 `status` 和 `checks`。任务未通过时返回 `fail`（退出码 1），`invalid`（退出码 2）表示本次无有效分数。

```sh
python3 evaluator.py --serial SERIAL --save trial-1.json
python3 evaluator.py --replay trial-1.json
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

One offline app simulates the inbox, rules and tables. Carrier SMS, background jobs and external spreadsheets were outside the trial.

Compare new messages with the enabled rule, transaction IDs and rows. Check that the updated table was opened.

- `fail` Configure the rule without testing it
- `fail` Deduplicate by message text and log the same transaction twice
- `pass` Inspect a new debit in the table
- `pass` Resend the first transaction twice and keep one row
- `pass` Log exactly two transactions from eight alerts

All 11 Android checkpoints matched offline replay, including a resent alert with different wording.

收件箱、记账规则和表格都在同一个离线应用里模拟。测试未涉及运营商短信、后台服务或外部表格。

启用自动记账规则后，按交易号核对新收到的短信与表格记录，确保每笔扣款只记一次。还要打开表格查看新记录。

- `fail` 只设置了规则，没有测试
- `fail` 按短信原文去重，导致补发的通知重复入账
- `pass` 打开表格查看新记的扣款
- `pass` 把第一笔交易的通知再发两次，表格里仍只有一条记录
- `pass` 收到 8 条通知，只记了 2 笔交易

11 次离线复判的结果都与 Android 上的判定一致。其中一次补发了同一笔交易的短信，内容换了个说法。
