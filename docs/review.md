# Discuss changes in chat · 在对话中审核任务

[快速开始](../README.zh-CN.md) · [Agent workflow](agent-workflow.md) · [本地扩展](../extensions/README.md) · [四题示例](../examples/batch-review.json)

## Record the request before coding · 先登记原始任务

The CLI cannot read chat. Before searching, check the user's **current instructions** and register the original wording with the actual scope. Record requests even if work stops. Examples, task inputs and previous runs grant no permissions. Choose **one** command below.

先核对本次对话里用户明确给出的授权，连同需求原文一起登记。CLI 无法读取对话。没有脚本也要记录。以下示例互斥，不能照抄示例作为授权。

| User instructions · 用户授权 | First command · 首次登记 |
| --- | --- |
| L1–L3 allowed, L4 proposals only · 允许 L1–L3，L4 只提方案 | `python3 -m mtb history start --task "原始需求" --allow L1 --allow L2 --allow L3 --forbid L4` |
| Reviewed scope in a separate local file · 已核对独立的本地策略文件 | `python3 -m mtb history start --task "原始需求" --policy policy.json` |
| No prior authorization · 无预授权 | `python3 -m mtb history start --task "原始需求" --ask` |

Check the returned policy and save `attempt` as `ID` (e.g. `61dbb726cef160ae-1`). `TASK_ID` is the part before the hyphen. On matching wording, `start` reports the existing ID. Use `--new` only for an independent request with identical wording. A new proposal stays on the current attempt.

核对返回的策略，保存 `attempt`。下文的 `ID` 是完整尝试编号，`TASK_ID` 是连字符左侧的任务编号。同文登记会提示已有 ID，只有独立的同文需求才加 `--new`。补参数、换提案、原样复建都沿用当前尝试。

### Prior authorization · 提前授权

Use one source with `history start`, `history retry` or `batch`. Repeat `--allow` and `--forbid` for the exact levels, or pass a trusted standalone `--policy` JSON file. With `--ask` or no flags, only an unchanged equivalent app (L0) is automatic. Ask about unspecified levels. `--allow L4` covers reuse. Only add `--allow-design` if the user explicitly delegates design as well.

无预授权时显式传 `--ask`，省略策略参数时也只有 L0 自动。独立的本地策略文件支持 `allowed`、`forbidden` 两个层级字符串数组、布尔值 `allow_design`、设计权限 `design_mode` 和审查偏好 `review_mode`。文件与任务清单分开，不能混用 `--policy`、逐级参数、`--ask` 或重试的 `--inherit-policy`。下例仅适用于明确允许 L1–L3、禁止实施 L4 的情形。可记录 L4 方案，禁止项不能靠审批令牌绕过。

```json
{"allowed":["L1","L2","L3"],"forbidden":["L4"],"allow_design":false}
```

### Independent choices · 环境改动与审查分开

Only follow user instructions outside the task data. A copied webpage label does not grant consent. Ask about actual gaps in a single task. Clarify shared constraints early for an unattended batch. The [optional review](evaluator-review.md) uses `--review ask|standard|enhanced` or the same value in `review_mode`. For a batch, repeat the environment policy on every command. Do not enable an independent review merely because the builder can edit apps.

| L4 policy | CLI | 含义 |
| --- | --- | --- |
| Ask about reuse and design | `--ask` when no other flags apply | 两项都先问 |
| Reuse only, ask about design | `--allow L4` | 复用可自动，新建先问 |
| Reuse only, no design | `--allow L4 --forbid-design` | 仅允许复用，新建只提方案 |
| Reuse and design | `--allow L4 --allow-design` | 两项均已明确授权 |
| No reuse, ask about design | `--forbid L4 --ask-design` | 不复用已有应用，新建先问 |
| No L4 work | `--forbid L4` | 均只提方案 |

`design_mode` accepts `ask`, `allow` or `forbid`. Allowing new designs requires permission to reuse L4. For the legacy `allow_design` field use a boolean consistent with that choice. 设计权限和复用权限分别处理。只允许提案时，说明应用设想、成本和替代方案，不实施，不反复请求批准。批量任务对已完成版本更改审查偏好无需重新导出。修改任务要求仍要用户同意。

