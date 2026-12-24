# 本地使用与设备要求

[返回首页](../README.md) · [选择文件](authoring.md) · [来源适配](adapters.md)

## 打开本地目录

浏览应用和导出脚本只需要 Python 3.10 或更高版本。在项目根目录任选一条命令启动本地网页，按 Ctrl+C 关闭服务。

```sh
python3 -m mtb browse
python3 -m mtb browse --lang zh
python3 -m mtb browse --selection selection.json
python3 -m mtb browse --no-open --port 8844
```

界面默认英文，右上角可切换语言。「项目介绍」说明如何从任务需求构建环境和评估器。「实测案例」展示公开案例。「我的任务」只展示[本地登记的构建记录](review.md)，首次使用时为空。浏览或下载案例不会新增记录。

在「应用目录」按 `/` 聚焦搜索框。搜索应用、项目或实现 ID，选择「按应用」比较同名版本。点击版本名看已验证的任务、读取方式、许可和预览依据。点击版本旁或分组标题中的来源图标可跳到「来源库」内的对应项目。点「返回目录」恢复筛选、阅读位置和应用选择。按来源浏览时，开源项目和系统组件仍保留各自分类。应用语言与页面语言分开，星号表示仅有地区标签或代码资源的证据。「更多筛选」可限定界面证据、使用该项目的环境、类别、安装方式和 APK 提供方。

目录默认展示可导出 `setup.py` 的版本。通过「获取方式」可以筛选不同的安装方案。实际运行还要看本机的构建工具是否齐全。需要下载上游资源的应用，请先确认资源可用且允许使用。

- 勾选「包含仅收录应用」可查看暂时没有安装方案的实现。可以保存这些 ID 供 Agent 继续研究，下载初始化脚本前请移除它们。
- 在「更多筛选」中勾选「已有任务实测记录」，可限于至少一个任务在 Android 通过正反例测试的版本。打开详情确认具体指令和组合。
- 版本详情还会说明验证进度。例如，「已读取状态」表示已读到部分内部数据，具体任务的成功和失败仍需验证。「待系统确认」表示遇到权限或默认应用对话框。

