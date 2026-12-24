# Examples · 实测案例

[Home](../README.md) · [中文首页](../README.zh-CN.md) · [Device guide](../docs/agent-workflow.md) · [运行指南](../docs/running.md) · [Validation · 验证范围](../docs/validation.md)

## Adapter examples · 单应用接入示例

These seven Android tests are available from each version’s details in the local catalog. The case counts below exclude these tests. Run `python3 -m mtb export --sample ID --out out/demo` with one ID from the table. Use a fresh output directory for each run.

这七项实测专门验证单个应用的接入，单独列在本地应用目录的版本详情里。点击任务名可下载两份脚本。也可以把下表的 ID 填进 `python3 -m mtb export --sample ID --out out/demo`，每次导出使用新目录。

| Sample ID | Android check · 验证内容 | Files and guides · 文件与说明 |
| --- | --- | --- |
| `mobileworld-mail/selection` | Reply with the code in a message · 回复邮件里的验证码 | [Mail · 邮件](mobileworld-mail/README.md) |
| `mobileworld-mall/selection` | Change just one item’s quantity · 只改一种商品的数量 | [Taodian · 淘店](../docs/taodian.md) |
| `gma-meituan/selection` | Add a dish without ordering · 只加购，不下单 | [Meituan with Docker · 美团](../docs/meituan.md) |
| `gma-hmdp/selection` | Save one shop in Heima Dianping · 用黑马点评收藏指定店铺 | [Task · 任务](gma-hmdp/selection.json) · [Judge · 判分](gma-hmdp/judge.py) |
| `gma-mall/selection` | Add two iPhone 17 Pro phones in Mall · 在 Mall 加购两部 iPhone 17 Pro | [Task · 任务](gma-mall/selection.json) · [Judge · 判分](gma-mall/judge.py) |
| `gma-travel/selection` | Edit the name on a Travel profile · 修改 Travel 账号上的姓名 | [Task · 任务](gma-travel/selection.json) · [Judge · 判分](gma-travel/judge.py) |
| `gma-xiaoshiliu/selection` | Like a packing list on XiaoShiLiu · 在小石榴点赞新生行李清单 | [Task · 任务](gma-xiaoshiliu/selection.json) · [Judge · 判分](gma-xiaoshiliu/judge.py) |

For all [five GMA examples](../docs/gma.md), start local Docker with Linux amd64 support. In the export directory, run `python3 setup.py stop --serial SERIAL` with the same serial you used for setup before closing the emulator.

[五个 GMA 示例](../docs/gma.md)都需要本机 Docker 支持 Linux amd64 容器。测试结束后，在导出目录运行 `python3 setup.py stop --serial SERIAL`，用初始化时的设备编号替换 `SERIAL`，再关闭模拟器。

## Cases

Run `python3 -m mtb browse` and open **Examples**. Select a title to see the request, app choices, changes and grading checks. Of the 34 cases, 27 offer **View scripts** and **Download task ZIP**. The other 7 have reports only because some inputs, such as patches or audio, are unavailable in this release. **My Tasks** starts empty and tracks your own local attempts.

运行 `python3 -m mtb browse --lang zh`，打开「实测案例」。点击标题，查看任务需求、选用的应用、做过的改动和判分结果。34 个案例中，27 个支持「查看脚本」和「下载任务 ZIP」。另外 7 个用到了未随项目发布的补丁、音频等材料，只提供报告。「我的任务」记录你在本地尝试过的任务，首次打开时为空。