**Missed a prior instruction?** Only correct an omitted policy on the current attempt before work, a decision or formal export. Include a reason and the original scope via `--policy` or explicit level flags. Submit the full proposal again. The earlier token expires. Never record a fictitious `approve`.

**首次漏登预授权**且仍在分析或待审时，可按实际授权补录一次。明确选过 `--ask`、已有策略、已实施改动、用户已作决定或已正式导出时不能补录。补录会撤销旧令牌，须重新提案。后续改变权限或范围另行核对。

```sh
python3 -m mtb history policy ID --note "首次漏登了用户对本批任务的预授权" --policy policy.json
```

### Instance values · 实例参数

For a custom task, fill in open values before proposing changes. Use a nonempty flat JSON object with nonblank keys and values of type string (nonblank), number or boolean. Keep the original request in `selection.json`. Preview with `plan --attempt ID`. Export appends the parameters on a separate line.

自定义任务可在提案前补齐原文留空的参数。同一次尝试、同一份需求原文，参数使用非空键和简单值。不要把参数拼入 `selection.json`，也不能借此改题或放宽约束。导出时自动在原文后另起一行附参数。批次用每行的 `params`。

```sh
python3 -m mtb history instance ID --params '{"人数":3,"正文":"周五见"}'
python3 -m mtb plan --attempt ID --selection selection.json
```

### Ask in chat · 在对话中说明方案

For each change, state the exact blocker, what was checked, the affected data, pages or workflows, a size estimate, validation work and any impact on difficulty or fidelity. Indicate what will be reused. Describe even preauthorized changes. Before any unapproved edits, present the choices below and wait. Timeouts are not decisions. For a new app first review its product design, other meaningful use cases, realistic distractors, state, reset and verification. Identify a one-task prototype as such.

每项改动都要说明具体问题和核实过的版本。说明规模时给出可核对的数量和主要成本，避免只说“大”或猜工时。区分已查明的缺口和暂未验证的候选。可以一次确认同一任务里的多项改动。增加工作范围、目标应用、隐含补丁或改变约束时重新核对。以下为示意，不能当作已有授权。

> 检查过的电话应用只确认了语音信箱设置，还没找到可播放的未听留言和可靠播放记录。我建议新建离线信箱（L4，较大），含列表、详情两页和五条合成留言，支持未听筛选、重播、归档和删除。需验证音频播放、错选留言及重置。另在模拟微信补一个联系人和空会话（L1，小）。不连接真实服务。可以接受、要求替代方案、调整或拒绝当前设计、暂缓或放弃整个任务。

[提案文件](../examples/review-voicemail.json)是 JSON 数组。每项含 `level`、准确的 `app`、`problem`、`scope`、`size`（small/medium/large）、`impact`。L4 还需 `reuse` 布尔值和 `design` 说明，含任务外的用途。新建时先确定本地 ID，再写应用。其他层级也可用 reuse 区分复用和新增。每次新提案替换上次提案的授权范围，保留仍需的所有改动。

For the voicemail example, submit the proposal on the matching attempt and check the returned status. `pending` requires a decision, `blocked` forbids implementation and `building` permits work within scope.

```sh
python3 -m mtb history propose ID --proposal examples/review-voicemail.json
python3 -m mtb history show ID
```

| Response / 用户决定 | Command after an actual answer / 按真实答复选择一条 |
| --- | --- |
| Approve the current proposal · 接受当前方案 | `python3 -m mtb history decide ID approve --token TOKEN` |
| Accept the plan only, no work · 仅同意设计，不授权开工 | `python3 -m mtb history decide ID accept-plan` |
| Explore alternatives · 让 Agent 另找方案 | `python3 -m mtb history decide ID alternatives --note "优先复用已有应用"` |
| Revise · 调整方案 | `python3 -m mtb history decide ID revise --note "用三条留言"` |
| Reject this proposal only · 拒绝本方案 | `python3 -m mtb history decide ID reject` |
| Defer · 暂缓任务 | `python3 -m mtb history decide ID defer` |
| Abandon task · 放弃构建 | `python3 -m mtb history decide ID decline --note "本次不投入开发"` |

