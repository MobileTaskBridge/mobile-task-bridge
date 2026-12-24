# Changelog · 更新记录

## 0.1.0 · First release / 首次发布

- Explore 502 app versions across 15 sources. Compare implementations, inspect setup requirements and export one Android environment.
- Export any combination of [five GMA apps](docs/gma.md). Each has a local Docker backend and a tested Android task.
- Use your coding agent to build and check a task. The project exports `setup.py` and `evaluator.py`. Keep track of approvals, evidence and the exact inputs of each export locally.
- Browse 34 [case reports](examples/README.md#cases) and export 27 featured tasks. The [validation report](docs/validation.md#examples) explains which versions were checked.
- Share tasks and components through a [versioned collection](docs/community.md). Four project tasks and five reusable components illustrate the workflow. A static site can show the collection without access to a user's history.
- The portable archive includes rules to keep local drafts and device records out of Git. Community source packages include the project license and notices. Review [upstream terms](NOTICE.md) separately.

首个正式版本收录了 15 个来源的 502 个应用版本，其中 413 个可导出。美团、商城、旅行、黑马点评和小石榴可以单独运行，也可自由组合。用自己的 coding agent 描述任务、核实应用能力和编写判分规则，最后导出环境初始化与评估脚本。任务历史和授权记录保存在本地。

可以浏览 34 个实测案例，其中 27 个提供脚本。社区提供 4 道项目示例和 5 个可单独复用的组件。静态站支持只读浏览，本地版还可以按导出版本整理投稿。便携包内置 Git 忽略规则，社区源码包附项目许可与来源说明。
