# 按来源接入模拟应用

[本地使用](running.md) · [任务与判分](authoring.md) · [上游清单](../mtb/data/sources.json) · [来源与已知缺口](sources.md)

目录按名称聚合，实际选择使用 `来源/实现` ID。未公开可交互网页时，网页只提供实际存在的截图、整机、名单、项目页或本地预览说明。快照中的链接指向上游现有网站，可能变化。导出时以锁定的版本为准。

| 来源 | 收录 | 可导出 | 如何预览 | Android 与判分依据 |
| --- | ---: | ---: | --- | --- |
| MAI-Gym | 49 | 42 | [单应用目录](https://tongyi-mai.github.io/MAI-Gym/) | 42 个可打包 WebView，7 个商业克隆仅有展示。读状态、动作和受理事件，支持原题检查 |
| MobileGym++ | 63 | 63 | [整机页](https://os-copilot.github.io/OpenMobile2-Sim/) | 按应用构建独立 WebView，保留共享 OS。61 项读到非空应用字段 |
| AppSim | 17 | 17 | [官方截图](https://acrab-agentic-labs.github.io/AppSim/#gallery) | 上游 APK。通过可调试测试包查看已选 JSON |
| DigiWorld | 15 | 15 | [本地场景浏览器](https://github.com/facebookresearch/digiworld/blob/2c1e0d5e63307c34ed3615106320a6fc107b3e0b/digiworld/demos/scenario_explorer_demo/README.md) | APK、可选会话恢复、官方备份、只读 SQLite 列 |
| ScaleWoB | 93 | 93 | [官方目录](https://scalewob.github.io/#/environments) | 按应用从官方冻结网页，单独打包。可读取页面状态或本地存储。依赖内容站和 CDN 的可用性 |
| MobileGym | 27 | 27 | [整机演示](https://mobilegym.dev/sim/) | 独立 WebView。25 项有非空应用字段，6 项初态有变化 |
| FoldMobileGym | 37 | 37 | [折叠屏本地部署](https://github.com/NaiboWang/FoldMobileGym/blob/4cdd31e69cadbea019159c918104810f07650691/README.md) | 30 个默认模块及 7 个显式启用模块可打包，36 项有非空应用字段。手机布局 |
| Trace2World | 50 | 0 | [应用名单和部分截图](https://tongyi-mai.github.io/trace2app/#environments) | 上游需人工审批。公开文件清单可见 20 个应用目录，服务端按会话判分 |
| PhoneWorld | 34 | 34 | [研究版构建与验证](adapters.md#phoneworld-研究源码版) | 从官方获取所选应用源码并校验。在本地编译研究版 Kotlin，调试包只读 SQLite。限非商业学术研究 |
| GMA | 21 | 5 | [本地 noVNC](https://github.com/Tongyi-Zhiwen/GMA/blob/a590450a2c0cecac7fd8fa90b2dc7f05842f42db/README.md#L107-L161) | [五款应用](gma.md)均可单独安装。各自运行本地 Docker 后端，按任务读取演示账号的数据库记录 |
| MobileWorld | 15 | 2 | [项目站](https://tongyi-mai.github.io/MobileWorld/arena)与[本地 VNC](https://github.com/Tongyi-MAI/MobileWorld/blob/037938836d96cde6923da7052f1b529e2e5eb451/docs/development.md#L8-L22) | [合成邮箱](../examples/mobileworld-mail/README.md)与[淘店购物车](taodian.md)可分别导出 |
| 独立开源项目 | 79 | 77 | [包版本与首屏](../mtb/data/catalog.json) | 按 AndroidWorld 记录、F-Droid 索引或开发者发行包固定版本。`upstream/tempus` 与 GMA 内的适配版本分开选择 |
| 独立系统组件 | 1 | 0 | [Google Phone](https://play.google.com/store/apps/details?id=com.google.android.dialer) | AndroidWorld 使用的系统拨号器，其余系统组件保留整机标签 |
| Mobile Task Bridge | 1 | 1 | 目录内搜索「行信」，可在本地预览[自建应用](local-web.md#sms-tables--行信) | 离线 WebView，`window.MTB.snapshot()` 提供合成短信、记账规则、表格和事件记录 |

“仅收录”表示当前代码没有对应的 Android 安装方案。用 `python3 -m mtb show trace2world/alipay` 查 `missing_input` 和 `other_plans`。目录可提示同名的其他实现。换用前需核对数据与功能。

## 可以单独部署的 MobileWorld 和 GMA 应用

可以与目录中的其他可导出应用组合。每个版本默认采集下列证据，无需设置 `observe`。正式适配的包和原始整机镜像可能存在差异，按完整实现 ID 选择。

- [MobileWorld 邮件](../examples/mobileworld-mail/README.md) `mobileworld/mail` 使用上游子模块发布的 APK。`app.mails` 是合成收件箱，支持在获得初态授权后用 `--initializer` 和 `ctx.seed` 写入。`last_sent` 只记录最后一封发信，不能证明是否读过邮件、点击了哪个按钮或是否重复发送。
- [MobileWorld 淘店](taodian.md) `mobileworld/mall` 本地构建预登录的 H5。第一次启动时填充 20 个 SKU，重开后保留用户改动。`app.cart` 给出 SKU 到数量的映射。不要按购物车总数或每次启动可能变化的行 ID 判分。
- [GMA 美团](meituan.md) `gma/meituan` 从 MongoDB 读取演示账号的购物车 `cart` 和订单数 `orders`。
- GMA 商城 `gma/mall` 从 MySQL 读取买家的购物车 `cart`、收货地址 `addresses` 和订单数 `orders`。同名的 `mobileworld/mall` 是淘店，两者的初态和判分字段不同。
- GMA 旅行 `gma/travel` 可以核对个人资料中的 `first_name`、`last_name`、用户名和登录邮箱。
- GMA 黑马点评 `gma/hmdp` 从两个 MySQL 分库读取演示账号收藏的店铺，按店铺 ID 去重。每条 `favorites` 记录包含店名、地区和地址。
- GMA 小石榴 `gma/xiaoshiliu` 可以比较点赞 `likes`、收藏 `collections` 和关注 `follows` 的对象 ID。

[五款 GMA 应用](gma.md)通过 ADB 反向端口转发连接各自的 Docker 服务。在线判分需要对应的服务仍在运行。先保存证据，再用 `setup.py stop` 释放当前实例。示例只覆盖上述部分操作，不能据此推断支付、抢券等其他流程也已验证。

## 尚未接入的环境

- **Trace2World** 的[服务](https://github.com/Tongyi-MAI/trace2app/blob/730174502b5777a3f1ee60562e7984c236bd5680/trace2world_env/README.md#L52-L104)支持单应用运行。取得环境包后，需要先验包，再核实 Android 操作与判分读取的是同一个浏览器会话。

## MAI-Gym 的原题

```sh
python3 -m mtb show maigym/grid_puzzle
python3 -m mtb export --app maigym/grid_puzzle --mai-task T11_check --out out/check
```

主机在固定提交获取 HTML、题库、[事件记录脚本](https://github.com/Tongyi-MAI/MAI-Gym/blob/cd7b34ee452c1812075ed19bb746f165a22ad0c9/src/mai_gym/envs/webenv/trajectory.js)和[判分器](https://github.com/Tongyi-MAI/MAI-Gym/blob/cd7b34ee452c1812075ed19bb746f165a22ad0c9/src/mai_gym/envs/webenv/declarative_evaluator.py)。应用与题库按目录 ID 匹配。每个应用有独立的调试包名。WebView 打开固定的本地文档，首个有效快照时安装上游记录逻辑，捕获后续受理事件与上下文。原题若指定 `init`，先用上游 `reset` 载入初态。

观察包含 `state`、`actions`、`events`、`env_id` 与 `epoch`。最后一个字段标识这次 WebView 生命周期。判分时核对版本、环境与种子，去掉官方 Python 中仅用于类型注解的 Playwright 导入，再调用声明式检查函数。首次下载会执行固定哈希的第三方逻辑，请审阅来源。需要答案时使用 `python3 evaluator.py --answer "你的回答"`。网页与 CLI 只列题号和标志，`prepare` 之后显示固定题面。

837 个题号涉及 42 个环境。441 题包含回答，56 题包含过程检查，7 题包含额外初始化，集合有重叠。浏览器全量初态检查与少数题在 Android 上的完整操作分开统计。

## 三个版本的主题商店

`mobilegym/theme_store`、`mobilegym-plusplus/theme_store` 和 `foldmobilegym/theme_store` 都可独立安装。仅在选择主题商店时，`prepare` 从 [MobileGym 素材服务](https://cdn.mobilegym.dev/themes/manifest.json) 获取 [188 个固定文件](../mtb/data/theme-files.json)，约 54 MB。文件按 SHA-256 校验，多个版本共用主机缓存。请先查看[媒体许可](../NOTICE.md)。

[同一份判分样例](../examples/apply-theme/README.md)检查模拟主题服务的当前主题、图标、状态栏、控制中心，以及模拟桌面的壁纸路径。实际 Android 桌面和其他独立应用不会改变。11 套主题有完整预览与壁纸，息屏预览缺 7 张。和字体一样，息屏不支持完整应用。见[素材清单](../mtb/data/theme-files.json)。

## MobileGym 和 FoldMobileGym 的独立应用

[原版清单](../mtb/data/mobilegym-extra.json)和 [Fold 清单](../mtb/data/foldmobilegym-extra.json)按 Git blob 校验。原版、++、Fold 的包名前缀依次为 `org.mtb.classic.`、`org.mtb.mobilegym.`、`org.mtb.fold.`。同名组件各有独立的 WebView 和初态，彼此没有共享账号、内存或回调。读取 `app` 之前检查实际启动项、安装项、状态注册表与进程标记。短信编辑器会加载通讯录状态，天气会加载设置状态，这些依赖不会变成第二个可启动应用。

```sh
python3 -m mtb export --selection examples/refund-note/classic-fold.json \
  --judge examples/refund-note/judge.py --out out/refund
python3 out/refund/setup.py prepare
```

这组[实测样例](../examples/refund-note/README.md)使用原版支付宝和 Fold 笔记。默认下载无需配置本地源码。已有固定版本可在 `prepare` 后加 `--original-src /path/to/mobilegym --foldmobilegym-src /path/to/FoldMobileGym`。若含 ++ 版本，另用 `--mobilegym-src`。首次下载需访问 GitHub 和 npm。离线地图无底图。完整媒体包未随单应用迁移。Fold 只测了手机形态，未迁移折叠、多窗口和系统共享行为。7 个被上游默认排除的模块，按所选模块在临时目录内启用，见[Validation · 验证范围](validation.md#examples)。

## MobileGym++ 的独立应用

```sh
python3 -m mtb export --example bill-search --parameter GitHub --out out/bill
```

从[锁定提交](https://github.com/OpenMobile2/MobileGym-plusplus/tree/2a5d792f64fecec9b6321f23265a1bddf324fec0)取支付宝、共享 OS 和必要工程文件，按 [247 个 Git blob](../mtb/data/alipay-files.json) 校验。也可用 `--mobilegym-src` 或 `MTB_MOBILEGYM_SRC` 指向同一版本的本地源码。用 [入口和 npm 锁文件](../mtb/templates/alipay) 在临时目录构建，再打入独立 WebView。没有复制完整整机。

判分读取 `app.billSearchHistory`。终态最新搜索词匹配，不证明读过账单、理解内容或完成真实付款。强制重启可能丢失历史，当前判分会将 WebView 重建视为无效。跨应用调用与服务依赖需要另外核实。[支付宝文件清单](../mtb/data/alipay-files.json)

另有 [62 份独立输入清单](../mtb/data/mobilegym-files.json)和[通用入口](../mtb/templates/single-app.tsx)。导出只嵌入所选实现的构建清单。缓存命中时校验 APK 哈希并直接使用，需要从本地固定源码重新构建时指定新的缓存目录。原始输入按 Git blob 校验。初次使用先在线准备 npm 依赖。外部资源和跨应用路由可能无法在单应用包中工作。

```sh
python3 -m mtb export --selection examples/playlist-variants/mobilegym.json --judge examples/playlist-variants/judge.py --out out/music
python3 out/music/setup.py prepare --mobilegym-src /path/to/MobileGym-plusplus
```

可用 `python3 -m mtb show mobilegym-plusplus/wechat` 查已观测的字段和重置差异。时间变化字段不适合直接做全量相等比较。图库和计算器当前只能验证启动。详情见[已记录的应用状态](../mtb/data/verified.json)及[跨实现歌单任务](../examples/playlist-variants/README.md)。

## 独立开源项目

`used_by` 记录复用关系，`distribution` 记录 APK 渠道。使用 `python3 -m mtb show upstream/pro-expense` 查看对应包名和来源。[安装方案](../mtb/data/drivers.json)保留大小、SHA-256、最低系统版本与 ABI。初始化先核对设备的 CPU 架构。VLC 离线准备可指定 `--abi arm64-v8a` 或 `--abi x86_64`，不指定则缓存两种。原生 APK 需要在专用空白设备上初始化。不会覆盖其他版本，已有同版本但没有本工具测试标记的应用也不会被清除。不会自动授权、切换系统默认应用或导入原始评测环境的数据。

原生应用默认无业务状态读取。可通过选型文件的 `observe` 为一个原生包选择 `ui:visible`。初始和最终界面均需该应用在前台，使用无障碍节点的资源 ID、文本和父子关系，不保存完整 XML。必须明确任务要求的最终页面，遇到系统弹窗或缺失证据时停止判分。见 [Pro Expense](../examples/expense-ui/README.md)。只能判断可见结果，不应由此推断数据库内容。

## AppSim 的 APK

```sh
python3 -m mtb export --example add-ball --out out/cart
```

下载锁定的上游发布包，核对长度和 SHA-256，通过 adb 安装和解析启动 Activity。在专用测试包中按需使用 `run-as` 读取 `files/` 下的 JSON。观察示例为 `"observe": {"appsim/amazon": ["files/cart_data.json"]}`。9 款应用初次启动后合计发现 51 个可读顶层 JSON，部分只描述题面。其余应用也可能使用数据库或在操作后才创建文件。目录没有把文件存在算成业务证据。

Amazon 列表的快捷加入入口会显示待开发提示。打开详情页才能完成本轮样例。判分按商品 ID 汇总，检查目标数量恰好加一、其他商品数量不变。没有检查尺码和是否查看特定页面。保存当前证据后再重启，重启可能恢复原始购物车。

## DigiWorld 的会话与数据库

```sh
python3 -m mtb export --example create-playlist --parameter MTBTrial --out out/music-only
python3 -m mtb show digiworld/email
```

APK、默认会话数据库和状态 JSON 分别锁定。`restore` 设为真时，将固定会话写入应用测试目录，用其 scheme 的 `set` 入口请求恢复。使用 `get` 与唯一会话号发起备份，收到本次成功报告后才拉回数据库。备份校验 SQLite 完整性、表名和已选数据列。没有逐字段比对全部 RootStore 状态。

```json
{
  "apps": ["digiworld/email"],
  "restore": {"digiworld/email": true},
  "observe": {"digiworld/email": ["rows:emails:id,subject,unread,read,folder"]}
}
```

`rows:表名:列1,列2` 只接受标识符。返回按选中列排序的对象数组，最多 32 列、5000 行，每项序列化后约 2 MiB 以内，不接受任意 SQL 或二进制列。取任务所需的最少字段，包含稳定主键。选择列后即使未启用恢复也可按访客模式读取当前数据库，初始数据需另外核对。恢复或有观察列时，备份可能切换前台。

14 款在本轮完成默认会话导入和备份。QwikShop 的恢复路径白屏并备份超时，普通启动为登录页，访客模式可读 `rows:products:id`。这两种初态的数据不同。音乐应用默认恢复会话，额外读取歌单 ID、标题与用户。

## ScaleWoB 独立网页

手机应用全部使用 `scale_web`。每个应用拥有自己的包名和存储，重置只影响所选包。请先确认有权将所选页面和媒体保存在本机。不要公开页面、生成的安装包或状态数据。

```sh
python3 -m mtb show scalewob/cainiao
python3 -m mtb export --app scalewob/cainiao --out out/cainiao
python3 out/cainiao/setup.py prepare
python3 out/cainiao/setup.py init --offline --serial SERIAL
```

第一次运行 `prepare` 或 `init` 时，脚本获取所选官方页面的 HTML、脚本、样式和对应的公共依赖，核对固定清单中的哈希，缓存并构建离线 WebView。网页版本、资源可用性与使用权限需分别核对。上游变更或校验失败时，检查报错中的资源名，避免把新网页直接套到旧规则上。

- **证书异常**。默认使用标准 HTTPS 校验。如果 `niumascript.com` 的证书已过期，请优先使用已验证缓存、获准使用的本地副本或等待上游更新。只有通过独立可信渠道确认了该站点的叶证书 SHA-256 指纹后，才可给 `prepare` 传 `--scalewob-cert-sha256 HEX`。这项例外仅适用于该内容域的过期证书。公共依赖仍使用标准校验，逐文件哈希检查保留。
- **已有页面文件**。使用 `--scalewob-dir /path/to/scalewob-env` 或 `MTB_SCALEWOB_DIR`。根目录下按官方 ID 放置子目录，如 `cainiao/index.html`，保留大小写。可选图片放在 `_cdn/unsplash` 对应目录。其他依赖仍需先在线准备或使用现有缓存。
- 同一份本地缓存会固定首次打包时成功获取的可选图片。恢复下载后如需补图，使用独立缓存和新测试设备重新核对。详见[93 个应用的网页校验清单](../mtb/data/scale-pages.json)。
- **初态**。实际登录、引导、缺图和重置前后的字段变化均可能影响任务。先在测试设备上检查 GUI 可操作性。WebView 加载的是离线内容，无法依靠运行时联网补齐资源。

用 `python3 -m mtb show scalewob/taobao` 查看 `queries`。在 `observe` 中选取 `state:字段名` 或 `local:键名`，分别读取页面状态与 localStorage。例如 `"observe": {"scalewob/taobao": ["state:cart"]}` 或 `"observe": {"scalewob/cainiao": ["local:cainiao_v5_data_enriched"]}`。判分器从 `before[id]["app"][字段]` 与 `after` 中读取同名字段，存储值为 JSON 时会解析为对象。页面重载、字段缺失或读取失败按证据不可用处理。请先确定验收条件，再让 Coding Agent 编写和测试本地 `--judge` 规则。参考[选择与判分](authoring.md)。

## 单独获取的开源客户端

```sh
python3 -m mtb search --used-by AndroidWorld --type open_source
python3 -m mtb search --distribution F-Droid --language en --observed
python3 -m mtb show upstream/notallyx
python3 -m mtb export --app upstream/notallyx --out out/notes
python3 out/notes/setup.py prepare --abi arm64-v8a
```

想单独试用 Tempus 时，先运行 `python3 -m mtb show upstream/tempus` 核对包和来源。独立客户端不带上游整机任务的初始数据和配套服务。

上游项目、复用它的 benchmark 和实际安装包的提供方是三个属性。用 `--source` 按目录来源过滤，用 `--distribution` 查 APK 来源，`--used-by` 按系统或 benchmark 的包名证据过滤。`client_family` 只标记已找到的同类候选。独立客户端没有自动接入服务端。[应用清单](../mtb/data/catalog.json)可查首次提示。

开源原生 APK 不允许通过调试方式读取私有数据。显式设置 `"observe":{"upstream/notallyx":["ui:visible"]}` 可保存应用自己的可见 UI 节点。可见性读数有空值、超时及前台限制。请参照 [Pro Expense](../examples/expense-ui/README.md) 把终态要求限定在看得见的范围，检查未操作、错误内容、正确操作和重置。需要额外账号或共享数据时在任务里另行规定。

## PhoneWorld 研究源码版

仅限非商业学术研究。默认从官方 GitHub 的固定提交按需下载所选应用源码与声明，逐文件核验后用本项目的构建模板在本地编译。若已有源码，传 `--phoneworld-src PATH` 指向包含 `apps_source` 的仓库根目录。参见[按应用获取与验证](running.md#phoneworld-research-source-edition)和[运行依赖](running.md#phoneworld-research-source-edition)。

`python3 -m mtb show phoneworld/mjd` 提供数据库名、表列、初始行数和重置差异。使用 `rows:cart:product_id,quantity` 只取所需列。19 项初始数据库中的业务表为空，展示内容可能来自 APK 内固定资源。12 项需在研究副本中提前执行上游 SQLiteOpenHelper，3 项需移除不兼容的动画调试标签。逐项说明见[文件清单](../mtb/data/phoneworld-files.json)及[京东复购示例](../examples/reorder-jd/README.md)。修改数据或源码后要另建版本清单并重新做正反例，避免复用过期证据。