On an alternatives request, look for equivalent versions, combinations, existing fixes, or another reliable observation. Compare scope, remaining risk and evidence. Present a new proposal and wait if needed. An app approval never changes the user's goal. Confirm any relaxed requirement separately and keep both wordings. Never mark an unresponsive user as having declined.

要求替代方案时，先比较不改题的版本、组合、现成扩展或取证途径。说明每种方案能省什么、需要新增哪些检查，区分已实测和待查。若只能放宽目标，列出原文与替代文本的具体差别，另行确认。单题改题后另开任务并在记录中注明关联的原 ID，批量用下文的 replacement。无答复停在 pending。没有给出放弃原因时不要代填。

L1 统一[用 Python 函数](initial.md)，L2、L3 可用[版本锁定的补丁](patches.md)，L4 按[本地应用](local-web.md)接入。项目层级授权、任务约束、资源许可证和操作系统权限分别处理。CLI 记录 Agent 的声明，无法验证对话或约束任意本地代码。

### Deliver and record · 交付与记录

Pass `--attempt ID` for both inspection drafts and final scripts. Record a full proposal for L1–L4, including preauthorized work. `accept-plan` closes the attempt without granting permission to build. Missing authorization returns exit 3 and the attempt ID. Review the proposal on that ID. The CLI records the agent's declarations. Review trusted Python and initializers separately. Only record `completed` after actual device checks and replay.

```sh
python3 -m mtb export --attempt ID --selection selection.json --judge judge.py --out out/task
python3 -m mtb history update ID validating --note "检查设备初态和反例"
python3 -m mtb history update ID completed --note "设备正反例、重置、复判通过" --evidence out/checks/summary.json
python3 -m mtb history list
```

Add `--initializer FILE`, `--extension PIN` or `--local-app PIN` to export as needed. The agent records the outcome of actual checks. The CLI stores evidence references without checking the evidence. For unsuccessful runs use `history update ID blocked|failed|skipped|declined|deferred --note "reason"` with one status. For partial work, list only real outputs using `--actual L2 --resource PATH`.

没有判分器的检查草稿只记为 draft，同一次尝试可继续提案、导出到新目录。带 attempt 的 L1–L4 任务须先记录提案，已提前获准的范围自动继续，无须重复问。仅同意方案用 accept-plan 结束本次审核，不得据此实施。正式脚本导出只记 exported。完成需在设备上验证正反例、重置和离线复判，再由 Agent 登记验证说明和证据位置。历史页按登记内容展示，证据需另行核验。没有脚本也要记录受阻、失败、暂缓或放弃。跳过不代表用户放弃。多次尝试分别保留提案、实际改动、资源与结果。

### Artifact versions · 历史产物版本

Use the task ID to compare attempts. Use an attempt ID to recover one version, including a failed or superseded attempt. Event numbers count **all** entries within that attempt, starting at 1. The local history page supplies a copyable restore command for a verified archive. Run the command from the same checkout with the same `MTB_HISTORY_DIR`.

同一目录可能先后放过多个版本。先按任务编号列出各次尝试，也可以只查一次尝试。事件编号从该次尝试的第 1 条登记开始，包含提案、决定和状态更新。网页只校验归档，遇到重复使用的输出路径会提示核对。用 CLI 检查原路径上的文件。请使用原来的历史目录。

```sh
python3 -m mtb history artifacts TASK_ID
python3 -m mtb history artifacts ATTEMPT_ID
python3 -m mtb history restore ATTEMPT_ID --out out/original
python3 -m mtb history restore ATTEMPT_ID --event 4 --rebuild --with-inputs --out out/reconstructed
```

