# Turn classes into separate to-dos · 把课表里的每门课变成独立待办

Turn only the events on the Classes calendar into separate, individually checkable tasks in Notes. Use each event title as the task text. Leave the tasks unchecked and preserve existing data.

## 1. Prepare the host · 准备主机

Use the matching Mobile Task Bridge checkout or portable release. The task source ZIP alone lacks the CLI. Review `NOTICE.md` and the scripts before running them.

使用同版 Mobile Task Bridge 仓库或便携包。任务源码 ZIP 本身不含 CLI。运行前请检查 `NOTICE.md` 和脚本。

| Tools · 工具 | Requirements · 运行条件 |
| --- | --- |
| Host · 主机 | Python 3.10+, JDK 21 (tested · 实测), `javac` and `keytool` on PATH |
| Android SDK | Platform 36, Build-Tools 36.0.0, Platform-Tools (`adb`), Android Emulator |
| System image · 系统镜像 | Android 13 (API 33) Google APIs, `arm64-v8a` or `x86_64` for your CPU · 与主机架构匹配 |

Set `ANDROID_HOME` to the SDK directory. Use npm and Node.js 24 (20.19+ on 20.x or 22.12+ also works). Run `prepare` online to fetch build dependencies and the pinned apps from MobileGym++ (Calendar and Notes).

将 `ANDROID_HOME` 指向 SDK 目录。安装 npm 和 Node.js 24（也支持 20.x 中的 20.19 及以上版本，或 22.12 及以上版本）。首次运行 `prepare` 需联网获取 MobileGym++ 日历和笔记的固定版本和构建依赖。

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
python3 -m mtb community export classes@1 --out out/classes
cd out/classes
python3 setup.py describe
python3 setup.py prepare
python3 setup.py init --offline --serial SERIAL
```

In Calendar, check the events on the Classes calendar for 18 December 2026 (UTC+8). Switch to Notes and save each title as a separate unchecked to-do. Use the emulator’s recent apps or the command below to switch.

在日历中查看 Classes 日历里 2026 年 12 月 18 日（东八区）的课程。切换到笔记，把每个课程名分别保存为一条未勾选的待办。可用模拟器的最近任务界面或下面的命令切换应用。

```sh
python3 setup.py open mobilegym-plusplus/notes --serial SERIAL
```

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

The test script used known event titles. The saved to-dos cannot show whether the operator opened the event details.

Require separate, unchecked entries for Physics and Art. Keep the old to-do, both notes and all calendar events intact.

- `fail` Add only one class
- `pass` Add both classes as separate unchecked items
- `fail` Check off Art but leave Physics open
- `fail` Include Staff from the Work calendar

The Android script ran 6 checks. All 6 verdicts matched offline replay after migration to the Python initializer.

测试脚本预先知道课程名。只看最后的待办列表，无法确认操作时有没有查看日程详情。

只新增 Physics 和 Art 两条未勾选的待办。原来的待办、两条笔记和全部日程都要保留。

- `fail` 只添加一门课
- `pass` 为两门课各建一条待办，都不勾选
- `fail` 只勾选 Art，保留 Physics 未完成
- `fail` 把 Work 日历里的 Staff 也加了进去

改用 Python 函数准备初始数据后，脚本在 Android 上重新测试了 6 种情况。离线重新判分的结果全部一致。
