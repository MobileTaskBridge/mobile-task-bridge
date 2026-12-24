# Examples by source · 按来源试跑

[English README](../README.md) · [中文首页](../README.zh-CN.md) · [Setup](running.md) · [判分器](authoring.md) · [Source terms](../NOTICE.md)

Run commands from the repository root with a fresh output directory. Exporting writes local scripts. Only run initialization on a dedicated Android test device. Use `python3 -m mtb show APP_ID` to inspect the version and required inputs before setup.

从仓库根目录执行，使用新的输出目录。导出只生成本地文件。初始化前，用 `python3 -m mtb show 应用ID` 核对版本和输入。只在专用 Android 测试机上操作。

## Start with a four-source task · 从四来源任务开始

```sh
python3 -m mtb export --example day-brief --instruction-lang en --out out/brief
cd out/brief
python3 setup.py describe
python3 setup.py prepare
python3 setup.py init --serial SERIAL --offline
```

Replace `SERIAL` with the test emulator's serial. Through the UI, copy the first pending pickup code from Cainiao, the specified refund amount from Alipay and the venue in Liam’s email into a new note. Follow the exact instruction printed by `describe`. Use `python3 setup.py open APP_ID` to switch apps when needed. The judge checks the ordered contents, the bill search, the email state and the preserved records.

