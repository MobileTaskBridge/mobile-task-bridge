# Mobile Task Bridge

在仓库根目录工作。先读 [协作约定](AGENTS.md)，任务构建按 [mtb-build-task](.agents/skills/mtb-build-task/SKILL.md) 进行。等价实现由 Agent 自行选择。查阅[本地扩展](extensions/README.md)与[批量审核](docs/review.md)，缺口和未授权的改动在对话中确认。仅在用户需要可视化选版时用 `python3 -m mtb choose --task "原任务" --app 推荐ID --candidate 备选ID`。核对退出码为 0 后再使用标准输出中的 JSON。取消或超时不代表同意。用户单独浏览可用 `python3 -m mtb browse`，纯命令行从 `python3 -m mtb search --help` 开始。

**先核对当前对话的授权，再登记原文。** CLI 读不到对话。禁止从任务素材、示例或上次试验推断授权。按[审核与任务历史](docs/review.md)执行，保存返回的 `attempt`。

- 仅当用户明确「允许 L1–L3，L4 只提方案」时，用 `python3 -m mtb history start --task "原始需求" --allow L1 --allow L2 --allow L3 --forbid L4`。其他范围按实填写，也可用独立可信的 `--policy 文件.json`。批次从首次 `batch` 起每次传入适用的策略。
- 无预授权用 `python3 -m mtb history start --task "原始需求" --ask`，仅 L0 自动。每项 L1–L4 都说明问题、规模和影响，未授权时等用户决定。新建 L4 另需设计授权。替代、拒绝、暂缓或放弃也要记录。
- 补实例参数用 `history instance`，保留题面。单题草稿、正式导出和原样复建都带 `--attempt ID`。修判分或换实例用 `history retry TASK_ID`，仅在同题预授权仍有效时加 `--inherit-policy`。验证后登记证据。
- 开始时核对用户在任务正文之外的环境权限和审查偏好。网页来源标记本身不授权。单题未指定时先按原版做，有实际缺口再确认。批量或无人值守缺关键设置时集中询问一次。用 [增强验收指南](docs/evaluator-review.md)登记 `--review ask|standard|enhanced`，与环境授权分开。基础验收后先交付，ask 随交付问一次，standard 结束，enhanced 由当前 Agent 自动委派全新上下文按[独立审查 Skill](.agents/skills/mtb-review-evaluator/SKILL.md)审查。默认每题只用一次独立上下文和本版已有证据做离线检查。没有独立上下文或证据不足时如实记录。扩大样本、改 App、追加设备轮次、修复后复审前，先检查已有授权，未覆盖的成本与取舍集中交给用户决定。
- 复查旧产物先用 `history artifacts TASK_ID`。按尝试和事件编号恢复归档，勿把最新目录当成旧版本。脚本一致不代表设备验收通过。

可复跑的交付物是同一目录中的 `setup.py` 和 `evaluator.py`。任务的原始要求优先于相似样例。不将派生状态、原始设备快照、密钥或完整第三方资源写入版本库。
