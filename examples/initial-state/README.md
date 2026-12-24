# Reusable initial data · 可复用初态

These L1 examples use self-contained Python functions. Review them before running. The export commands below assume explicit permission to replace the selected collections and add synthetic SMS threads. The [input reference](../../docs/initial.md) describes collection replacement and SMS additions. Open a terminal at the repository root and set `ANDROID_SERIAL` to a disposable [test emulator](../../docs/running.md). Use a fresh output directory.

示例会替换指定的日历、邮件、笔记与待办集合，并在模拟短信中追加两个会话。请先审查对应初态函数并确认用户已授权本例的 L1 改动。下列命令在仓库根目录执行。先按[运行指南](../../docs/running.md)准备专用 Android 模拟器，运行 `adb devices` 找到它的序列号，设置 `ANDROID_SERIAL`。以下命令使用未占用的输出目录。请逐步执行，首次判分和重置后的判分都应返回 `fail`（退出码 1）。若得到 `invalid`（退出码 2），先检查设备或初始数据。

```sh
# Replace this example serial with your disposable emulator's serial.
export ANDROID_SERIAL=emulator-5554
```

```sh
python3 -m mtb export --selection examples/initial-state/selection.json \
  --initializer examples/initial-state/initializer.py --allow L1 \
  --judge examples/initial-state/judge.py --out out/receipt
cd out/receipt
python3 setup.py prepare
python3 setup.py init --offline
python3 evaluator.py
```

The untouched state should fail (exit 1). An invalid result (exit 2) indicates a setup or evidence problem. In Mail, open All Inboxes, then the Demo Bank receipt. Switch apps one step at a time.

在邮箱的 All Inboxes 中打开 Demo Bank 收据。运行下列第一条切换命令，在短信应用里打开同一银行的对应会话。

```sh
python3 setup.py open mobilegym-plusplus/sms
```

Open the matching SMS conversation. Now switch to Notes.

```sh
python3 setup.py open mobilegym-plusplus/notes
```

Save a new note titled `Receipt` containing only the matching amount and currency separated by a space. Leave the editor and wait for the save to finish. Scoring and replay should both pass. After reset the same task should fail again. Keep `result.json` private.

在笔记中新建标题为 `Receipt` 的记录。正文只填两处一致的金额和币种，中间用一个空格隔开。退出编辑并等待保存完成。现场判分和离线复判均应通过。重置后判分应再次失败。请妥善保管 `result.json`。

```sh
python3 evaluator.py --save result.json
python3 evaluator.py --replay result.json
python3 setup.py init --offline --reset
python3 evaluator.py
```

[收据任务](selection.json)用[初态](initializer.py)对齐银行邮件与短信。[规则](judge.py)从初态取值，检查两边由未读变为已读、原有记录未变且只多一条正确笔记。无法证明读消息的先后或具体手势。完成后重置应再次失败。

To review the proposed changes to each app first, run `python3 -m mtb batch examples/initial-state/batch.json`. With permission for both tasks, export the two pairs at once from the repository root with `python3 -m mtb batch examples/initial-state/batch.json --allow L1 --out out/initial`. The `receipt` folder contains the same files. For `c05`, inspect each event's calendar account and create separate unchecked to-dos in Notes for just the Classes events. Preserve the existing to-do and both notes. See the [task](classes-selection.json), [fixtures](classes-initializer.py), [judge](classes.py) and [GUI replay](../../tools/check_initial_android.py).

[批量清单](batch.json)中的 C05 使用三个日程，其中两个属于课程日历。不得把工作日程写入待办。验收时每个待办独立且未完成。回放另外勾选其中一项，确认其余条目保持未勾选。


For the calendar pair alone, review the [initializer](classes-initializer.py) and the [task](classes-selection.json). With approval, export from the repository root.

单独导出课程任务时，在仓库根目录执行。示例替换三个日程、两篇笔记与一项待办。收据与课程共用同一测试笔记包，请勿并行运行这两题。

```sh
D=examples/initial-state
python3 -m mtb export --selection "$D/classes-selection.json" \
  --initializer "$D/classes-initializer.py" --allow L1 --judge "$D/classes.py" --out out/classes
```
