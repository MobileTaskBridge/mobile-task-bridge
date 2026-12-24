# <img src="mtb/web/logo.svg" width="44" height="44" align="center" alt=""> Mobile Task Bridge

**用自然语言描述任务，自动构建可运行的 Android 环境和评估器。**

**[在线预览](https://mobiletaskbridge.github.io/mobile-task-bridge/?lang=zh)** · [下载 v0.1.0 便携包](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip) · [SHA-256 校验文件](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/SHA256SUMS)

[English](README.md) · [观看演示](site/demo/zh.mp4) · [使用前准备](#使用前准备) · [快速开始](#快速开始) · [实测案例](examples/README.md#cases) · [来源库](docs/sources.md) · [社区](docs/community.md#中文说明) · [v0.1.0](docs/release.md)

Mobile Task Bridge 可以把来自不同项目的模拟应用装进同一台 Android 模拟器，用来训练和评测 GUI Agent。用 Coding Agent 打开项目，就可以从一条日常需求开始。

[![观看演示，2 分 40 秒，中文字幕，静音版。从淘宝和京东比价开始，在模拟器上试跑、判分，再把任务分享给社区。](site/demo/zh.jpg)](site/demo/zh.mp4)

### 再看一个例子 · 听歌日记

> 帮我把 Sonora Music 正在播放的歌记下来。在笔记里新建一条标题为 Now Playing 的笔记，正文只写歌名。原来的笔记和我喜欢的歌曲都别动。

我们在 Codex 里开了一个[新会话](docs/validation.md#coding-agent-trial)，给出这条需求并指定了两个应用版本。Codex 搭好环境，验证了判分规则，最后交付了两个可以反复使用的脚本。

- **`setup.py`** 把音乐和笔记应用装到同一台 Android 模拟器上，记下当时播放的歌曲、已有笔记和喜欢的歌曲。每次重试前，可以用它重置环境。
- **`evaluator.py`** 检查 GUI Agent 完成得怎么样。实测中，只新增一条内容正确的笔记得 **1 分**，把歌手名当成歌名或重复创建笔记都得 **0 分**。

![Coding Agent 构建听歌日记任务。环境准备好后，GUI Agent 操作手机，评估器检查结果。](docs/workflow.zh-CN.svg)

## 使用前准备

| 你想做什么 | 需要准备什么 |
| --- | --- |
| 浏览应用目录、导出现成任务 | **Python 3.10 或更高版本**，打开本地网页还需要浏览器。可以先试用，无需安装模拟器或配置模型。 |
| 用自然语言创建新任务 | 能读写项目文件、运行终端命令的 **Coding Agent**，例如 Codex 或 Claude Code。沿用你已有的模型配置，无需为 Mobile Task Bridge 另配 API 密钥。 |
| 在 Android 上运行或验收任务 | Android SDK 的 **`adb`** 和一台**专用模拟器**。可以用已有的模拟器，也可以安装 Android Emulator 和 Android 13（API 33）Google APIs 镜像，用项目自带的命令临时创建一台。 |
| 评测自己的 GUI Agent | 准备好要测试的 **GUI Agent**，让它操作模拟器。只想验证任务和判分规则，可以先手动做一遍。 |

首次准备应用通常需要联网。不同应用的编译工具也有区别。上面的听歌日记需要 SDK Platform 36、Build-Tools 36.0.0、JDK、Node.js 和 npm。我们用的是 JDK 21 和 Node.js 24。编译用的 SDK 版本和模拟器运行的 Android 版本可以不同。

在项目根目录运行 `python3 -m mtb doctor`，检查本机已安装的工具和系统镜像。详见[各来源所需的工具](docs/running.md#主机准备)和[创建临时模拟器](docs/running.md#创建临时模拟器)。

## 工作原理

### 1. 把不同项目的应用装到一起

[应用目录](#浏览应用目录)收录了 **305 种应用**，共 **502 个版本**，其中 **413 个版本**可以导出安装脚本，另有 89 个仅收录。[15 个来源](docs/sources.md)包括 14 个外部项目和平台，以及 Mobile Task Bridge 自建的应用。听歌日记用的播放器来自 MAI-Gym，笔记应用来自 MobileGym++。如果只需要搭建环境，也可以自己选好应用，单独导出 `setup.py`。

[MobileWorld 邮件](examples/mobileworld-mail/README.md)和[淘店](docs/taodian.md)都能脱离整机镜像使用。[GMA 的五款应用](docs/gma.md)也可以单独选择，每款应用的后端都在本机 Docker 里独立运行。例如，[美团](docs/meituan.md)的评估器直接从 MongoDB 核对演示账号的购物车。

### 2. 看看现有应用还缺什么

Coding Agent 会先检查应用的实际功能和初始数据，再确认能否判断任务是否完成。L0 到 L4 表示需要对环境做哪些改动。同一个任务可以涉及多个层级，复杂任务也可能只需要 L0。

| 层级 | Coding Agent 可以做什么 | 例子 |
| --- | --- | --- |
| L0 | 选择和组合应用 | 用现有的播放器和笔记应用记录歌名。 |
| L1 | [补充初始数据](docs/initial.md) | 在两个音乐平台准备同一首歌的原版录音，再加上翻唱版和现场版。 |
| L2 | [修复应用问题](docs/patches.md) | 给淘宝模拟应用里白底白字的按钮加上深色背景。 |
| L3 | [添加功能](extensions/README.md) | 给歌单增加多选功能，方便一次移除多首歌曲。 |
| L4 | [接入本地应用](docs/local-web.md) | 在应用目录搜索[行信](examples/cases/sms/registry/local/sms-tables/site)（`mtb/sms-tables`）。它能按自定义规则把模拟扣款短信记到表格里。 |

默认只允许 L0。需要改动数据或应用时，除非你已[提前授权](docs/review.md)，Coding Agent 会先说明原因、工作量和替代方案，等你决定是否继续。新建应用要先确认设计方案，修改任务要求也要单独征得你的同意。

### 3. 验证判分规则

交付前，Coding Agent 会在模拟器上试几种做法。正确完成能得分吗？什么都不做、只做一半或做错了会不会也得分？重置应用后，能否再做一次？它还会用保存的记录重新判分，核对结果是否一致。

如果任务要求必须经过某一步，光看最终结果有时无法判断，还得记录操作过程。你也可以让另一个 Agent 用已有记录[独立审查判分规则](docs/evaluator-review.md)。

## 实测案例

| 用户需求 | 评估器检查什么 |
| --- | --- |
| [把歌名记进听歌日记](docs/validation.md#coding-agent-trial) | 笔记里写的是歌名还是歌手名？有没有重复记录？ |
| [在另一平台收藏同一首歌](examples/custom-initializer/README.md) | 收藏的是同一版录音，还是翻唱版或现场版？ |
| [比较淘宝和京东的到手价](examples/README.md#cases) | 两部手机的规格是否一致？有没有用对优惠券？有没有误下单？ |

[查看全部案例](examples/README.md#cases) · [了解实测范围](docs/validation.md)

## 复用和分享任务

运行 `python3 -m mtb browse`，打开「社区」。你可以下载整道任务，让 coding agent 帮你改编，也可以只取需要的部分。比如，想让淘宝的按钮更容易看清，可以单独下载配色补丁，无需导入比价任务里的手机和优惠券。

想分享自己的成果，在「我的任务」里选中某次正式导出，点击「分享任务」。把提示词交给 coding agent，它会在本地整理草稿。检查内容和分发许可后，再决定是否提交 PR。详见[分享指南](docs/community.md#中文说明)。

## 快速开始

只想看看有哪些应用和案例，可以先打开[在线预览](https://mobiletaskbridge.github.io/mobile-task-bridge/?lang=zh)。要导出脚本或构建任务，请[下载便携包](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip)并解压，或者克隆仓库。

```sh
git clone https://github.com/MobileTaskBridge/mobile-task-bridge.git
cd mobile-task-bridge
```

### 构建自己的任务

在 Coding Agent 中打开项目文件夹，把下面这段话发给它。你可以直接换成自己的需求，无需先打开网页。

> 请先读 @AGENTS.md 和 @.agents/skills/mtb-build-task/SKILL.md。用 MAI-Gym 的 Sonora Music 和 MobileGym++ 的笔记应用构建一个 Android 任务。任务目标是在笔记里只新增一条标题为 Now Playing 的笔记，正文只写当前歌名。保留原有笔记和喜欢的歌曲。需要修改应用或初始数据时先问我。只做基础验收，并说明实际验证了什么。

### 浏览应用目录

在项目根目录运行以下命令。

```sh
python3 -m mtb browse --lang zh
```

按语言或来源筛选应用，添加想用的版本，再点「用 Agent 构建任务」。你可以指定必须使用哪些版本、允许改动什么，以及是否需要独立审查。生成提示词后，把它复制到 Coding Agent 的对话中。

<details>
<summary>查看选中两款音乐应用后的提示词设置</summary>

![指定应用版本、允许的环境改动和审查方式](docs/images/agent-prompt-zh.png)

</details>

「应用初始化」只下载 `setup.py`。「实测案例」展示任务的构建过程和判分结果。「我的任务」只记录你在本地构建过的任务，首次打开时为空。

### 查看听歌日记的两个脚本

运行以下命令导出听歌日记，并查看实测时使用的英文任务指令。这一步无需启动模拟器。

```sh
python3 -m mtb.cases diary --out out/diary
python3 out/diary/setup.py describe
```

请把两个脚本放在同一个目录里。要在模拟器上试做这道题，请参阅[运行步骤](docs/running.md#在导出目录中运行)。

[34 个实测案例](examples/README.md#cases)中，27 个可以直接预览和下载两份脚本，另外 7 个只提供报告。部分卡片上有「配置任务」，可以换一组应用或调整模板参数。点「查看配置」可以了解固定方案。

27 个可下载案例都用当前版本的脚本做过[设备测试或离线复判](docs/validation.md#examples)。想跟着教程试用当前版本，可以从[歌单任务](docs/validation.md#music)开始。

## 指南与贡献

[构建只读站点](docs/release.md#static-site) · [更新记录](CHANGELOG.md) · [引用项目](CITATION.cff)

[设备配置](docs/running.md) · [各来源示例](docs/source-examples.md) · [编写判分规则](docs/authoring.md) · [参与贡献](CONTRIBUTING.md)

请使用合成数据和专用模拟器，妥善保管任务历史和设备记录。脚本可能包含任务原文、判分规则、补丁和数据，运行或分享前请先检查内容。

[MIT 许可](LICENSE)仅适用于贡献者有权授权的自有代码。上游应用、内容、截图和数据仍受各自的[许可和使用限制](NOTICE.md)约束。
