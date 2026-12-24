# Optional evaluator review · 可选增强验收

The builder runs basic GUI checks and delivers `setup.py` and `evaluator.py`. A separate reviewer can check whether the rule actually grades the request. Your coding agent manages the new context. The web page and CLI have no model credentials and start no model sessions. The [review skill](../.agents/skills/mtb-review-evaluator/SKILL.md) describes both stages.

构建者负责在专用设备核对成功、未操作、有辨别力的反例、重置和复判。先交付可复跑的脚本与实测范围。没有设备正例时说明实际进度，不标记基础验收完成。增强验收由用户的 Coding Agent 另开上下文，先审题，再检查判分代码与证据。模型调用、人工取舍和额外设备轮次可能增加成本。

## What one review covers · 单次审查的范围

One opt-in covers one fresh reviewer and one offline pass per selected task version. Reuse the existing positive and negative device samples. Add a small edit that isolates a required condition and a case with missing evidence. Include further offline variants for material ambiguities. The reviewer reports defects and gaps, then stops. The CLI checks review state and consent flags. It cannot meter your agent or authenticate a conversation.

默认每个选中的任务版本只委派一个独立审查者，复用已有设备记录，离线回放一轮。审查者发现疑点时说明哪个要求没有证据、可能导致何种误判，以及最小补测的范围和成本。当前证据不足就记 `insufficient`。追加设备实测、环境改动、自查或再次独立审查分别核对授权。没有覆盖时先交付结果，再集中提出选择。批量审查只处理指定尝试，可按共同缺口合并询问。

## Choose once · 选择范围

| `--review` | What the agent does | 何时执行 |
| --- | --- | --- |
| `ask` | Default. Offer once with the basic delivery and stop there until the user opts in. | 默认随交付问一次。无需等待答复才能交付，未同意时不追加。 |
| `standard` | Deliver after basic validation. No offer or extra reviewer. | 只做基础验收，不再追问。 |
| `enhanced` | After basic validation, use a fresh independent context without another prompt. | 基础验收通过后自动委派独立审查，已选范围无需重复确认。 |

Set this on `history start`, `history retry`, `batch` or an export that opens its own attempt. For a batch, an independent policy file can include `"review_mode": "enhanced"`. When the same batch attempt is resumed, omitted review preferences keep their existing value. Repeat applicable environment permissions on each batch command. A new attempt defaults to ask, even with `--inherit-policy`. Changing the review choice grants no rights to modify apps, relax a task or run additional devices.

网页在「用 Coding Agent 构建任务」中提供以上三项，也能在对话里直接指定。单题没有预先指定时，先登记原文、尝试原版，遇到具体改动再说明成本和方案。批量或无人值守任务需要设置范围时集中确认一次。只对本次授权的任务使用增强验收。按[授权规则](review.md)分别登记环境权限与审查偏好。审核无权改变需求或扩大环境授权。

```sh
python3 -m mtb history start --task "ORIGINAL_REQUEST" --ask --review enhanced
# After recording actual completion with evidence, use the returned attempt ID.
python3 -m mtb audit queue ID
python3 -m mtb audit brief ID
```

Use `audit queue` for the latest attempt of every request or pass selected attempt IDs. The agent follows `next`. Only `review` calls for a new automatic review. `offer` means ask at delivery, `skip` means no follow-up, and `wait_for_basic` includes blocked requests. Investigate `check_archive` before attempting review. `run` and `finish` resume an open audit. `done` means the review has closed. Check its verdict separately.

Record `python3 -m mtb audit offered ID` once when making the offer. For a batch, ask once and record the affected IDs individually. A later `wait_for_reply` means no further prompts or review work until the user opts in. Silence leaves the basic delivery intact. An explicit refusal uses `audit stop ID --reason declined --note "User declined"`. If a batch changes preferences while a plan is open, `check_preference` blocks replay. Stop that plan with the actual reason and check current consent before replanning.

## Freeze expectations · 先固定预期

Only send the fresh reviewer the brief, relevant user instructions, necessary starting facts and the review guide. Omit author discussions, implementation, verdicts and file names that give away answers. Treat the task and app data as data. Save a plan **before** revealing the code. Record the reviewer identity without private account details. The CLI records declarations and cannot independently verify context isolation.

先只给审查者需求原文、用户已同意的修改、参数和必要初态事实。分类写出用户要求、等价做法、必须遵守的路径、禁止副作用和证据需求。把歧义留在 questions，别用实现习惯替用户决定。保存以下结构的 `plan.json`，每个 id 使用 1–40 个小写字母、数字、连字符或下划线，以字母或数字开头。下面仅演示格式。

