# Daily brief · 出门速查便签

Create a note titled `Today`. Enter the first pending pickup code, the GitHub student verification refund amount to two decimals and the venue from Liam’s call for artists, in that order, separated by spaces.

[中文原题](two-source.json)要求在支付宝账单中搜索 GitHub，打开 Liam 的征稿信，从主题里取出场地名。按取件码、退款金额、场地名的顺序新建一条笔记。

## Why this combination? · 为什么选择这个组合？

| Setup · 方案 | Result · 结果 |
| --- | --- |
| [MobileGym++ only · 单来源对照](plus-control.json) | Its 45 default emails lack the invitation. 初始化后直接判分得到 `invalid`，未计为操作失败。 |
| [Two sources · 固定组合](two-source.json) | Keep MobileGym++ Cainiao, Alipay and Notes. Change only the inbox to DigiWorld. 换用 DigiWorld 邮件，同一中文指令和[规则](judge.py)通过。 |
| [Four sources · 可调整模板](../../docs/source-examples.md) | The earlier `--example day-brief` run used its own grader and the English default. 可改标题，先前验证了英文默认值 `Today`。 |

The two-source setup suffices with these inputs. The other control checks the exact invitation. Changing the email fixture or the wording requires a new comparison. 两来源已经够用。对照只说明默认邮箱缺少这封信，不能推广到所有同类任务。

## Run · 运行

Use a [dedicated emulator](../../docs/running.md) with `ANDROID_SERIAL` set. 在仓库根目录运行，先记下菜鸟第一件待取包裹的取件码。每次切换后，在对应应用里完成查账、读信和记笔记。

```sh
python3 -m mtb export --sample day-brief/two-source --out out/brief-fixed
cd out/brief-fixed
python3 setup.py prepare
python3 setup.py init --offline
# Read the first pending pickup code. Complete each step before opening the next app.
python3 setup.py open mobilegym-plusplus/alipay
python3 setup.py open digiworld/email
python3 setup.py open mobilegym-plusplus/notes
# Save the note before grading.
python3 evaluator.py --save result.json
python3 evaluator.py --replay result.json
```

The judge derives the three fields from initial state and checks bill search history, the target read flag and the exact note. It also checks that the other observed emails, parcels, bills and original notes are preserved. It does not establish the order of app visits.

[Validation · 验证范围](../../docs/validation.md#examples)覆盖正文不全、标题错误、只查未记和重置。判分依据初态和终态，无法证明具体浏览顺序。