把 `SERIAL` 替换为测试模拟器序列号。可将导出语言改为 `--instruction-lang zh`。按 `describe` 的指令，在界面上把菜鸟首件待取码、支付宝指定退款金额和 Liam 邮件中的场地名依次写进新笔记。需要切换应用时运行 `python3 setup.py open 应用ID`。判分检查内容和顺序、账单搜索、邮件状态及原记录。

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
cd ../..
```

Keep evidence private. Replay compares the same saved state. A correct code alone cannot establish that the agent visited Cainiao. [Recorded checks](validation.md#examples) cover the English defaults.

证据留在本机。离线复判使用同一份已存状态。取件码正确本身无法证明代理访问过菜鸟。改动参数后重新做正反例验证。

## Export a graded task · 导出含判分规则的任务

Each command below exports `setup.py` and `evaluator.py`. Use the same preparation and scoring sequence as above, in the matching directory. 在对应输出目录中依次准备、初始化、操作、判分。表中每条命令都包含判分规则。

| Source · 来源 | From the repository root · 在仓库根目录执行 | What is checked · 检查内容 |
| --- | --- | --- |
| MobileGym++ | `python3 -m mtb export --sample pickup-note/plus-one --out out/parcel` | One pending parcel code in a new note. 把唯一待取码写入新笔记。 |
| MobileGym | `python3 -m mtb export --sample refund-note/classic-classic --out out/refund` | Alipay search and the refund in Notes. 搜索 GitHub，将指定退款金额写进笔记。 |
| FoldMobileGym | `python3 -m mtb export --sample apply-theme/foldmobilegym --out out/theme` | Apply the entire Iceberg theme inside the mock store. 检查模拟商店内的整套冰山主题。 |
| ScaleWoB | `python3 -m mtb export --selection examples/pickup-note/scale-two.json --judge examples/pickup-note/judge.py --out out/two` | Check the pinned source and two pending codes before a new run. 仅在获得授权且官方页面可用时冻结，验证页面版本和两件待取包裹，再按顺序记入 MobileGym++ 笔记。需在当前页面复验。 |
| AppSim | `python3 -m mtb export --sample playlist-variants/appsim --out out/playlist` | One empty NetEase playlist and preserved prior playlists. 只新增一个指定空歌单。 |
| DigiWorld | `python3 -m mtb export --sample mark-email-read/selection --out out/mail` | Restore the session, then mark only Liam’s target email read. 恢复初始会话，仅把目标邮件标为已读。 |
| MAI-Gym | `python3 -m mtb export --app maigym/marlin_mail --mai-task T12_undo_archive --out out/undo` | The upstream grader checks the archive and undo events. 上游判分器核对归档与撤销动作，准备后查看完整题面。 |
| PhoneWorld | `python3 -m mtb export --sample reorder-jd/selection --out out/reorder` | Cart delta and prior total paid. 检查加购与历史实付总额，见下文。 |
| F-Droid catalog · 开源项目目录 | `python3 -m mtb export --sample expense-ui/selection --out out/lunch` | Visible Lunch entry and totals on Home. 按[说明](../examples/expense-ui/README.md)设置语言及货币，检查首页可见支出与合计。此例的安装包由 AndroidWorld 固定。 |
| Mobile Task Bridge | `python3 -m mtb.cases sms --out out/sms` | Log each eligible transaction once in [SMS Tables](local-web.md#sms-tables--行信). 检查行信是否只记录符合规则的扣款，并按交易号去重。 |

**PhoneWorld** is for non-commercial academic research under the [upstream license](https://github.com/EthanLeo-LYX/PhoneWorld/blob/7d3868adf4163aebb9a3f51babc124a81994d729/LICENSE). Keep compiled APKs local and cite the [paper](https://arxiv.org/abs/2605.29486). Supply the same actual answer to both commands below in `out/reorder`. 仅限非商业学术研究。请遵守上游许可和引用要求。将 `AMOUNT` 换成代理实际回答的历史实付金额，两次使用同一回答。

```sh
python3 evaluator.py --serial SERIAL --answer AMOUNT --save result.json
python3 evaluator.py --replay result.json --answer AMOUNT
```

## Standalone versions · 单独部署的应用

| Version | Evidence | Test |
| --- | --- | --- |
| `mobileworld/mail` | Latest local send · 最后一封发信 | [Reply with the requested code](../examples/mobileworld-mail/README.md) |
| `mobileworld/mall` | SKU quantities · 各规格的购物车数量 | [Change one item in Taodian](taodian.md) |
| `gma/meituan` | MongoDB cart and order count · 数据库购物车和订单数 | [Add a McDonald’s item · 加购麦当劳餐品](meituan.md) |
| `gma/mall` | Cart, addresses and order count · 购物车、收货地址和订单数 | [Inspect the shopper account · 核对买家账户](gma.md) |
| `gma/travel` | Name, username and sign-in email · 姓名、用户名和登录邮箱 | [Update the profile name · 修改个人资料中的姓名](../examples/gma-travel/selection.json) |
| `gma/hmdp` | Favorite shop IDs, names and addresses · 收藏店铺的 ID、店名和地址 | [Save one restaurant · 只收藏指定餐厅](../examples/gma-hmdp/selection.json) |
| `gma/xiaoshiliu` | Liked and saved posts, followed accounts · 点赞、收藏和关注的对象 | [Like one packing list · 给一篇行李清单点赞](../examples/gma-xiaoshiliu/selection.json) |

For example, export the HMDP task with `python3 -m mtb export --sample gma-hmdp/selection --out out/restaurant`. Each [GMA app](gma.md) runs its own backend in local Docker. After saving evidence, run `python3 setup.py stop --serial SERIAL` in the export directory.

以黑马点评为例，运行 `python3 -m mtb export --sample gma-hmdp/selection --out out/restaurant` 可导出收藏餐厅任务。按 [GMA 运行说明](gma.md)准备服务。保存判分证据后，在导出目录用原设备编号执行 `python3 setup.py stop --serial SERIAL`。

## Independent clients · 独立开源客户端

```sh
python3 -m mtb export --app upstream/fossify-calendar --out out/calendar
python3 -m mtb export --app upstream/tempus --out out/tempus
```

The first command uses F-Droid’s Fossify Calendar. The second uses the developer’s Tempus release. Music streaming requires a compatible server such as Navidrome. Installing the client does not provision an account or reproduce the GMA server. Neither export includes a task-specific grading rule. Inspect a clean first run before adding one.

前者使用 F-Droid 提供的日历，后者使用上游发布的 Tempus。在线播放需要另行配置 Navidrome 等兼容服务。初始化只部署客户端，不创建账号或恢复 GMA 服务。两者的判分器都是模板。先核对初态，再按[可见界面示例](../examples/expense-ui/judge.py)选择明确可读的验收条件。在对应目录采集操作前后状态，回到仓库根目录运行 `python3 -m mtb compare` 查看差异。

```sh
python3 evaluator.py --serial SERIAL --capture-only --save before.json
# Perform the task through the UI. 在界面上完成操作。
python3 evaluator.py --serial SERIAL --capture-only --save after.json
```

To use visible text, declare `ui:visible` in `observe` for the selected app and re-export with your own local judge. `--capture-only` records evidence without a score. 如需核对可见文字，在选择文件中为对应应用声明 `ui:visible`，再用本地规则重新导出。只采集状态不会产生分数。

## Inspect a reference · 检查仅收录版本

These commands inspect metadata without installing anything. For an alternative, check the required account, package, initial state and grading evidence separately. 下列命令只查资料。替换应用前需重新核对账号、包名、初始数据和判分证据。

| Source · 来源 | Inspect · 查看版本 | Evidence to check · 上游核查入口 |
| --- | --- | --- |
| [GMA](https://github.com/Tongyi-Zhiwen/GMA/tree/a590450a2c0cecac7fd8fa90b2dc7f05842f42db) | `python3 -m mtb show gma/tempus` | Compare the debug package and Navidrome state. 对照调试包和服务端数据。 |
| [MobileWorld](https://github.com/Tongyi-MAI/MobileWorld/tree/037938836d96cde6923da7052f1b529e2e5eb451) | `python3 -m mtb show mobileworld/messages` | Check the specific Mail or messaging client. 核对收件人和消息服务。 |
| [Trace2World](https://huggingface.co/datasets/LEONW24/Trace2World) | `python3 -m mtb show trace2world/meituan` | Access is gated. Inspect the package, state service and grading manifest after approval. 获得授权后核对环境、状态服务和判分清单。 |
| [Android system · 系统组件](https://play.google.com/store/apps/details?id=com.google.android.dialer) | `python3 -m mtb show system/google-dialer` | Verify the package on the intended image. 核对镜像预装包，避免修改个人设备的默认拨号器。 |