Use a case ID marked **ZIP** to export the featured setup from the repository root. Keep `setup.py` and `evaluator.py` together in a new directory. See [which versions were tested](../docs/validation.md#examples) before using the results.

在仓库根目录运行以下命令，导出[听歌日记](../docs/validation.md#coding-agent-trial)并查看脚本中的任务原文。想试其他案例时，换成下表中标有 **ZIP** 的案例 ID，并指定一个新目录。使用前请核对[实测版本和范围](../docs/validation.md#examples)。

```sh
python3 -m mtb.cases diary --out out/case-diary
python3 out/case-diary/setup.py describe
```

All 27 downloads have device checks or offline replay for the published script pair. These cases include scripted runs as well as tasks built by Coding Agents.

27 个可下载案例都有同版脚本的设备实测或离线复判记录。案例中既有用脚本操作设备的测试，也有 Coding Agent 独立构建的任务。

| ID | Task · 任务 | Changes · 改动 | Scripts · 脚本 |
| --- | --- | --- | --- |
| `diary` | [Keep a listening diary · 把歌名记进听歌日记](cases/diary) | L0 | ZIP · en |
| `prices` | [Compare checkout prices · 比较淘宝和京东的到手价](cases/prices) | L1, L2, L3 | ZIP · zh |
| `brief` | [Gather three errands in one note · 把三件事记在一条笔记里](../mtb/templates/rules/quick-note.py) | L0 | ZIP · en |
| `classes` | [Turn classes into separate to-dos · 把课表里的每门课变成独立待办](initial-state/README.md) | L1 | ZIP · en |
| `contacts` | Merge five contact cards under one name · 把同一个人的五张名片合并到一起 | L1, L3 | Report only · 仅报告 |
| `sms` | [Log incoming debit alerts · 收到扣款短信后自动记账](cases/sms) | L4 | ZIP · zh |
| `music-mirror` | Create matching playlists on two services · 在两个平台建同名歌单 | L0 | ZIP · en |
| `bank-note` | [Match a bank email and text before saving the amount · 核对银行邮件和短信，再记下金额](initial-state/README.md) | L1 | ZIP · en |
| `spotify` | Remove an album in one action · 从歌单中一次移除整张专辑 | L1, L3 | Report only · 仅报告 |
| `pickup-two` | Save two pickup codes in order · 按顺序记下两个取件码 | L0 | ZIP · zh |
| `song` | [Save the same recording across services · 在网易云音乐收藏 Spotify 里的原曲](custom-initializer/README.md) | L1 | ZIP · zh |
| `receipt` | [Send a receipt summary on Slack · 用 Slack 私信发送收据摘要](cases/receipt) | L2 | ZIP · zh |
| `voicemail` | Send details from an unheard voicemail · 听写语音留言，把门牌号和时间发给自己 | L1, L4 | Report only · 仅报告 |
| `copy-notes` | [Make working copies of two notes · 给两条笔记各留一份副本](patch-business/README.md) | L1, L3 | ZIP · en |
| `clean-sms` | Clear old messages without losing family instructions · 清理过期短信，留下家人的重要嘱咐 | L1, L3 | Report only · 仅报告 |
| `parcel` | [Confirm a pickup in the north lobby · 确认北侧大厅的包裹已领取](../docs/local-web.md) | L4 | ZIP · en |
| `mute` | Silence one conversation and keep other alerts · 只把一条短信会话设为免打扰 | L1, L3 | Report only · 仅报告 |
| `classes-weekly` | Schedule exactly thirteen weekly classes · 每周排一节课，第 13 次后停止 | L3 | Report only · 仅报告 |
| `alarm` | Skip just one recurring alarm · 只跳过明天的闹钟 | L1, L3 | Report only · 仅报告 |
| `music-handoff` | Name a playlist after the current song · 用正在播放的歌名建歌单 | L0 | ZIP · en |
| `pickup-one` | Save the first pickup code · 记下第一个取件码 | L0 | ZIP · zh |
| `refund` | Save an Alipay refund in Notes · 把支付宝退款金额记到笔记里 | L0 | ZIP · zh |
| `price-watch` | Save the price of a pair of headphones · 记下 Amazon 上的耳机价格 | L0 | ZIP · zh |
| `price-note` | Send a headphone price to WeChat · 把耳机价格发到微信文件传输助手 | L0 | ZIP · en |
| `venue-calendar` | Put the exhibition venue on the calendar · 把征稿邮件里的展览场地记进日历 | L0 | ZIP · zh |
| `reorder` | Add the same water to the cart and report the previous total · 把上次买的水再加一箱到购物车 | L0 | ZIP · zh |
| `playlist` | Create an empty playlist · 新建一个空歌单 | L0 | ZIP · zh |
| `theme` | Apply the entire Iceberg theme · 换上整套「冰山」主题 | L0 | ZIP · zh |
| `email` | Mark just one invitation as read · 只把一封征稿信标为已读 | L0 | ZIP · zh |
| `expense` | Record a €12 lunch expense · 记一笔 12 欧元的午餐费 | L0 | ZIP · en |
| `bill-search` | Search Alipay bills for GitHub · 在支付宝账单里搜索 GitHub | L0 | ZIP · en |
| `add-ball` | Add one football to the Amazon cart · 把一个足球加到 Amazon 购物车 | L0 | ZIP · en |
| `create-playlist` | Create a playlist in DigiWorld Music · 在 DigiWorld Music 新建歌单 | L0 | ZIP · en |
| `like-current` | Like the current song in Sonora Music · 给 Sonora Music 正在播放的歌点「喜欢」 | L0 | ZIP · en |

`en` and `zh` indicate the instruction language in the scripts. Search for [SMS Tables](cases/sms/registry/local/sms-tables/site) (`mtb/sms-tables`) in App Catalog to preview the app or export its setup. To run the bookkeeping task with its evaluator, use the `sms` case. The case keeps its original ID `local/sms-tables`. Both use the same Android package, so install only one at a time.

`en` 和 `zh` 分别表示脚本中的任务指令为英文或中文。在应用目录里搜[行信](cases/sms/registry/local/sms-tables/site)（`mtb/sms-tables`），可以预览应用或单独导出初始化脚本。想试短信记账和判分，请下载 `sms` 案例。案例沿用原来的 `local/sms-tables`，两者的 Android 包名相同，同一台设备只能安装一份。

## Other configurations · 其他配置

Where available, use **Configure task** on a card or detail page to switch apps or adjust template settings. **View setup** shows a fixed configuration. Download a custom configuration from the task editor. The main case download and `mtb.cases` always use the featured setup. The **App setup** selection stays intact.

部分案例在卡片和详情中提供「配置任务」，可切换应用组合或调整模板参数。只有一种固定方案时，点「查看配置」了解细节。请在配置时单独下载所选方案。案例详情中的下载和 `mtb.cases` 始终使用该案例展示的配置，不会改变「应用初始化」中的选择。

The 11 fixed tasks below have 23 tested setups. The scripts can fetch their inputs on demand, subject to network availability, certificate validation and [upstream terms](../NOTICE.md). First runs require the appropriate build tools. The ZIP includes no APKs or research data.

下表的 11 个固定任务共实测了 23 种应用组合。导出前无需下载应用，ZIP 里也不包含 APK 或研究数据。首次运行 `prepare` 或 `init` 前，请装好所需的构建工具，核对[上游条款](../NOTICE.md)。只有上游资源可访问、证书有效且文件通过校验时，脚本才能自动获取资源。

For multi-app tasks, **Why this combination?** explains the choices. [Recorded comparisons](../docs/validation.md#examples) include single-source controls and their limits.

多应用任务的「为什么选择这个组合？」会解释选用这些版本的原因。[验证范围](../docs/validation.md#examples)还列出了只用同一来源的应用做对照时的结果和限制。

## Pick a setup · 选择组合

| Task · 任务 | Setups · 组合数 | Sample ID · 示例 ID | Inputs and limits · 资源与限制 |
| --- | ---: | --- | --- |
| [Alipay refund to Notes · 把退款金额记进笔记](refund-note/README.md) | 9 | `refund-note/classic-fold` | 3 × 3 Alipay and Notes builds. `control` pairs two MobileGym++ apps. 九种组合都用同一套判分规则。 |
| [One pickup code · 记一个取件码](pickup-note/README.md) | 2 | `pickup-note/plus-one`, `pickup-note/scale-one` | MobileGym++ or ScaleWoB Cainiao. 选用 ScaleWoB 时，脚本会下载并校验菜鸟网页。 |
| [Two pickup codes · 按顺序记两个取件码](pickup-note/README.md) | 1 | `pickup-note/scale-two` | ScaleWoB Cainiao + MobileGym++ Notes. MobileGym++ 的菜鸟里一开始只有一个待取包裹，无法提供两个取件码。 |
| [NetEase playlist · 创建空歌单](playlist-variants/README.md) | 2 | `playlist-variants/appsim`, `playlist-variants/mobilegym` | AppSim and MobileGym++. 两个版本读取歌单的方式不同。 |
| [Iceberg theme · 换上整套「冰山」主题](apply-theme/README.md) | 3 | `apply-theme/mobilegym-plusplus`, `apply-theme/mobilegym`, `apply-theme/foldmobilegym` | Mock Theme Store only. 不改变 Android 桌面。 |
| [Daily brief · 出门速查笔记](day-brief/README.md) | 1 | `day-brief/two-source` | DigiWorld Email + MobileGym++ Cainiao, Alipay and Notes. 只换邮箱就能找到指定来信。 |
| [Plan a submission · 添加投稿准备日程](venue-calendar/README.md) | 1 | `venue-calendar/selection` | DigiWorld Email + MobileGym++ Calendar. 从邮件标题里找出场地名，给今天添加一条全天日程。 |
| [Save a price · 记录耳机价格](price-watch/README.md) | 1 | `price-watch/selection` | AppSim Amazon + MobileGym++ Notes. 核对型号、价格和购物车，无法证明浏览路径。 |
| [One email · 把一封邮件标为已读](mark-email-read/README.md) | 1 | `mark-email-read/selection` | DigiWorld. 恢复示例会话后核对已读状态。 |
| [Lunch · 记一笔午餐支出](expense-ui/README.md) | 1 | `expense-ui/selection` | Pro Expense. 只根据首页可见的内容判分。 |
| [JD repeat purchase · 把上次买的水加入购物车](reorder-jd/README.md) | 1 | `reorder-jd/selection` | PhoneWorld Research Source Edition. 从官方按需获取源码，限非商业学术研究。判分时用 `--answer` 传入上次订单的实付总额。 |

## Export from the repository root · 从仓库根目录导出

```sh
python3 -m mtb samples
python3 -m mtb show mobilegym/alipay
python3 -m mtb plan --sample refund-note/classic-fold
python3 -m mtb export --sample refund-note/classic-fold --out out/refund-demo
python3 out/refund-demo/setup.py describe
```

Use a new output directory for each export. Follow the linked task page for preparation and actions. In this example, Alipay is from MobileGym and Notes is from FoldMobileGym. `prepare` uses standard HTTPS validation. See the [ScaleWoB guide](../docs/adapters.md#scalewob-独立网页) for expired certificates and `--scalewob-dir`, or the [PhoneWorld guide](../docs/running.md#phoneworld-research-source-edition) for `--phoneworld-src`. Local input paths are optional. For `--offline`, first cache every required input and dependency or provide it locally.

每次导出请指定一个新目录，把两个脚本放在一起。具体步骤见各任务的说明页。用了 `--sample`，就不用再传说明页中的 `--selection` 和 `--judge`。如果改了指令、判分规则或应用版本，请用新的应用配置和可信的本地判分规则重新导出，保留原例作对照。再用专用测试机检查正确操作能否通过、错误操作能否被识别。

## Configurable examples · 可配置任务

The 10 templates and 11 fixed tasks share 18 cards. Three cases offer both a fixed setup and a template. Case `brief` uses template `day-brief`, `refund` offers `refund-log` and `pickup-one` offers `pickup-log`. For the other seven templates, the template key matches the case ID. Use `--example` with the template key to set the instruction language and any editable values. Recheck the task after edits.

10 个模板和 11 个固定任务共用 18 张卡片。其中 3 个案例既有固定方案，也有模板。`brief` 对应模板 `day-brief`，`refund` 对应 `refund-log`，`pickup-one` 对应 `pickup-log`。其余 7 个模板的名称与案例 ID 一致。想修改指令语言或参数时，点「配置任务」打开模板。若还有固定方案，请选「可调整」。命令行用 `--example` 指定模板名。修改后请重新验证。下表列出其中 4 个模板。

| Example · 示例 | How the apps work together · 应用分工 | `--parameter` |
| --- | --- | --- |
| `day-brief` · 4 sources | Save the pickup code from Cainiao (MobileGym++), refund amount from Alipay (MobileGym) and venue in Liam’s email (DigiWorld) in a single note (FoldMobileGym). 将取件码、退款金额和邮件中的场地名写入一条笔记。 | Note title · 笔记标题 `Today` |
| `music-mirror` · 3 sources | Like the current track in Sonora Music (MAI-Gym). Create playlists with the same prefix and track title in Music (DigiWorld) and NetEase Cloud Music (AppSim). 给当前歌曲点「喜欢」，再把前缀和歌名拼成歌单名，在另外两个应用里各建一个同名歌单。 | Playlist prefix · 歌单名前缀 `Trip` |
| `refund-log` · 2 sources | Save one Alipay refund (MobileGym) to Notes (FoldMobileGym). 把退款金额写进笔记。 | Note title · 笔记标题 `Refund` |
| `pickup-log` · 2 sources | Save the first pending code from Cainiao (MobileGym++) to Notes (FoldMobileGym). 把第一件待取包裹的取件码写进笔记。 | Note title · 笔记标题 `Locker` |

```sh
python3 -m mtb export --example day-brief --parameter Today --instruction-lang en --out out/day-brief
python3 -m mtb export --example music-mirror --parameter Trip --instruction-lang en --out out/music-mirror
```

[Template checks · 默认参数的验证范围](../docs/validation.md#examples)

For Chinese instructions use `--instruction-lang zh`. Run `python3 setup.py describe` in the chosen output directory to read the full task. 要用中文任务指令，导出时加上 `--instruction-lang zh`。在导出目录里运行 `python3 setup.py describe` 可以查看完整要求。

## MAI-Gym originals · MAI-Gym 原题

Open **Sources → MAI-Gym** and choose an app and original task ID to use MAI-Gym’s own instruction and grader. We directly replayed 3 of the 837 IDs across 42 apps. A configurable task such as `music-mirror` reuses the MAI-Gym check for liking a song and adds its own checks for both playlists.

在「来源库 → MAI-Gym → 原题」中选好应用和题号，就能使用原题的指令和判分器。42 个应用共提供 837 道原题，我们直接回放过其中 3 道。「实测案例」中的 `music-mirror` 沿用原题的规则检查是否给歌曲点了「喜欢」，还会核对另外两个平台里的歌单。

## Find tested tasks for one app · 从具体版本找任务

Version details and `mtb show` list tested tasks for the selected build. An entry in `tested_tasks` includes the exact `export_args`, the full set of apps, `required_local_flags` (empty for the current setups) and whether the evaluator needs an answer. Check the listed arguments before reproducing an example or an original MAI-Gym task.

在版本详情里查看已验证任务，或用 `python3 -m mtb show scalewob/cainiao` 对比 `python3 -m mtb show mobilegym-plusplus/cainiao`。只想安装应用时，在「应用初始化」中单独下载 `setup.py`。
