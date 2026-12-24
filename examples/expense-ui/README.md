# Pro Expense · visible UI only

This [task](selection.json) explicitly requires a final screen. Set up the pinned, non-debuggable Android app in English with euros. Record a €12 expense named `Lunch`. Leave Home showing the entry under Recent, with weekly spending of €12 and income of €0.

```sh
python3 -m mtb export --selection examples/expense-ui/selection.json --judge examples/expense-ui/judge.py --out out/lunch
cd out/lunch
python3 setup.py init --serial SERIAL
```

On a new [test emulator](../../docs/running.md) select English, choose Euro, then use the + button. Enter `Lunch`, amount `12`, keep the default Food category and save. Leave Home visible.

```sh
python3 evaluator.py --serial SERIAL --save lunch.json
python3 evaluator.py --replay lunch.json
```

The [judge](judge.py) requires first-run language selection at initialization. It checks that the name, amount and currency belong to the same visible row, plus the current weekly totals and English labels. Another foreground app or a missing hierarchy invalidates capture. A draft or the wrong currency fails. Screen evidence cannot certify database contents, permanence, category or the action path. The test uses the default text size and a 1080 × 2400 screen at 480 dpi.

`ui:visible` is opt-in. Android UI Automator returns the active accessibility hierarchy. Only the test package's non-password nodes are retained. Ordinary text can still contain private information. Use an isolated test device, avoid real accounts and keep all snapshots local.

Reproduce from the repository root on a fresh offline MTB test AVD with `python3 tools/check_expense_android.py --serial SERIAL --output out/expense-run`. The runner reinitializes the selected test app between trials. [Validation · 验证范围](../../docs/validation.md#examples)

## 中文

第一次打开时选择英语和欧元，新建一笔名为 Lunch 的 12 欧元支出并保存，停在首页。评估器核对同一条可见记录的名称、金额和币种，以及本周收支合计。只在任务明确要求界面结果时使用此方案。它无法证明已持久化、数据库没有其他记录或实际操作路径。若前台是其他应用或证据不可读，结果记为无效。