在目录里搜「行信」或 `mtb/sms-tables`，可以单独预览这个项目自带的应用。预览只在当前标签页的内存里模拟收发短信，刷新后恢复初始数据。它不会访问手机或读取个人短信。想把行信用在新任务里，请先查看 [L4 复用说明](local-web.md#sms-tables--行信)。

「来源库」支持按来源名称或论文标题搜索。每个来源列出已收录的论文、代码仓库、主页和数据集，点「查看」可回到该来源的应用列表。也可在本地地址后加 `?view=sources&lang=zh` 直接打开来源库，或用 `?view=sources&source=ScaleWoB&lang=zh` 定位到 ScaleWoB。

## 单独运行 MobileWorld 和 GMA 应用

MobileWorld 的[邮件](../examples/mobileworld-mail/README.md)只需下载已锁定的 APK。[淘店](taodian.md)首次编译还需要 Node.js、npm、JDK 和 Android SDK。

[GMA 的美团、商城、旅行、黑马点评和小石榴](gma.md)都可以单独运行。设备上安装 Android WebView 应用，电脑上的 Docker 负责运行各自的服务。使用 JDK、Android SDK 和本机 Linux 容器环境，确认 Docker 能运行 `linux/amd64` 镜像。首次执行 `setup.py prepare` 前请启动 Docker、连接网络，给部署包、镜像和临时解压文件留出足够空间。选多个应用时，各自的后端会同时占用内存和磁盘。

如果 Docker 主机是 ARM64，Travel 使用按摘要锁定的 MongoDB 7.0.32 官方 ARM64 镜像，Mall 使用 RabbitMQ 3.9.29 官方 ARM64 镜像。它们和上游部署包中的对应服务版本相同。平台取决于 Docker 主机，与模拟器的 ABI 无关。

完成在线判分并保存证据后，在导出目录用原设备编号运行 `python3 setup.py stop --serial 设备编号`，再关闭模拟器。如果初始化时指定了 `--state-dir`，清理时传入同一路径。请保留导出目录和状态目录直到清理完成。已保存的证据可在服务停止后离线复判。

## 把选择交给自己的 Coding Agent

点「用 Agent 构建任务」。如果已经选了应用，可以在「如何使用已选应用」里告诉 Coding Agent 该怎么选版本。默认沿用「应用初始化」中的设置。在这里调整选项只影响本次提示词。

- **推荐所选版本**。Coding Agent 可以根据任务需要换用其他等效版本。
- **所选版本都必须使用**。替换或移除任何版本之前，都要先征得你的同意。
- **不指定应用**。提示词不包含已选版本和起始应用，由 Coding Agent 自行查找。

写好任务，选择允许哪些改动、是否需要独立审查，再生成提示词。核对摘要后，把提示词复制到 Coding Agent 的对话里。网页只生成文本。Coding Agent 会登记任务、核对所选版本，检查应用能否完成任务，再导出和验证脚本。需要补数据或修改应用时，它会先核对你给出的权限。修改任务要求需要另行确认。详见[授权与任务历史](review.md)和[增强验收](evaluator-review.md)。

终端也可用 `python3 -m mtb prompt "给当前歌曲点喜欢" --app maigym/sonora_music --locked --lang zh`。多应用可重复传 `--app`，省略 `--locked` 表示仅推荐版本。默认生成英文说明，任务文本保留原语言。这里只生成提示词，之后由 Agent 登记任务。

## 只安装应用

在「应用目录」添加版本，到「应用初始化」指定起始应用，点击「下载 setup.py」。这份脚本只负责准备和初始化应用，不含判分器。关闭标签页前可点击「保存选择 JSON」，生成带版本指纹的 `selection.json`。下次点「打开选择 JSON」或传入 `--selection` 即可继续编辑。导入时会检查版本和选项，不会执行判分代码。

支持恢复预置会话的版本可在应用设置中调整初态。内置任务要求的初态会自动应用。版本详情中的判分能力说明仅供查阅。内置任务已配置所需的数据读取，新任务由 Coding Agent 根据验收条件选择和验证。导入的 JSON 若已包含 `observe`，网页会保留所选版本的这些设置。需要修改时请编辑[选择文件](authoring.md#选择文件)。

## 下载完整任务

任务 ZIP 包含 `setup.py` 和带判分规则的 `evaluator.py`。编辑和下载任务不会改动「应用初始化」的选择。

- [实测案例](../examples/README.md#cases)（`?view=examples&lang=zh`）共 34 个。点击标题，查看需求、所选应用、环境改动和判分结果。27 个案例可以「查看脚本」或「下载任务 ZIP」，另外 7 个只提供报告。用案例 ID 可直接导出详情中展示的配置，例如 `python3 -m mtb.cases diary --out out/case-diary`。请核对[实测版本](validation.md#examples)，区分 Android 实测和离线变体。
- 部分案例的卡片和详情中有「配置任务」，可切换应用组合，或修改模板的指令语言、笔记标题、歌单前缀等。只有固定方案时，点「查看配置」了解细节。请在配置界面单独下载选好的方案，修改参数后重新验证。
- 「来源库 → MAI-Gym 原题」（`?view=mai&lang=zh`）可按应用和 ID 选择原题。下载后运行 `python3 setup.py prepare` 查看上游指令。本项目仅直接复测了 837 道原题中的 3 道。

在多应用案例的配置界面中，打开「为什么选择这个组合？」可以了解使用同一来源的应用能否完成任务，还缺哪些条件。比如[出门速查便签](../examples/day-brief/README.md)有两个来源的固定组合和四个来源的可调整组合。只有指定版本、数据和规则下的结果可以直接比较。

试用[跨来源示例](../examples/README.md)时，`day-brief` 将取件码、退款金额和邮件中的场地名写进笔记，`music-mirror` 把当前曲名用于另两个平台的新歌单。可直接从应用详情查看该版本已验证的任务，或在命令行中查看和导出。

```sh
python3 -m mtb samples --public-only
python3 -m mtb show mobilegym/alipay
python3 -m mtb plan --sample refund-note/classic-fold
python3 -m mtb export --sample refund-note/classic-fold --out out/refund-demo
python3 out/refund-demo/setup.py describe
python3 -m mtb export --sample day-brief/two-source --out out/brief-fixed
python3 -m mtb export --example day-brief --parameter Today --instruction-lang zh --out out/day-brief
python3 -m mtb export --example music-mirror --parameter Trip --instruction-lang zh --out out/music-mirror
```

`samples` 列出[固定的任务与应用组合](../examples/README.md)。`show` 的 `tested_tasks` 还包括已验证的内置示例和 MAI 原题，附带导出参数和是否要提交答案。`--sample` 使用固定指令、版本及规则，不能同时传入自定义选择或 `--judge`。要修改任务时，用 `--selection` 和 `--judge` 重新导出并验证。首次准备前请核对依赖和[来源条款](../NOTICE.md)。

## 在已有 Coding Agent 会话中选版本

用 Coding Agent 打开项目。可直接描述任务，也可在「项目介绍」或「应用目录」点击「用 Agent 构建任务」。写下需求，可选是否附上「应用初始化」里的版本，点击「生成提示词」「复制提示词」，粘贴到 Agent 会话中。提示词引用 `@AGENTS.md`、`@.agents/skills/mtb-build-task/SKILL.md` 和 `@docs/authoring.md`。网页不调用模型，无需 API 密钥。

如需自己编写判分器，选好可导出的应用组合后，展开「Agent 工作流和开发选项」，点击「下载开发模板」。`mobile-starter.zip` 中的判分器可采集数据，缺少规则时请求评分会返回 `invalid`。详见[任务编写](authoring.md)。

Agent 可按[任务构建说明](../.agents/skills/mtb-build-task/SKILL.md)查阅资料和检查应用，多个可行版本由 Agent 自主选择。若有无法满足的要求，在对话里[确认取舍](review.md)。仅当你需要预览并手动选版时再运行 `choose`。例如在京东的两个候选版本间选择。

```sh
python3 -m mtb choose --lang zh --timeout 600 \
  --task "把我上次在京东买的水再加一箱到购物车，告诉我上次实付金额。不要下单。" \
  --app phoneworld/mjd --candidate appsim/jd \
  --note phoneworld/mjd "可核对购物车和历史订单。自动下载固定源码并本地编译，仅限非商业学术研究。" \
  --note appsim/jd "只验证过启动。仍需核对订单数据。"
```

- `--app` 为推荐版本，默认选中。`--candidate` 为可选项。两者均可重复。`--note ID TEXT` 为每个版本的可选说明，不会进入选择文件。确认页只能从提交的候选中勾选，支持多选。选同名应用的多个版本时会提醒。
- 终端的标准错误输出显示一次性本机链接。默认浏览器自动打开。`--no-open` 只打印链接。仅在本机使用，不要公开包含令牌的完整链接。确认页没有导出或控制设备的接口。
- 手动确认后，原命令将包含 `task`、`apps`、`focus`、`locked: true`、指纹及已选设置的 JSON 写到标准输出并退出。Agent 先检查退出码，再将结果保存为新的 `selection.json`。Agent 保留已确认的版本和初始化设置，在选择文件中补充判分所需的读取项。点击取消返回 `{"cancelled": true}`，退出码为 3。指定的超时到达或链接失效都不会自动接受默认值。只关闭标签页不会提交选择。
- 服务终止后，继续让原会话检查 `python3 -m mtb plan --selection selection.json`，编写受信任的 `judge.py`，再用 `python3 -m mtb export --selection selection.json --judge judge.py --out out/task` 导出并实测。若有仅收录版本，先解决接入限制或另行确认替代方案。
- `browse --task "原任务" --app appsim/amazon` 可在普通工作区显示已有要求。普通目录支持自由查阅和导出，结果保存在用户自己的文件里。它没有挂起等待选择的 Agent。

### 页面还在，服务已经停止

保留原标签页。目录已加载时，筛选、检索、编辑和下载选择 JSON 仍可使用。重新加载、导入、脚本导出和回复 Agent 需要本地服务。若看到连接提示，先保存选择。按原地址的端口运行 `python3 -m mtb browse --no-open --port 8844`，回到标签页点击「重新连接」。一次性确认链接失效后请让 Agent 再运行 `choose`。普通服务不会接管原有确认请求。

服务仅绑定 `127.0.0.1`。网页没有设备操作入口。上游预览会在新标签页访问外部网站。普通本机服务没有身份验证，其他本机进程可能访问其数据。任务中请使用模拟数据，避免把真实账号或机密写入命令和选择文件。本地用 `/?view=overview&lang=zh` 打开「项目介绍」。也可单独打开[静态介绍](../site/index.html)了解构建流程与判分示例。

### 用命令行检查

```sh
python3 -m mtb search 微信 --source AppSim
python3 -m mtb search 歌单 --deployable --json
python3 -m mtb search "给 Sonora Music 正在播放的歌曲点喜欢" --intent --public-only --json
python3 -m mtb search --type open_source --used-by AndroidWorld --language en --observed
python3 -m mtb search --verified
python3 -m mtb show maigym/marlin_mail
python3 -m mtb plan --example music-handoff --instruction-lang en
python3 -m mtb export --example create-playlist --instruction-lang zh --parameter 晚归 --out out/playlist
```

`--intent` 为 Agent 提供可继续检查的关键词匹配结果。`--deployable` 只列有安装方案的版本。`--public-only` 保留无需预先提供本地应用文件的方案，仍需遵守各来源条款。`--instruction-lang` 只调整内置示例的指令文本。CLI 省略时为兼容旧选择文件，沿用中文。

`plan` 与 `describe` 不下载资源。`export` 拒绝覆盖已有的两个脚本。可以把两个文件一起移到另一台机器，目标主机需要相应构建工具与资源访问条件。

## 主机准备

运行 `python3 -m mtb doctor` 查看当前 Python、Android SDK、工具及模拟器镜像。该命令不连接设备，二进制存在不代表版本适用。

| 使用范围 | 需要准备 |
| --- | --- |
| 安装已有 APK 与读取状态 | Python 3.10+、Android SDK Platform-Tools 的 `adb`，已授权的专用测试设备 |
| 新建临时 AVD | Android Emulator 和 Android 13 / API 33 Google APIs 系统镜像。Apple Silicon 用 `arm64-v8a`，Intel/AMD 默认 `x86_64` |
| ScaleWoB、MAI-Gym、MobileGym、MobileGym++、FoldMobileGym 和行信的 WebView | Android SDK Platform 36、Build-Tools 36.0.0、可运行 `javac` 与 `keytool` 的 JDK。本轮使用 JDK 21 |
| MobileGym、MobileGym++、FoldMobileGym 首次构建 | 另需 Node.js 20.19 以上的 20.x 或 22.12 以上版本及 npm。本轮使用 Node 24 |
| ScaleWoB 网页冻结 | 默认从内容站获取选定页面及公共依赖，核对清单后独立打包。已有匹配页面可用 `--scalewob-dir`，证书异常的处理见[来源适配](adapters.md#scalewob-独立网页) |
| PhoneWorld | 自动取得所选应用源码并在本地编译。Gradle 9.5.1、JDK 21、Android SDK 36 和 Build Tools 36.0.0。仅限非商业学术研究，见文末 |

三个 MobileGym 项目可按固定版本从公开仓库取文件，或分别传入源码根目录。原版用 `--original-src` 或 `MTB_ORIGINAL_SRC`，MobileGym++ 用 `--mobilegym-src` 或 `MTB_MOBILEGYM_SRC`，FoldMobileGym 用 `--foldmobilegym-src` 或 `MTB_FOLDMOBILEGYM_SRC`，后者的根目录下应有 `foldmobilegym/`。本地源需保留原始字节，包括换行符。首次使用时先在线运行 `python3 setup.py prepare`，之后同一缓存可用 `--offline`。详见[独立打包](adapters.md)和[退款样例](../examples/refund-note/README.md)。

如果 `doctor` 显示 Node 18，可在配置了 nvm 并已安装 Node 24 的终端运行 `nvm use 24`，再运行对应应用的 `prepare`。其余来源不需要 Node。

可从 Android Studio 的 SDK Manager 获取对应 Android 组件。命令行用户也可使用 [sdkmanager](https://developer.android.com/tools/sdkmanager)。按主机 CPU 调整最后一个参数。

```sh
sdkmanager "platform-tools" "emulator" "platforms;android-36" "build-tools;36.0.0" "system-images;android-33;google_apis;arm64-v8a"
```

脚本优先读 `ANDROID_HOME`，再读 `ANDROID_SDK_ROOT`，否则查找系统常用 SDK 目录。`ADB` 可指向特定 adb。`MTB_ANDROID_API` 和 `MTB_BUILD_TOOLS` 允许调整编译平台和构建工具版本，无法保证所有组合都可用。参阅 [Android 环境变量](https://developer.android.com/tools/variables)与 [adb](https://developer.android.com/tools/adb)。

## 创建临时模拟器

```sh
python3 -m mtb emulator
```

命令新建一个临时目录，使用已安装的系统镜像。默认尝试从 5592 起的空闲偶数端口，打印 `Ready` 后才开始任务。它确认临时 AVD 身份后打开飞行模式、关闭 Wi-Fi、减少转场动画，并将全屏手势教程标记为已读。仅对本次新建的 AVD 设置。首次启动到这些设置生效前不能视为断网隔离。设备端不需要模型服务。用 Ctrl+C 正常退出会关闭临时模拟器并清理本轮目录。需要保留证据时先在主机导出。

- `--headless` 隐藏窗口，适合脚本验证。若系统镜像仍显示首次全屏教程，先用 `python3 setup.py screen first.png` 查看画面，确认为 Android 教程后在模拟器窗口点「知道了」。系统窗口位于前台时，脚本会拒绝给应用发送点击。
- `--port 5596` 指定端口。端口被占用会拒绝启动，不接管其他 AVD。
- `--compact` 使用 SDK 自带的 `mkfs.ext4`，仅格式化新建在本次临时目录内的镜像文件，默认 2304 MiB。限 API 33 Google APIs。默认磁盘 6144 MiB，当临时目录剩余空间不足 8400 MiB 且支持该工具时会自动切换。低于所需空间时会停止。应用和缓存另占空间。
- 可用 `--api`、`--tag`、`--abi` 选已安装的其他镜像。测试集中使用 macOS、Apple Silicon、Android 13、1080 × 2400、480 dpi。其他平台和硬件仍需验证。
- 已有 AVD 可直接用。务必填写准确的序列号。WebView 包要求 Android API 33 或以上。只支持 Android 用户 0，分身、工作资料和分包安装未覆盖。参考[模拟器命令行](https://developer.android.com/studio/run/emulator-commandline)。

## 在导出目录中运行

以下命令每次从对应脚本所在目录执行。仅下载 `setup.py` 时，跳过所有 `evaluator.py` 命令。例子采用 POSIX shell，Windows 可在每次设备命令中传 `--serial`。

```sh
python3 setup.py describe
python3 setup.py prepare
export ANDROID_SERIAL=emulator-5592
python3 setup.py init --offline
python3 setup.py screen initial.png
python3 evaluator.py --save no-op.json
```

`prepare` 只在主机下载、校验并按需构建，输出实际任务说明。`init` 默认也能联网准备。`--offline` 限制主机侧获取，上游资料须在缓存中或已显式提供。该标志不改变设备的网络设置。`setup.py` 省略子命令时默认运行 `init`。如果未操作判分失败，退出码 1 是预期结果。

初始化会先核对所有同名安装包的哈希和重置权限。新包安装后验证哈希。对已有匹配的包，只有显式传入 `--reset` 才清除数据。发现其他版本或签名时请使用新的专用 AVD。更换主机缓存后，本地生成的 WebView 调试包通常有不同签名。安装或清数据途中出现系统错误时可能已发生部分操作，请在清洁环境重新初始化。

可用同一套脚本控制已选择的应用，方便自己的 Coding Agent 做实测。

```sh
python3 setup.py open maigym/sonora_music
python3 setup.py screen song.png
python3 setup.py tap 343 2103
python3 setup.py open digiworld/music
python3 setup.py screen destination.png
```

`open` 参数是实现 ID。`screen` 只新建文件。还支持 `swipe X1 Y1 X2 Y2 [MS]`、`text`、`back`、`enter` 和 `home`。发送触控与输入前会核对前台应用。坐标按实际截图确定，`text` 仅覆盖一组安全的 ASCII 字符。中文输入可使用设备键盘。内置操作助手适合回放，不限制代理使用已有的 GUI 控制方式。

```sh
python3 evaluator.py --save result.json
python3 evaluator.py --replay result.json
python3 setup.py init --reset --offline
```

初始化、判分和复跑使用相同的脚本、缓存、序列号和状态目录。请勿在同一设备上并发操作同一个包。部分读状态操作会改变前台，采样后可以再用 `open` 切回目标应用。

## 缓存与可信边界

- 默认主机缓存为 `~/.cache/mobile-task-bridge`。可以设置 `MTB_CACHE` 或传 `--cache PATH`。首次可能下载数十或数百 MB。主机读取版本锁定的上游文件，校验哈希。依赖 GitHub Releases、raw 与 LFS 等资源的可用性。支付宝还使用 npm 锁文件。
- MAI-Gym 原题和 `like-current`、`music-handoff`、`music-mirror` 示例依赖固定题库和官方 Python 判分器。换机器时先运行 `python3 setup.py prepare` 或指定可信缓存。`--replay` 不访问设备，也不会在线补齐资源。缺少文件时判为 `invalid`，需[检查复判条件](validation.md#replay)。
- 默认基线在导出目录的 `.mtb-runs/`，用 `--state-dir` 可改位置。每个任务、序列号各保留最近一次初始化。DigiWorld 备份可能包含整个模拟数据库。`--save` 是所选的观察字段和元信息，仍可能含完整的页面数据。保留最少证据，避免提交原始文件。
- 只运行你信任的脚本、缓存、第三方包和判分代码。`--test-device` 可额外允许专用实体设备，需在每个设备命令中显式传入。真机行为未经验证。避免使用个人手机、实际账号、真实支付或外部通信。
- 准备 WebView 初态时，系统报告应用已启动后，首个文档可能仍在加载。初始化允许最多约 30 秒等待新的状态响应，正常判分仍按约 12 秒等待。读数超时不会复用上次结果，也不会自动点击或重置应用。
- `invalid` 常见原因包括脚本混用、初始化记录缺失、设备已换、旧 WebView 被系统回收、其他任务重置了同一应用、备份超时或判分器未编写。先保存诊断信息并定位原因，再决定是否重置。

## 独立客户端的首次使用

从 [F-Droid](https://f-droid.org/en/) 或 AndroidWorld 获取的应用按 API 和 ABI 选包，下载时检查文件长度与 SHA-256。`setup.py prepare` 默认缓存该版本的所有已固定变体，`--abi x86_64` 或 `--abi arm64-v8a` 可指定架构。安装时还会核对当前机器的 CPU 架构。仅实测 Android 13 arm64-v8a。各应用首次启动时的权限、同意条款、OS 角色、账号及服务器需单独处理。运行时不修改默认短信客户端、不授权、不自动同意条款。重置只允许清除版本匹配且有本项目运行标记的原生应用。

## PhoneWorld Research Source Edition

仅限非商业学术研究。请先阅读[作者许可](https://github.com/EthanLeo-LYX/PhoneWorld/blob/7d3868adf4163aebb9a3f51babc124a81994d729/LICENSE)。初次运行 `prepare` 或 `init` 时，从官方获取[固定版本](https://github.com/EthanLeo-LYX/PhoneWorld/tree/7d3868adf4163aebb9a3f51babc124a81994d729/apps_source)下所选应用的输入、许可及商标声明。详见[来源说明](adapters.md#phoneworld-研究源码版)。不得分发构建包。遵循[论文](https://arxiv.org/abs/2605.29486)引用要求。本地研究版本不用于报告正式榜单分数。

测试环境为 JDK 21、Gradle 9.5.1、SDK Platform 36、Build Tools 36.0.0。设置 `ANDROID_HOME`、`JAVA_HOME`。`MTB_GRADLE` 可以指向本机可信的 Gradle 可执行文件。构建不会执行外部项目自带的 Gradle wrapper。首次准备需联网解析固定依赖，版本校验失败应停止。已准备的本机缓存可用于离线重跑。

```sh
python3 -m mtb export --app phoneworld/mjd --out out/jd
python3 out/jd/setup.py prepare
python3 out/jd/setup.py init --offline --serial SERIAL
```

若已有源码，可设置 `MTB_PHONEWORLD_SRC` 或运行 `python3 setup.py prepare --phoneworld-src /path/to/PhoneWorld`。路径指向包含 `apps_source` 的根目录。保留原始换行和内容。脚本会校验所选应用的输入、依赖、包名、调试属性和签名，缓存本地构建。换机器时请重新构建。初始化会读取该研究应用的 SQLite 基线，再次运行需要显式 `--reset`。判分器通过 `run-as` 仅复制已列数据库到私有运行目录。不要发布缓存、安装包和捕获的完整状态。详见[京东示例](../examples/reorder-jd/README.md)。
