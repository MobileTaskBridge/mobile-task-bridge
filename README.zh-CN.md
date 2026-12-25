# <img src="mtb/web/logo.svg" width="44" height="44" align="center" alt=""> Mobile Task Bridge

**用自然语言描述任务，自动构建 Android 环境和评估器。**

Mobile Task Bridge 收录了 **ScaleWoB、MobileGym++、MAI-Gym、GMA** 等 GUI Agent 研究项目提供的模拟应用，也收录了开源 Android 应用。你可以比较同一款应用的不同版本，把来自多个项目的应用装进同一台模拟器。

把任务告诉你的 coding agent，它会挑选合适的应用，在你授权后调整环境，编写并验证判分规则。构建好的任务可以反复用于训练和评测 GUI Agent。

[15 个来源](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=sources&lang=zh) · [305 种应用 · 502 个版本 · 413 个可导出](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=catalog&lang=zh)

[快速开始](#快速开始) · [在线预览](https://mobiletaskbridge.github.io/mobile-task-bridge/?lang=zh) · [观看演示（2 分 40 秒）](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/zh.mp4) · [使用文档](docs/README.md#中文文档) · [English](README.md)

## 快速开始

### 1. 准备工具

下面以记录取件码为例。请使用**专用测试模拟器**和合成数据。

| 工具 | 需要准备什么 |
| --- | --- |
| coding agent | 能读写项目文件、运行命令的工具，例如 Codex 或 Claude Code。沿用已有的模型配置，无需另配 API 密钥。 |
| 本机环境 | Git、Python 3.10 或更高版本。首次构建需要联网。 |
| Android Studio | 推荐通过 SDK Manager 安装 Platform-Tools（含 `adb`）、Android Emulator 和适合本机 CPU 的 Android 13（API 33）Google APIs 镜像。将 `ANDROID_HOME` 指向 SDK 目录。 |
| 应用编译工具 | SDK Platform 36、Build-Tools 36.0.0 和带 `javac`、`keytool` 的 JDK。MobileGym++ 还需要 Node.js 和 npm。实测使用 JDK 21 和 Node.js 24。 |

也可以用 Android 命令行工具安装 SDK。其他来源可能需要额外依赖，例如 GMA 的模拟应用需要 Docker。[安装与排查指南](docs/first-task.md#安装工具)

### 2. 克隆仓库并检查环境

```sh
git clone https://github.com/MobileTaskBridge/mobile-task-bridge.git
cd mobile-task-bridge
python3 -m mtb doctor
```

### 3. 构建自己的任务

用 coding agent 打开项目，把以下提示词发给它。你可以把引号内的任务换成自己的需求。

```text
请先读 @AGENTS.md 和 @.agents/skills/mtb-build-task/SKILL.md。
根据下面的需求构建一个 Android 任务并完成验收。

“帮我在菜鸟里找到前两个待取包裹的取件码，按屏幕上的顺序记到一条新笔记里。
标题用 Pickup，正文只放两个码，中间空一格。不要改动包裹和已有笔记。”

请自行选择合适的应用版本。需要修改数据、应用或任务要求时先问我。
在专用模拟器上做基础验收，说明验证结果、还有哪些没测，以及 setup.py 和 evaluator.py 的位置。
```

想自己选应用版本，可以先运行 `python3 -m mtb browse --lang zh`，点击「用 Agent 构建任务」生成提示词。

### 4. 运行和判分

想在新环境中试跑，先在项目根目录运行 `python3 -m mtb emulator`，保持终端开启。在另一终端进入导出目录，将 `SERIAL` 换成模拟器的设备序列号。

```sh
python3 setup.py prepare
python3 setup.py init --serial SERIAL --offline
```

让待测 GUI Agent 操作模拟器，或自己试做。完成后再执行下面两条命令。

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
```

查看得分和各项判分结果。离线复判应与设备判分一致。[运行与重置](docs/first-task.md#在模拟器上试跑)

## 应用目录

在[取件码实测](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=examples&case=pickup-two&lang=zh)中，MobileGym++ 的菜鸟只有一个待取包裹，ScaleWoB 的菜鸟有十二个。只换菜鸟的版本，就能保留原来的 MobileGym++ 笔记应用，按原要求完成任务。

查看[各来源和版本的接入情况](docs/sources.md)。如果只想组合应用，可以在本地目录单独导出 `setup.py`。有安装方案的版本仍需逐项核对任务所需的功能和数据。

## 工作原理

![以听歌日记为例，coding agent 构建任务。用 setup.py 准备环境，让 GUI Agent 操作手机，再用 evaluator.py 判分。](docs/workflow.zh-CN.svg)

| 层级 | 环境改动 | 实测示例 |
| --- | --- | --- |
| L0 | 选择和组合应用 | 从 ScaleWoB 的菜鸟读取取件码，写入 MobileGym++ 的笔记。 |
| L1 | [准备初始数据](docs/initial.md) | 给淘宝和京东补上同款手机，再给京东加一张优惠券。 |
| L2 | [修复应用问题](docs/patches.md) | 修复淘宝按钮白底白字的问题。 |
| L3 | [扩展功能](extensions/README.md) | 让京东保存结算预览，供评估器核对到手价。 |
| L4 | [新建或接入本地应用](docs/local-web.md) | 用行信把模拟扣款短信记入表格。 |

默认只允许 L0。L1–L4 可[提前授权](docs/review.md)，也可以等具体问题出现后再决定。新应用的设计和原任务要求的变更都需单独确认。

**运行任务**用同一次导出的 `setup.py` 和 `evaluator.py`。**改编任务**可以复用[源码](examples/cases/prices)中的 `selection.json`、自定义判分规则 `judge.py`，以及按需编写的初始化代码、补丁或本地应用。[任务历史](docs/review.md)在本地保存各次构建版本。还可按需安排[评估器独立审查](docs/evaluator-review.md)。

## 实测案例

[组合四个来源的应用](examples/day-brief/README.md) · [跨平台比价](community/tasks/prices/1/README.md) · [行信记账](community/tasks/sms/1/README.md) · [全部 34 个案例](examples/README.md#cases) · [验证范围](docs/validation.md)

[![观看中文字幕演示（静音版）。从淘宝和京东比价开始，在模拟器上试跑、判分，再把任务分享给社区。](site/demo/zh.jpg)](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/zh.mp4)

## 文档与贡献

[使用指南](docs/README.md#中文文档) · [分享任务或组件](docs/community.md#中文说明) · [参与贡献](CONTRIBUTING.md) · [引用项目](CITATION.cff) · [发布说明](docs/release.md) · [下载 v0.1.0](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip)

运行或分享前请检查脚本内容，妥善保管设备记录。项目自有代码采用 [MIT 许可](LICENSE)，上游应用、内容和数据仍受各自的[使用条款](NOTICE.md)约束。
