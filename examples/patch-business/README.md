# Duplicate selected notes · 批量创建笔记副本

[MobileGym++ Notes](https://github.com/OpenMobile2/MobileGym-plusplus/tree/2a5d792f64fecec9b6321f23265a1bddf324fec0/system/Notes) · [L2/L3 file additions](../../docs/patches.md) · [Android run](results.json)

Make working copies of **Park day** and **Rain plan**, retaining the original text and folders. Add ` (copy)` to each new title, leave **Park day old** and all originals intact, and preserve the existing to-do. The synthetic input is in [initializer.py](initializer.py).

This L3 example adds [a reusable bulk action](CopyNotes.tsx) to the Notes selection toolbar. It creates new plain text notes using the app's own store. Private, locked, deleted and attachment-bearing notes are excluded. Pins and reminders are not copied. The [judge](judge.py) accepts the same saved result created manually. It reads the starting notes to check the content, counts and folders and rejects changes to originals or to-dos.

原版笔记的多选工具栏包含置顶、移动到、设为私密和删除。这个 L3 扩展增加“创建副本”，复用应用自身的新建逻辑分配 ID 和时间。它适用于单选和多选的普通文本笔记，只复制正文、文件夹和追加后缀的标题。选中锁定、私密、已删除或带附件的笔记会禁用该操作。本题要求复制 Park day 与 Rain plan，保留原文和旧待办，不要选中 Park day old。判分只核对保存结果，手工完成等价操作也可得分。

## Build · 导出

Review [register.py](register.py), the component and [source terms](../../NOTICE.md). After the user approves both the synthetic notes (L1) and the added action (L3), run from the repository root. The registration script creates a new local extension and refuses to overwrite one. Skip registration if the same extension already exists. Check the digest from `extensions` against the pin below before using it. Use the [Android tools](../../docs/agent-workflow.md#run-on-a-dedicated-emulator) and Node 24 with npm for the live build.

在项目根目录操作。这次改动会替换三篇笔记和一项待办（L1），并为多选工具栏增加一项操作（L3）。核对上游条款和两项授权后再注册扩展。注册不会覆盖已有目录，已登记时从检索命令开始。核对摘要和版本后，在新的输出目录导出。

```sh
D=examples/patch-business
python3 "$D/register.py"
python3 -m mtb extensions "duplicate notes"
PIN=mobilegym-plusplus/notes/duplicate-text@5db0f8e7505cad8e53ef237fe38f0458f672f995a9953354be35d2ccdc65db1c
python3 -m mtb plan --selection "$D/selection.json" --initializer "$D/initializer.py" --extension "$PIN"
python3 -m mtb export --selection "$D/selection.json" --initializer "$D/initializer.py" \
  --extension "$PIN" --allow L1 --allow L3 --judge "$D/judge.py" --out out/copy
python3 out/copy/setup.py prepare
python3 -m mtb emulator
```

## Run · 验收

In another terminal at the repository root, use the disposable emulator serial printed above. The [scripted GUI run](check_android.py) expects the default API 33 emulator display, 1080 × 2400 at 480 dpi. It resets only the matching Notes test package. Use a fresh output directory per run. Keep the resulting `copy-evidence/` data private.

在第二个终端换成专用模拟器的实际序列号。脚本按示例设备坐标执行，每次只重置匹配的测试包。脚本将每个阶段的原始快照保存在本机，勿分享或提交。

```sh
export ANDROID_SERIAL=emulator-5592
cd out/copy
python3 ../../examples/patch-business/check_android.py
```

For manual testing, run `python3 setup.py init --offline`, long-press **Park day**, select **Rain plan** and tap **创建副本** (Duplicate). Save and replay with `python3 evaluator.py --save correct.json` and `python3 evaluator.py --replay correct.json`. Use `python3 setup.py init --offline --reset` between attempts. Repeat with only the first note or the wrong pair. A negative example exits with code 1, while invalid evidence exits with code 2.

手工验收时长按 Park day 进入多选，再选 Rain plan，点“创建副本”。检查两份新笔记，随后保存并离线复判。重置后只复制一篇，或将第二篇换成 Park day old，均应判负。

## Evidence · 实测记录

The original run predates the migration to Python initializers. New exports use the same starting records with new script digests. On 2026-12-22 we used Android 13 ARM64, offline, and the versions and digests in [results.json](results.json). A comparison install using the same seed without `--extension` lacked the bulk copy button. The UI check only concerns this toolbar. Compare on separate fresh emulators because both builds use the same seeded package ID. We uninstalled our own test package between builds on the disposable device. Raw screenshots and device snapshots stay out of the repository.

| Device check | Score | Replay |
| --- | ---: | --- |
| Untouched | 0 | matched |
| Only Park day | 0 | matched |
| Park day and Park day old | 0 | matched |
| Park day and Rain plan | 1 | matched |
| Rain plan and Park day | 1 | matched |
| Reset | 0 | matched |

表中记录来自迁移前的导出。新版初态函数复用相同的数据，脚本校验值会变化。原测试为脚本操作 Android GUI，针对一项任务、两种选择顺序。相同初态下比较原版和扩展版的工具栏，原版没有“创建副本”。两者包名相同，复现时使用不同的干净模拟器。实测仅覆盖上表中的普通文本笔记和既有待办，未验证附件、加锁、跨文件夹和关闭应用后的行为。离线复判摘要保留各阶段的哈希，原始设备快照未入库。