- **Restore** returns the exact archived `setup.py` and `evaluator.py` to a new directory. The default is the formal export. Specify the event number for a draft or rebuild. Restore leaves the attempt, permissions, current extensions and device untouched.
- **Rebuild** adds a check using this checkout's renderer and the archived inputs. Both script hashes must match before any output is written. If the framework has changed, ordinary restore still works for an intact archive.
- **取回原件**时默认选择正式导出。草稿或某次复建要明确指定 `--event`，上面的 4 仅为示例。目标目录必须不存在。取回旧版不重开尝试、不延续授权、不影响当前补丁或设备。失败记录仍然是失败记录。
- **核验重建**加 `--rebuild`。框架用归档中的输入重新生成，两个 SHA-256 都一致才写出。框架变动导致重建失败时仍可取回完整的旧归档。想看或比较输入时加 `--with-inputs`，文件放在 `inputs/`。

| Field | Meaning | 含义 |
| --- | --- | --- |
| `archive` | `verified`, `legacy`, `missing`, `damaged` | 校验通过、旧记录未归档、归档丢失、完整性异常 |
| `output` | `match`, `changed`, `missing`, `unknown` | 原路径双脚本匹配、内容变化、文件缺失、尚未核实 |
| `inputs` | Available for a verified archive | 能否取回构建输入并尝试重建 |

Tracked CLI drafts, exports, rebuilds and recorded batch deliveries store a manifest and file hashes under `out/history/artifacts/<attempt>/<manifest SHA-256>/`. Identical snapshots within an attempt share storage. The snapshot includes the effective selection with instance values, custom judge and initializer if present, pinned patch dependencies and declared local WebView files. JSON formatting can change. Keep the **whole** history directory private. Back it up with the task JSON files. Evidence and other paths supplied to `history update` are references only. APKs, upstream downloads and GUI traces require separate retention.

单题和批次只归档已登记并产出双脚本的事件。归档包含最终选版和实例值、自定义判分器、初态、启用的补丁及依赖、本地应用清单中列出的文件。JSON 记录有效内容，排版可能变化。相同尝试内，内容完全相同的归档只保存一份。请将整个历史目录一起私下备份。独立样例下载、未登记的导出和只提方案的任务没有自动归档。证据及手动登记的其他资源仍是路径引用，请另存设备记录、APK 和上游依赖。

**Older records · 旧记录补档**

```sh
python3 -m mtb history artifacts ATTEMPT_ID --base /path/to/original/working-directory
python3 -m mtb history archive ATTEMPT_ID --event 4 --from out/saved-pair --inputs out/saved-inputs
```

For legacy relative paths, `--base` supplies the original working directory. Import requires both recorded SHA-256 values and a matching pair. To include trusted inputs, prepare `selection.json`, any corresponding `judge.py` and `initializer.py`, and the required `extensions/` tree. Recompilation must match. Omit `--inputs` to preserve just the pair. Import never rewrites the original event. Check the source before running any recovered code.

旧的相对路径用 `--base` 指定当时的工作目录。只有找到双脚本且两份摘要都吻合才可补档。若有可信的选版文件、判分器、初态和对应版本的扩展目录，首次补档时一起提供，重建通过后才能存入。省略 `--inputs` 仅存脚本。同次尝试中相同双摘要的旧事件共享补档，不改原历史。缺少历史摘要时无法认证旧文件。校验只能证明内容一致，执行前仍要检查代码来源。

### Rebuild or retry · 复建和重试

**Exact rebuild.** Rerun the same export on the latest attempt with the same inputs and a fresh output directory. An identical pair preserves the status, including `completed`. The following repeats the export above.

**原样复建**时只换 `--out`。沿用最近一次正式导出的 `--attempt ID` 和全部输入，包括初态、补丁和本地应用。两份脚本的摘要都须一致。已完成的尝试保留完成状态。

```sh
python3 -m mtb export --attempt ID --selection selection.json --judge judge.py --out out/rebuilt
```

**Retry.** For a different instance or a grading fix after export, run `python3 -m mtb history retry TASK_ID`. The new attempt defaults to L0. Add `--inherit-policy` only if the latest attempt's prior permissions and prohibitions still apply to this request. Resubmit parameters and proposals. Individual approvals never transfer.