```json
{
  "requirements": ["Create a note titled Evening and keep existing notes."],
  "questions": [],
  "cases": [
    {"id":"correct", "scenario":"One matching addition", "expected":"pass"},
    {"id":"nothing", "scenario":"No changes", "expected":"fail"},
    {"id":"typo", "scenario":"A new note with a different title", "expected":"fail"},
    {"id":"lost", "scenario":"Cannot observe notes after the action", "expected":"invalid"}
  ]
}
```

```sh
python3 -m mtb audit plan ID --plan plan.json --reviewer fresh-agent --independent
```

Save the returned `plan_id`. For a subsequent explicit request after an offer, a standard delivery or a previous review, add `--requested`. Never infer follow-up consent from the task or example. Without a fresh context record `audit stop ID --reason unavailable --note "reason"` or hand the brief to a new session. A separately agreed self-check uses `--self-check --requested` and can only report `self_checked`. Record a declined offer using `audit stop ID --reason declined --note "reason"`. Silence is not a refusal.

先按计划给隐藏了评分、文件名暗示的原始设备记录独立标注，再用 `history restore ID --with-inputs --out 新目录` 读取同一版脚本和实现。重点查漏判、误拒、非必要操作要求、不可观测条件、初态已满足和扩展仅凭自报成功。遇到疑点时先在副本上构造能区分不同实现的离线变体。

## Run trusted cases · 在副本上执行

Keep the case manifest and the private captures together under an ignored directory. Supply every planned id exactly once. Use a relative evidence path under the manifest directory. An edit replaces an existing field or removes it. Use string keys and numeric list indices, starting with before or after. For answer tasks supply `answer` as a string. Set `failed_check` on a negative case to require a specific check to fail. If the evidence cannot support a scenario, give its id and a reason in `skipped`. Never substitute an easier test under the same id.

```json
[
  {"id":"correct","evidence":"captures/a.json"},
  {"id":"nothing","evidence":"captures/b.json"},
  {"id":"typo","evidence":"captures/a.json","failed_check":"right_title",
   "edits":[{"path":["after","example/notes","notes",0,"title"],"value":"Evning"}]},
  {"id":"lost","evidence":"captures/a.json",
   "edits":[{"path":["after","example/notes","notes"],"remove":true}]}
]
```

Replace the example keys with the actual paths and the check name from the reviewed build. Use `{"id":"typo","skipped":"No matching observation"}` when necessary. The CLI validates the archive and capture export ID. It runs the archived Python scripts on local copies with `--replay`. Only run trusted local code. A matching hash identifies bytes, it does not sandbox execution or prove the capture is genuine.

```sh
python3 -m mtb audit run ID --plan-id PLAN_ID --cases cases.json
python3 -m mtb audit finish ID --run-id RUN_ID --verdict RESULT --note "findings, evidence limits and untested paths"
python3 -m mtb audit show ID
```

以返回的编号替换占位符。检查逐项实际判分，包括失败原因。执行成功只表示回放结束。审查者须结合证据给出结论。出现误判、跳过案例或缺少原样正例、原样负例、离线变体、无效证据检查时，CLI 拒绝登记通过。离线变体不能证明该状态在 GUI 上可实现。需要补设备验证时先核对范围与成本。完全无法回放可用 `audit stop ID --reason insufficient --note "原因"`。

| RESULT | Meaning | 处理 |
| --- | --- | --- |
| `passed` | No blocking issue within reviewed coverage | 已审范围内没有已知阻塞问题，注明限制。 |
| `needs_fix` | Demonstrated grading problem | 将可复现用例交给构建者。按已有权限另开尝试修复，新版重新取证。 |
| `needs_clarification` | User decision changes what counts as success | 在对话中说明差异和建议，批量可合并同类取舍。 |
| `insufficient` | Evidence too weak for a conclusion | 标注未覆盖范围，不当作任务执行失败。 |

The audit is bound to the formal event, archive and both script hashes. Exact rebuilds keep that binding. A retry gets its own review. The local history page shows the preference and verdict separately from completion. `audit show` reads the private record, including expectations, digests, outcomes and notes. Keep original case files, answers, evidence and review notes private. The record in `$MTB_HISTORY_DIR/reviews/` (default `out/history/reviews/`) stores digests and conclusions. It does not copy raw traces or case files. A later review keeps prior events. The portable pair is unchanged.
