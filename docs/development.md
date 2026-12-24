# Development · 开发与验证

[How to contribute](../CONTRIBUTING.md) · [Task rules](authoring.md) · [Integration matrix](adapters.md) · [Release checks](release.md)

Use the full source tree for development. The catalog and exporter run from the checkout with Python 3.10+ and the standard library. The UI uses plain HTML, CSS and JavaScript. Run commands in the project root. Keep task attempts in `out/`, local app changes in `extensions/` and downloaded resources in your separate cache.

## 文件入口

| 路径 | 用途 |
| --- | --- |
| [mtb/catalog.py](../mtb/catalog.py) | 目录索引、中文名称归并、关键词、示例元数据、任务提示词 |
| [mtb/data](../mtb/data) | 目录、安装方案、版本和校验、任务标志、已发现的数据字段、带方案指纹的实测标记 |
| [mtb/data/sources.json](../mtb/data/sources.json) | 按目录中的来源名称登记论文、代码、主页、数据集和双语简介 |
| [scale-pages.json](../mtb/data/scale-pages.json) · [scale-fields.json](../mtb/data/scale-fields.json) | ScaleWoB 官方网页清单和允许读取的字段。用 `python3 -m mtb show scalewob/taobao` 查看 `queries`，如 `state:cart` |
| [mtb/web](../mtb/web) · [mtb/server.py](../mtb/server.py) | 项目介绍、实测案例、应用目录、来源库、我的任务、提示词、一次性候选确认和本地下载 |
| [mtb/cases.py](../mtb/cases.py) · [案例记录](../mtb/data/cases.json) | 双语案例、已审核的构建输入与脚本版本检查 |
| [site](../site) | 双语项目介绍。完整的[只读站点](release.md#static-site)由 `tools/build_site.py` 生成，复用本地网页的目录、来源、案例和社区视图 |
| [mtb/extensions.py](../mtb/extensions.py) · [本地扩展](../extensions/README.md) | 本地检索、依赖和冲突校验、构建时的文本修改。私有目录与浏览器请求隔离 |
| [mtb/batch.py](../mtb/batch.py) · [审核流程](review.md) | 汇总缺口、按任务范围确认、分目录导出 |
| [mtb/export.py](../mtb/export.py) | 校验选择、检查同包冲突、合并 Python 运行代码、模板和规则、生成两个文件 |
| [mtb/runtime](../mtb/runtime) | 固定输入、构建、设备传输、状态读取、任务生命周期和可复用规则 |
| [mtb/templates](../mtb/templates) | Android 调试模板、网页观察、应用构建入口、判分器与示例函数 |
| [mtb/compare.py](../mtb/compare.py) | 单轮状态变化与跨轮初态字段差异 |
| [mtb/emulator.py](../mtb/emulator.py) | 生成并清理临时 AVD |
| [tools](../tools) · [tests](../tests) | 版本清单、离线单测、浏览器与设备复现 |

## User requests and evidence

The [history store](../mtb/history.py) records permissions, proposals and attempts. [Artifacts](../mtb/artifacts.py) bind each export event to immutable inputs. [Evaluator review](../mtb/audit.py) binds the plan and case results to one formal export. Use a separate `MTB_HISTORY_DIR` for integration tests. Use a new attempt for changed logic, and confirm the previous pair can still be restored.

## 本地下载与任务草稿

「应用目录」中的「应用初始化」调用 `POST /api/setup`，只返回 `setup.py`。「实测案例」通过 `POST /api/case-files` 预览两个脚本，通过 `POST /api/case` 下载对应 ZIP。两者只接受案例 ID 和版本摘要。仅报告的案例不提供脚本。案例浏览和下载不写入「我的任务」。

部分案例卡片和详情提供「配置任务」或「查看配置」。配置界面中的固定组合调用 `/api/sample`，可调整模板和「来源库 → MAI-Gym → 原题」调用 `/api/export`，均将配对脚本保存为 `mobile-task.zip`。这些下载独立于案例详情所展示的配置。给 Coding Agent 的开发模板使用应用目录中的选择，导出 `mobile-starter.zip`，仅支持采集，需另写判分规则。网页不接收自定义 Python 代码。

修改 [tasks.js](../mtb/web/tasks.js) 或 [samples.js](../mtb/web/samples.js) 时，分别检查应用选择、示例编辑和 MAI-Gym 原题三份草稿。退款和单件取件码示例各有固定与可调整的版本，切换方案时核对题面、版本和规则。切换页面、下载任务都应保留原应用选择。网页只编辑起始应用、登录状态和会话恢复等初始化设置。导入带 `observe` 的选择文件后，检查所选版本的读取项能否随 JSON 和提示词保留。`/api/prompt` 按界面语言生成含仓库文档引用的提示词，交给使用者复制到自己的 Agent。

## Add an app or source · 新增来源

1. Choose a stable ID and record provenance, the original project, benchmark-specific variants and distribution channel in [catalog.json](../mtb/data/catalog.json). Record bilingual source metadata in [sources.json](../mtb/data/sources.json). Include official preview and license links where available. Keep reference-only entries explicit when an input is unavailable.
2. A deployable version needs a pinned [driver](../mtb/data/drivers.json), verified inputs and a documented way to launch and reset. Start with the closest adapter under [runtime](../mtb/runtime). Implement only necessary state readers. Never send arbitrary commands, URLs or local rule code through the web API.
3. Test a dedicated emulator. Keep source revision, ABI, API level, prompt requirements, initial state and reset differences. The [verified records](../mtb/data/verified.json) use the plan fingerprint to invalidate stale evidence. Preserve unsupported cases and add a test that would catch an accidental promotion.
4. Update the [adapter matrix](adapters.md), [source example](source-examples.md), [overview](sources.md) and affected English and Chinese documentation. Add new runtime files to the sorted [release list](../tools/release-files.txt).

新增来源先记录版本和出处，再分别验证预览、获取、安装、重置、状态读取与判分。只提供项目页时如实标注。不要把目录命中、可安装或可读取状态当作任务已通过。

## Add an example · 新增示例

优先在项目外创建选择文件和判分函数，参考[邮箱任务](../examples/mark-email-read/README.md)。需要纳入内置示例时，在 `EXAMPLES` 填写中英文标题、任务文本、来源 ID、判分条件和搜索词。在 [rules](../mtb/templates/rules) 下添加同名判分文件，或用 `rule` 指向已有规则（如 `day-brief`、`refund-log` 和 `pickup-log` 共用 `quick-note`）。检查 `choose` 的必需观察字段和 `validate_initial` 的初态约束。增加正例、错误对象、额外副作用以及重试的验证。网页和 CLI 共用相同定义。

新增实测案例时，在[案例记录](../mtb/data/cases.json)中分开标明 Android 操作和离线变体，注明实测范围及限制。只公开脱敏的摘要与有权分发的输入。可下载案例在 [mtb/cases.py](../mtb/cases.py) 登记构建方式，将对应输入列入[发布清单](../tools/release-files.txt)。代表配置可引用 `sample` 指定固定组合，或用 `example` 和 `lang` 指定模板与指令语言。复核实测结果后更新 [case-lock.json](../mtb/data/case-lock.json) 中的脚本对摘要。若引用的是[旧版实测](validation.md#examples)且当前脚本的摘要与当时不同，标明 `historical: true`，同步更新[双语索引](../examples/README.md#cases)。下载和命令行导出都按该摘要校验。不得读取用户的私有扩展或历史记录来生成公开案例。

案例中的固定方案使用 [mtb/samples.py](../mtb/samples.py) 中显式登记的组合。新文件不会自动公开。每组使用相同任务原文，选择文件和 `judge.py` 通过校验后，再核对版本与实测记录。更新组合前复测 Android 正反例，确认通过后运行 `python3 tools/check_samples.py --write` 并检查 [sample-lock.json](../mtb/data/sample-lock.json) 的差异。指纹覆盖示例 ID、解析后的选择、规范化的判分函数和各版本指纹，用于检测意外改动。它不提供身份认证，也不覆盖所有运行代码。更新通用运行代码后单独核对导出文件和实测记录。

Add one positive case, an untouched baseline, a wrong target and any meaningful partial outcomes. Verify offline replay and compare the reset with the original state. If only a final value can be observed, state that limitation. Update a lock only after verifying the changed pair on Android. The [recorded music demo](validation.md#music) also has an exact script digest check.

## Local checks · 本地检查

```sh
python3 -m unittest discover -s tests
python3 tools/check_public.py
python3 tools/check_samples.py
python3 tools/build_release.py --out out/release
```

For UI changes use Playwright in a separate environment. Use an empty output directory for screenshots. Browser checks start only a loopback server and test both languages. They verify selections, copied prompts, sample downloads, narrow layouts, history, reconnect and the standalone overview.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --only-binary=:all: playwright==1.66.1
python3 -m playwright install --only-shell chromium
python3 tools/check_ui.py --screens out/browser
```

以上命令检查离线逻辑、目录、示例和便携包。浏览器测试只需本机回环服务。实机路径需要另行验证，见[可复跑的设备演示](validation.md#music)。仅在明确允许的专用设备上进行有副作用的测试。提交前检查 Git 状态，尤其是截图、原始读数、用户输入和缓存。
