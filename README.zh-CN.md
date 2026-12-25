# <img src="mtb/web/logo.svg" width="44" height="44" align="center" alt=""> Mobile Task Bridge

**用自然语言描述任务，自动构建可运行的 Android 环境和评估器。**

用 coding agent 打开项目，告诉它你想让 GUI Agent 完成什么任务。它会从不同项目中挑选模拟应用、搭建环境并编写判分规则。Mobile Task Bridge 将结果打包成两份可重复使用的 Python 脚本。

[快速开始](#快速开始) · [在线预览](https://mobiletaskbridge.github.io/mobile-task-bridge/?lang=zh) · [观看演示（2 分 40 秒）](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/zh.mp4) · [使用文档](docs/README.md#中文文档) · [English](README.md)

[![观看中文字幕演示（静音版）。从淘宝和京东比价开始，在模拟器上试跑、判分，再把任务分享给社区。](site/demo/zh.jpg)](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/zh.mp4)

## 快速开始

### 试试现成任务

用 **Python 3.10 或更高版本**就能导出「听歌日记」。这一步无需配置模型、启动模拟器或安装额外的 Python 包。

```sh
git clone https://github.com/MobileTaskBridge/mobile-task-bridge.git
cd mobile-task-bridge
python3 -m mtb.cases diary --out out/diary
python3 out/diary/setup.py describe
```

最后一条命令会显示任务要求和所选应用。打开 `out/diary/` 就能看到两份脚本。`setup.py` 负责初始化或重置环境，`evaluator.py` 负责判分。[在模拟器上试跑这道题](docs/first-task.md#在模拟器上试跑)。

### 构建自己的任务

用 **coding agent** 打开项目，把下面这段话发给它，也可以换成自己的需求。沿用已有的模型配置即可，无需为 Mobile Task Bridge 另配 API 密钥。

```text
请先读 @AGENTS.md 和 @.agents/skills/mtb-build-task/SKILL.md。
用 MAI-Gym 的 Sonora Music 和 MobileGym++ 的笔记应用构建一个 Android 任务。
任务目标是只新增一条标题为 Now Playing 的笔记，正文只写正在播放的歌名。
保留原有笔记和喜欢的歌曲。
需要修改应用或初始数据时先问我。只做基础验收，并说明验证结果。
```

想自己选应用，可以先运行 `python3 -m mtb browse --lang zh`。上机验收需要 `adb`、一台**专用模拟器**和[对应应用的编译工具](docs/first-task.md#中文说明)。运行 `python3 -m mtb doctor` 可检查本机环境。

## 工作原理

![Coding agent 构建任务。用 setup.py 准备环境，让 GUI Agent 操作手机，再用 evaluator.py 判分。](docs/workflow.zh-CN.svg)

[应用目录](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=catalog&lang=zh)收录了来自 [15 个来源](docs/sources.md)的 **305 种应用**，共 **502 个版本**，其中 **413 个版本**可以导出安装脚本。

| 层级 | coding agent 可以做什么 |
| --- | --- |
| L0 | 选择和组合现有应用 |
| L1 | [用合成数据设置初始状态](docs/initial.md) |
| L2 | [修复应用问题](docs/patches.md) |
| L3 | [添加可复用的功能](extensions/README.md) |
| L4 | [新建或接入本地应用](docs/local-web.md) |

默认只允许 L0。L1–L4 需要[你的授权](docs/review.md)，也可以提前指定范围。新应用的设计方案和原任务要求的变更都需要单独确认。

## 实测案例

| 任务 | 评估器检查什么 |
| --- | --- |
| [听歌日记](docs/validation.md#coding-agent-trial) | 只新增一条正确笔记得 1 分，误写歌手名或重复记录得 0 分。 |
| [淘宝和京东比价](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=examples&case=prices&lang=zh) | 手机规格是否一致？是否算对券后价、避免误下单？ |
| [行信记账](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=examples&case=sms&lang=zh) | 同一笔扣款换个说法再通知一次，会不会重复记账？ |

[查看全部 34 个案例](examples/README.md#cases) · [了解实测范围](docs/validation.md) · [复用或分享任务](docs/community.md#中文说明)

## 文档与贡献

[使用指南](docs/README.md#中文文档) · [参与贡献](CONTRIBUTING.md) · [引用项目](CITATION.cff) · [发布说明](docs/release.md) · [下载 v0.1.0](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip)

运行或分享前请检查脚本内容，妥善保管设备记录。项目自有代码采用 [MIT 许可](LICENSE)，上游应用、内容和数据仍受各自的[使用条款](NOTICE.md)约束。
