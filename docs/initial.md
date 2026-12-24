# L1 synthetic inputs · 合成初态

Use one reviewed Python file to set up the synthetic data for a custom task. Start with the unmodified apps. Explain which inputs are missing, how many records will change, whether any lists will be replaced and how you will check the result. Confirm the change in the [current conversation](review.md) unless the user already authorized this use of L1. Ask separately before relaxing the task or modifying an app.

先核对原版和实际数据。说明缺口、涉及的应用和记录、保留或替换的内容、工作量与验收方法。没有明确的 L1 授权时先在对话中确认，允许用户改方案、要求其他方案、暂缓或放弃。只用合成数据，禁止写入凭据、真实用户资料或已完成的任务结果。

## Run an example · 运行示例

The [receipt](../examples/initial-state/initializer.py) and [calendar](../examples/initial-state/classes-initializer.py) tasks show how to prepare all four MobileGym++ apps. Their starting values, validation and mappings live entirely in the examples. For a separate task, copy the relevant part into its own self-contained function and pin the selected versions. The [music example](../examples/custom-initializer/README.md) uses the same API for another pair of apps.

[收据和课程演示](../examples/initial-state/README.md)展示了四个应用的初态构造与验收。选择文件只描述任务和应用。初态逻辑独立写到 `initializer.py` 并通过 `--initializer` 指定。批次中的 `initializer` 使用相对于清单的可信 Python 文件路径，见[示例清单](../examples/initial-state/batch.json)。下面的导出命令假设用户已经明确授权本例的 L1 改动。

```sh
D=examples/initial-state
python3 -m mtb show mobilegym-plusplus/sms
python3 -m mtb plan --selection "$D/selection.json" --initializer "$D/initializer.py"
# Run an export only after the user has approved these synthetic inputs.
python3 -m mtb export --selection "$D/selection.json" --initializer "$D/initializer.py" \
  --allow L1 --judge "$D/judge.py" --out out/receipt
python3 out/receipt/setup.py describe
```

| App | Example inputs | Read and verify |
| --- | --- | --- |
| Calendar · 日历 | Three timed events in Classes and Work. The example selects the corresponding day. | `app.events` and `app.selectedDateTs` |
| Notes · 笔记 | Two plain text notes and one unchecked to-do. | `app.notes` and `app.todos` |
| Mail · 邮箱 | One unread inbox receipt with a synthetic sender address. | `app.mails` |
| Messages · 短信 | Two incoming threads prepended to existing conversations, with unique IDs, senders and numbers. | `provider.conversations` and `provider.messagesByConversationId` |

日历、笔记、邮箱示例整体替换所列集合。带时区的日期表示固定时刻，请核对模拟器所显示的日期。短信在原有会话前插入，保留旧消息，只影响模拟应用的同名数据源，不发出系统通知。收据两端共用一份金额常量，初始化后不会跨应用同步。

## Custom initializers

```python
TARGETS = {'mobilegym-plusplus/spotify': '2d9e93c139977f4809c65f9b'}


def initialize(app_id, before, ctx):
    if not before['app'].get('currentTrack'):
        raise ValueError('No current track')
    return ctx.seed({'isPlaying': False})
```

1. Declare the selected targets with the literal fingerprints from `mtb show` or full local app digests. Put imports, data and helpers inside the single function. Leave unmodified apps out of `TARGETS`. A restored session and an initializer cannot target the same app. Fixed examples, upstream graders and public web requests cannot supply custom hooks.
2. Use the same file for planning and exporting. The framework checks the shape, pins the source digest, and embeds the function in `setup.py`. It never calls the function during planning, export, inspection or replay. Initializers run with your account and device access. Review the source before use. Source size is limited to 128 KiB.
3. Each `setup.py init` or reset invokes the function separately for each target after launch. It receives a copy of that app's first snapshot. Keep it deterministic, offline and independent of external files. A missing or compiled-in store may instead require an [authorized patch](patches.md).
4. On a writable MobileGym store, return `ctx.seed(fields)` once. Each supplied top-level field replaces its old value. Include any old entries to preserve. A [local WebView](local-web.md) needs a synchronous `window.MTB.seed(fields)`. These builds use a separate package suffix.
5. For a MobileGym single-app host whose snapshot includes a same-ID simulated OS provider, use `before['provider']` and return `ctx.seed(fields, store='provider')`. Supply complete changed lists and preserve unrelated records. Only the active app's corresponding provider is addressed. Check the actual schema and merge behavior on the chosen revision. One seed call is allowed per app, with a 192 KiB ASCII JSON payload limit including the store wrapper.
6. Other observable apps may use `ctx.input('tap', x, y)`, `ctx.input('text', value)` and `ctx.read()` for authorized setup interactions. Trusted adapters also have `ctx.device` and `ctx.package`. Stay within the selected test app. Return nonempty expected fields, for example `{'app': {'queue': expected_queue}}`. Compute the expectation independently of the observed result.

### 自定义初态

用 `TARGETS` 锁定要改动的实现及版本。一个文件可处理多款应用，每款应用独立调用一次 `initialize(app_id, before, ctx)`。可写的应用状态用 `return ctx.seed({...})`，本地网页还需实现同步的 `window.MTB.seed`。若模拟系统为该应用提供同名数据源，按[短信示例](../examples/initial-state/initializer.py)使用 `return ctx.seed({...}, store='provider')`。同一个应用只能写入一次。其他可观察的实现可用 `ctx.input` 初始化并返回独立构造的预期字段。切勿把读回的任意结果当作预期值。

初态函数在初始化和重置时有本机用户与设备访问权限。务必审查代码。脚本包含明文输入，不能用它保密。只在专用模拟器上运行。未明确授权时，先确认是否允许替换相应数据。

## Verify and migrate · 复核与迁移

The framework rereads the app after the write and compares the expected fields recursively, including every element of each list. It saves this expectation and the initializer digest in the private `_mtb_seed` baseline. Grading rechecks that evidence. Check visibility in the GUI, a wrong case, success, reset and offline replay. Wait for the Notes editor to save before collecting evidence.

初次写入后，框架会重新读取设备并逐项核对。判分器复核初态证据。字段缺失、值不符或应用进程重启时需排查证据和环境。回读不能证明界面可见或任务已通过，仍要验收正反例、重置与复判。笔记编辑器有延迟保存，采集前请等待提交完成。

The previous JSON preset format has been retired. Port the data to an initializer and re-export both scripts together. Existing exports remain self-contained. Keep their own capture files with the same export ID. A fresh export has a new ID.

旧版 JSON 初态配置已移除。迁移时将数据和校验放入函数，锁定版本后重新导出两份脚本。旧导出可继续独立使用，旧快照只能交给对应旧脚本复判。
