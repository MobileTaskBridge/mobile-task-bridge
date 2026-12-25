# Mobile Task Bridge documentation

[Project overview](../README.md) · [中文文档](#中文文档)

[**Build your first task**](first-task.md) with your coding agent. Set up Android Studio or the command-line tools, then run and grade the pickup task.

## Build and test a task

| I want to… | Where to start |
| --- | --- |
| Use an existing task | [Browse cases](../examples/README.md#cases) · [Reuse a community contribution](community.md#use-a-contribution) |
| Build a task from a request | [Coding agent workflow](agent-workflow.md) · [Permissions, task history and batches](review.md) |
| Choose compatible apps | [Source coverage](sources.md) · [Examples by source](source-examples.md) · [Adapter details in Chinese](adapters.md) |
| Adapt the environment | [Prepare data (L1)](initial.md) · [Repair or extend an app (L2–L3)](patches.md) · [Integrate a local app (L4)](local-web.md) |
| Write a grading rule | [Choose evidence and export](agent-workflow.md#pick-evidence-and-export) · [Detailed rules in Chinese](authoring.md) |
| Run on Android | [Dedicated emulator](agent-workflow.md#run-on-a-dedicated-emulator) · [Setup and troubleshooting in Chinese](running.md) |
| Check a score | [Device tests and replay](validation.md) · [Independent evaluator review](evaluator-review.md) |

### Run individual apps

[MobileWorld Mail](../examples/mobileworld-mail/README.md) · [MobileWorld Taodian](taodian.md) · [GMA apps with Docker](gma.md) · [GMA Meituan](meituan.md)

### Share and maintain

[Share a task or component](community.md) · [Add an app or source and run tests](development.md) · [Build a portable ZIP or static site](release.md) · [Contributing](../CONTRIBUTING.md)

## 中文文档

[项目简介](../README.zh-CN.md) · [English](#mobile-task-bridge-documentation)

从[**构建第一个任务**](first-task.md#中文说明)开始。配置 Android 工具，把取件码任务交给 coding agent，再到模拟器上试跑和判分。

### 构建和测试任务

| 想做什么 | 相关指南 |
| --- | --- |
| 试用现成任务 | [实测案例](../examples/README.md#cases) · [复用社区任务](community.md#中文说明) |
| 用自然语言创建任务 | [把需求交给 Coding Agent](running.md#把选择交给自己的-coding-agent) · [授权、任务历史与批量处理](review.md) · [完整流程（英文）](agent-workflow.md) |
| 选择合适的应用 | [来源与版本覆盖](sources.md) · [按来源试跑](source-examples.md) · [预览、接入和状态读取](adapters.md) |
| 调整任务环境 | [准备初始数据（L1）](initial.md) · [修复或扩展功能（L2–L3）](patches.md) · [接入本地应用（L4）](local-web.md) |
| 编写判分规则 | [选择判分依据、检查跨应用依赖](authoring.md) |
| 在 Android 上运行 | [配置开发工具](running.md#主机准备) · [创建临时模拟器](running.md#创建临时模拟器) · [运行导出的脚本](running.md#在导出目录中运行) |
| 核对判分结果 | [设备实测与离线复判](validation.md) · [独立审查评估器](evaluator-review.md) |

### 单独运行应用

[MobileWorld 邮件](../examples/mobileworld-mail/README.md) · [MobileWorld 淘店](taodian.md) · [用 Docker 运行 GMA 应用](gma.md) · [GMA 美团](meituan.md)

### 分享和维护

[分享任务或组件](community.md#中文说明) · [新增来源与本地测试](development.md) · [构建便携包或静态站点](release.md) · [参与贡献](../CONTRIBUTING.md)