**重试**用同一任务编号，新实例、修订已导出的规则或无法核对旧脚本摘要时另开一次尝试。默认只有 L0 自动。仅当原预授权和禁止项仍有效时才用 `python3 -m mtb history retry TASK_ID --inherit-policy`。不继承事后批准。用户改变范围后按当前授权重新登记策略。用返回的新 `ID` 重新提交适用的实例参数和提案。

Single requests and batch rows have separate identities. A batch row is identified by the absolute manifest path, row ID and original text. Re-run it through the same manifest. Existing records are never merged automatically.

单题和批次分别登记。批次按清单绝对路径、行 ID 和原文识别。换目录或改行号会产生新记录。请在原清单上重跑。旧记录不会自动合并。

History lives in `out/history/` under the checkout, ignored by Git. One JSON document per task contains the original text, decisions, paths and summaries. Keep this folder private. Use `MTB_HISTORY_DIR` to isolate projects or tests. The local **My Tasks** view is read-only and starts empty. Downloading a published case from **Examples** creates no entry. Neither public pages nor the portable scripts report activity. Do not paste secrets or raw evidence into text fields.

本地运行 `python3 -m mtb browse` 可在「我的任务」按应用、状态、提议或已用层级筛选。这里只有本地登记的任务，首次使用时为空。下载「实测案例」不会写入历史。每题一份本地 JSON，含任务原文、决定、产物路径和摘要。请脱敏后再登记，勿放入密码、账号或原始快照。公开目录和独立运行的两份脚本不会写回历史。

**示例对话**

> 速查便签和投稿日程都要读取 Liam 的征稿信。你指定的 MobileGym++ 邮箱里有 45 封预置邮件，缺少这封信。我建议两题都换成 DigiWorld 邮箱。这个组合已有设备实测记录。指令、其他应用和验收条件都保留。可以为这两题解除邮箱版本限制吗？也可以保留原要求，先做其他任务。

> 取件任务另有数量限制。这个版本只有一件待取包裹。推荐保留两件，改用已有实测的 ScaleWoB 菜鸟。如果必须保留当前版本和初态，可以另建单件任务。单件版本不再测试两个取件码的顺序。也可以暂缓。

