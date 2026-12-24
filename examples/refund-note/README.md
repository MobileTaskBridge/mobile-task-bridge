# Record a refund in Notes · 退款记笔记

> 在支付宝账单里搜 GitHub，找到学生认证指导的退款。帮我在笔记里新建一条标题为 GitHub 的笔记，正文只写退款金额（数字，保留两位小数）。保留其他笔记，不改账单。

Search Alipay bills for GitHub. Find the refund for student verification assistance. Create one note titled `GitHub` with only the refund amount to two decimal places. Preserve the other notes and leave the bills untouched.

## Choose a pair · 选一组实现

Each link is an exact selection for [one local rule](judge.py). The row chooses Alipay and the column chooses Notes. All nine pairs passed two scripted Android runs. Each pair uses two isolated packages, including the three pairs from the same project.

| Alipay ↓ / Notes → | MobileGym | MobileGym++ | FoldMobileGym |
| --- | --- | --- | --- |
| MobileGym | [classic-classic](classic-classic.json) | [classic-plus](classic-plus.json) | [classic-fold](classic-fold.json) |
| MobileGym++ | [plus-classic](plus-classic.json) | [control](control.json) | [plus-fold](plus-fold.json) |
| FoldMobileGym | [fold-classic](fold-classic.json) | [fold-plus](fold-plus.json) | [fold-fold](fold-fold.json) |

## Run from the repository root · 在仓库根目录操作

```sh
python3 -m mtb plan --selection examples/refund-note/classic-fold.json
python3 -m mtb export --selection examples/refund-note/classic-fold.json \
  --judge examples/refund-note/judge.py --out out/refund
python3 out/refund/setup.py describe
python3 out/refund/setup.py prepare
python3 -m mtb emulator
```

Leave the test emulator running. In another terminal use the printed serial in place of `SERIAL`. The [build requirements](../../docs/agent-workflow.md) include Android SDK, JDK, Node and npm. First preparation uses public GitHub and npm inputs. Check [software and data terms](../../NOTICE.md).

```sh
cd out/refund
python3 setup.py init --offline --serial SERIAL
```

In Alipay open **我的 → 账单 → 搜索交易记录**, search for `GitHub` and read the refund row. Run `python3 setup.py open foldmobilegym/notes --serial SERIAL` for this pair. Use **+ → 文本笔记** to add the note. Allow the editor to save before checking.

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
```

## What is checked · 验收边界

[The operator](../../tools/check_refund_android.py) reads a single visible refund row through UIAutomator. It transfers the amount by typing. [The evaluator](judge.py) looks up the unique transaction in the initial bills, checks the new search history, compares bill records and verifies one new active note by ID. The WebView process must stay alive. A history entry cannot prove which row a person read or the exact order of actions. No inter-app sharing service, real payment, external account or model call is involved.

行对应支付宝，列对应笔记。换用其他组合时修改选择文件、输出目录以及 `open` 的目标 ID。三种支付宝的账单位置并不完全一致。笔记编辑器自动保存，标题和正文需分别输入。每个组合实测未操作、只检索、只写金额、完整操作、改错标题、重置六个阶段。只有完整操作通过。新任务请重新验证字段和验收条件。

[Validation · 验证范围](../../docs/validation.md#examples) · [Reproduction · 复跑](../../docs/development.md)