见[组合验证范围](validation.md#examples)与[取件码对照](../examples/pickup-note/README.md)。看到可行候选后再核对资源条件。不要把仍缺输入的方案承诺为立即可用。

## 试跑一批任务

Pass the applicable policy on every batch command, starting with the first report. An authorized batch can use `python3 -m mtb batch tasks.json --policy policy.json`. Keep the policy separate from the task manifest.

从首次登记到每次复跑，都传本批适用的授权。无预授权时可按下面的四题示例运行。

```sh
python3 -m mtb batch examples/batch-review.json --ask
python3 -m mtb batch examples/batch-review.json --ask --on-unresolved ask
python3 -m mtb batch examples/batch-review.json --ask --out out/review
```

首轮只有 `mail` 可以导出。另外两题共享邮箱缺口，`pickup` 的单件变体单独列出。三个命令都写入本地历史，前两条不导出脚本。第三条会把已就绪的任务写入各自目录。没有模型调用、设备操作或网页弹窗。

Agent 根据明确答复，从本轮报告中只选择用户同意的 `token`。下面的 `TOKEN` 代表对应的完整值。若用户只允许换邮箱，传 `missing-mail@…`，不传 `quantity@…`。允许换菜鸟实现与允许减少数量是两个不同的决定。

```sh
python3 -m mtb batch examples/batch-review.json --ask --approve TOKEN --out out/review
```

相同的任务文件会保留，已变化的文件拒绝覆盖。确认只对本次命令生效，多项确认可重复指定 `--approve`。在本地保留原始清单、答复与报告，复用前核对范围。令牌绑定提案、受影响任务与已解析的扩展版本，便于发现改动。它无法证明用户说过什么，也不能代替审查本地判分代码。

批次按清单绝对路径、行 ID 和原文关联历史。原始行只有 `id` 和 `task` 时也能登记。用 `params` 保存实例值。相同批次原样复跑复用历史，统计时分清原始需求、参数实例与尝试次数。已声明的缺口按组审核。L1 的 `initializer` 和 L4 的 `local_apps` 即使没有填写 `needs` 也会生成 environment 审核项。即使还没有任何脚本，每行也可用 `changes` 提供与单题提案相同的逐项说明，见[四应用批次](../examples/initial-state/batch.json)。通过批次报告的 attempt 可以记录替代、拒绝、暂缓或放弃。同意设计但禁止实施用 `history decide ID accept-plan`。接受批次方案并开工要重跑清单，使用本次同意的 `--approve TOKEN`，不要用单题的 approve。提前获准时同样支持按层级重复传入 `--allow` 和 `--forbid`。清单路径或内容改变后重查。

## Batch format

Batch records include every row, even without `--out`. Identical reruns reuse the existing history. The resolved manifest path, row ID and original request identify a task. Use `params` for instance values. Count original tasks, instances and attempts separately. A row can include `initializer` (relative Python path), `local_apps` (local pins), and `changes` (the proposal array). Initializers and local projects need scoped approval even when the row omits `needs`. Give concrete reasons and impacts in chat for every affected row. To accept a batch proposal, rerun the batch with the approved tokens. Use the reported attempt to record a refusal or request for alternatives.

The coding agent prepares a trusted local JSON file. It investigates the GUI and assigns the same gap ID only to tasks that share a specific limitation and a proposed remedy. The command groups those IDs and orders groups by affected task count. It does not infer intent or run a model.

```json
{
  "tasks": [
    {"id": "one", "task": "Use the existing action", "needs": ["save"]},
    {"id": "two", "task": "Repeat the action for a different item", "needs": ["save"]}
  ],
  "gaps": {
    "save": {
      "reason": "The app loses the update after reopening.",
      "recommendation": "Inspect the save handler and test persistence."
    }
  }
}
```

- `id` is a unique lowercase identifier. `task` holds the original instruction. Keep unexamined rows as `needs-analysis`. For export, add an inline custom [selection](authoring.md#选择文件) and a trusted `judge` path relative to the batch file. Omit `task` from the selection to inherit the approved text. The bridge never executes the rule while preparing the report.
- `needs` lists all required gap IDs. A diagnosis with only `reason` and `recommendation` stays blocked. Correct missing inputs or investigate first. To offer a concrete action, add one of the fields below. Choose the recommended proposal in chat, update the proposal if the user prefers another and check the revised scope.
- `app` with `switch_to` replaces exactly one selected app. Pass the target `app` and optional `restore` and `observe` settings. The switch keeps the original text and other apps. Confirm any locked version change explicitly. Recheck that the original rule handles the new version.
- `app` with `extension` identifies a reviewed local L2 or L3 extension by full ID. Use `plan --extension` and inspect all changes, including dependencies. The approval covers the listed scope. Capture evidence for the new build.
- `replacement` gives the full revised instruction for **one** task. Preserve its original text in the report. If the target product, required sequence, quantities or other constraints change, discuss the differences first. A switch cannot authorize changing the requested product or relaxing the grading rule.

| `--on-unresolved` | How the agent uses `review` · 待确认处理 |
| --- | --- |
| `collect` | Default. Discuss all outstanding groups together. 默认在对话中集中审核。 |
| `ask` | Discuss the first pending group, rerun with the answer. 先呈现影响范围最大的一组。 |
| `skip` | Keep the reasons, skip unresolved rows and ask nothing. 记录原因，暂时跳过。 |

Only `--out` writes task pairs. Ready rows continue independently. Check `counts` and each result. No approval can resolve a diagnosis with missing evidence. A malformed configuration or stale approval fails validation. An invalid individual result gives exit code 2, and independent tasks may already have exported. A successful export still needs [device validation](agent-workflow.md#run-on-a-dedicated-emulator).

只有显式传入 `--out` 才导出。`ready` 表示已具备选择和规则，`exported` 表示写出了两份脚本，`unchanged` 表示与已有脚本相同。均需在专用设备验证正例、反例、重置与复判。`needs-analysis` 和 `needs-judge` 分别表示还需要 Agent 分析或补规则。`invalid` 需要检查错误，本批其他任务可能已完成导出。
