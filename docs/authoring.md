# 构建任务与判分器

[快速开始](../README.md) · [操作设备](running.md) · [来源适配](adapters.md) · [Coding Agent 技能](../.agents/skills/mtb-build-task/SKILL.md)

## 从用户描述出发

先区分不可替换的条件和允许变化的实例参数。若要测试“从买过的订单重新加购”，需要能识别历史商品、确定规格和检查购物车变化。若还要求“必须从订单点再次购买”，就需要能证明这个操作的事件。只检查购物车无法区分从搜索页加购的路径。

1. 把任务拆成来源信息、动作、目标、依赖与禁止的副作用。按应用和操作词分别查 `python3 -m mtb search "关键词" --json`，用 `show` 读具体实现的版本、链接和判分证据。
2. 先核对源端能否从 GUI 取得信息，再核对目标端是否能接受对应内容。两个应用都能运行，不保证有同款商品、相同账号、共享数据库或可用的分享链路。
3. 选择可观察的验收条件。遇到会直接改变成功标准的歧义，向需求方确认。允许换商品或参数时记录替换项。不能确认可做时保留未知状态。
4. 先试最小任务，在干净设备执行正例、未操作、错误对象、只完成一半和重置。收集到足够证据后再扩展任务规模。

## 找不到可行应用时

依次核对同名版本、跨来源组合、可用初态、GUI 操作和判分证据。用 `python3 -m mtb extensions 关键词` 查找[本地修复和扩展](../extensions/README.md)。发现等价且可验证的原版时自行选择，说明依据。尊重已限定的版本与操作路径。原始输入不可用时记录缺少的资源，只检查过部分版本时列出待核对范围。

若需要用户权衡，默认在当前对话里给出一项推荐、所需授权和替代方案。说明会改动的对象、数量、步骤、验收标准或应用功能。批量任务按[缺口审核](review.md)处理，先导出已就绪任务。保留原始要求，已放宽任务单独评估。

## 复用已有判分器

先在[实测案例](../examples/README.md#cases)中对照任务需求、改动层级、判分条件和验证范围。可下载的案例支持预览脚本及命令行导出，例如 `python3 -m mtb.cases diary --out out/case-diary`。复用前核对脚本依赖的初态和证据。案例中的授权只适用于当时的任务。

点击案例卡片或详情中的「配置任务」可换用其他应用组合或修改模板参数。只有固定方案时可点「查看配置」。在配置界面下载所选方案，案例详情中的下载仍对应原来的配置。不同版本的[实测结果](validation.md#examples)应分开记录。「来源库」还列出已接入的上游原题。两处下载都包含 `setup.py` 和带判分规则的 `evaluator.py`，不会改变「应用初始化」中的选择。

- `--sample` 按固定指令和已登记的应用组合导出，适合复现。
- `--example` 选择模板。`day-brief` 的 `--parameter` 是笔记标题，`music-mirror` 的是歌单名前缀。调整参数后请重新验证。
- 「来源库 → MAI-Gym 原题」按 `--app` 和 `--mai-task` 选择上游题面及判分器。本项目直接回放过 837 道原题中的 3 道。`music-mirror` 复用上游 `T03_like_current` 检查是否给歌曲点喜欢，另加两个平台的歌单检查，作为独立的项目示例提供。

运行 `python3 -m mtb show 应用ID` 查看 `tested_tasks`。逐项核对原文、应用版本、前置数据、回答格式和允许的副作用。完全匹配时可使用条目中的 `export_args`。条目若指定了 `export_module`，用该模块导出。例如 `python3 -m mtb.cases sms --out out/sms` 会保留原案例的 `local/sms-tables`。在新任务里复用行信要先核对 L4 授权，并在判分规则中读取 `mtb/sms-tables`。例如 `python3 -m mtb export --sample pickup-note/plus-one --out out/one-parcel` 会同时打包选择与规则。需要两个取件码时，不能把单件例子当作原题。见[取件码对照](../examples/pickup-note/README.md)。

要修改[固定任务](../examples/README.md)，复制相关选择文件和 `judge.py` 到新目录，保留已测原件。固定任务只提供已登记且指纹匹配的组合。网页不接收 Python 源码。自定义规则请在命令行中复查后通过 `--judge` 嵌入，再以新导出验证。

## 任务初态

所有 [L1 合成初态](initial.md)都用 `--initializer`。先按[审核流程](review.md)记录并确认，检验界面、回读与重置。参考[收据与课程日历](../examples/initial-state/README.md)、[双端曲库](../examples/custom-initializer/README.md)。任务若需修改应用，按授权范围使用[补丁](patches.md)或[独立网页](local-web.md)。

## 选择文件

普通目录可保存 `selection.json`。Agent 发起的 `choose` 在一次性确认后直接返回同一格式，见[候选确认](running.md#在已有-coding-agent-会话中选版本)。手写时使用目录中的实现 ID，应用名只是展示名。CLI 也能直接重复使用 `--app`。以下示例用两个来源，手动指定菜鸟的本地存储键，FoldMobileGym 的笔记状态自动采集。仍需核对 GUI、初态并编写规则。

```json
{
  "schema": 1,
  "task": "在笔记里保存菜鸟第一件待取包裹的取件码，标题为 Locker，保留原有笔记。",
  "apps": ["scalewob/cainiao", "foldmobilegym/notes"],
  "focus": "scalewob/cainiao",
  "observe": {
    "scalewob/cainiao": ["local:cainiao_v5_data_enriched"]
  },
  "locked": true
}
```

| 字段 | 约定 |
| --- | --- |
| `apps` | 去重的实现 ID 列表。`example` 可补全其需要的默认列表。手工选择多个实现时，按 ID 绑定，不以展示名合并 |
| `focus` | 初始化后优先停留的实现。其余先初始化，最后启动它。观察和判分可能再次切换前台 |
| `task` | 自定义任务说明，最多 4000 字符。不会自动变成规则 |
| `example`、`parameter` | 绑定可配置示例，可选参数仅限有参数定义的示例。修改原任务含义时改用自定义判分。非默认参数需要重新验证 |
| `instruction_lang` | 仅限内置示例，`en` 或 `zh`。省略时沿用旧版中文任务。自定义任务按 `task` 原文保留 |
| `mai_task` | 对应一个 MAI 实现的原题 ID。与 `example` 互斥。题面按固定版本取得，不能同时自定义题面 |
| `observe` | 按实现列出要读取的ScaleWoB 独立网页的 `state:字段名` 或 `local:键名`、AppSim JSON 路径、DigiWorld 与 PhoneWorld 的 SQLite 列投影或单一原生应用的 `ui:visible`。内置样例会自动加入必需字段 |
| `restore` | 按 DigiWorld 实现指定布尔值。Music 默认恢复，其余默认仅启动。选列会读取实际数据库，未恢复时可能是访客数据 |
| `fingerprints` | 选中 ID 到当前安装方案短哈希的映射。网页下载时自动填充。传入后必须完整匹配，版本变化时重新审阅。原始输入依靠完整哈希校验 |
| `locked` | 供 Coding Agent 解释用户是否指定了准确的实现组合。导出总是使用明确指定的 ID |

网页允许保存仅收录项并传给 Coding Agent。当前版本只给有 Android 方案的实现生成脚本。`--selection` 可以配合 CLI 补充空字段，不接受相互冲突的参数。`python3 -m mtb plan --selection selection.json` 可先看完整计划。

网页保留导入文件中所选版本的 `observe`，不提供逐项编辑。构建新任务时，Coding Agent 应逐条核对成功条件与禁止的副作用，根据 `show` 输出和[驱动约定](adapters.md)在选择文件中补充必要的读取项。先比较 GUI 操作前后的数据，再确认错误操作不会满足规则。

例如，运行 `python3 -m mtb show scalewob/taobao` 可查看 `queries`，在选择文件中加入 `"observe": {"scalewob/taobao": ["state:cart"]}`。判分时按商品的稳定标识比对 `before["scalewob/taobao"]["app"]["state:cart"]` 与 `after` 中的数量。只检查购物车无法证明代理曾进入哪个页面。每个 ScaleWoB 应用从官方网页独立构建，首次准备方式见[来源适配](adapters.md#scalewob-独立网页)。

### 从命令行导出带规则的任务

```sh
python3 -m mtb export --example music-mirror --out out/music-mirror
python3 -m mtb export --app maigym/marlin_mail --mai-task T12_undo_archive --out out/archive
python3 -m mtb export --selection examples/mark-email-read/selection.json --judge examples/mark-email-read/judge.py --out out/custom
```

自定义任务可先用普通应用选择运行 `python3 -m mtb export --selection selection.json --out out/draft`。也可在「应用初始化」选好可导出的组合，从「用 Agent 构建任务 → 构建流程和开发工具」下载开发模板 `mobile-starter.zip`。两种方式都能得到一对草稿文件。用 `--capture-only` 探索判分依据，再将判分函数单独保存为 `judge.py`。缺少规则时请求评分会返回 `invalid`。

`--judge` 只接受本地、可信、顶层只有一个指定函数的 Python 源文件。它会嵌入判分器，并影响本次导出 ID。需要辅助代码时用函数内的导入和嵌套函数。格式检查无法隔离代码执行风险，不应运行不可信来源的规则。没有提供 `--judge` 时，也可以直接在导出的 `evaluator.py` 中填写函数体并保留自己的版本记录。

## 采样和比较

在已初始化的草稿目录中执行两次采样。两次采样之间通过正常 GUI 操作目标应用。

```sh
python3 evaluator.py --capture-only --save untouched.json
python3 evaluator.py --capture-only --save changed.json
```

截图和观测分开使用。初态保存在本轮主机记录，`--save` 文件中包含同一轮的 `before` 和 `after`。`--capture-only` 返回 `captured`，没有分数。证据留在本地。回到仓库后可以查看差异。

```sh
python3 -m mtb compare out/draft/changed.json
python3 -m mtb compare out/draft/run1.json out/draft/run2.json
python3 -m mtb compare out/draft/run1.json out/draft/run2.json --after
```

一个文件比较同一轮前后状态，两个文件默认比较两轮初态，`--after` 比较两轮终态。要求相同导出 ID。命令只返回字段路径、差异类型和计数。字典键本身可能带业务信息。数组按位置对比，长度变化单独记录。业务判定应按稳定 ID 配对。不要自动忽略时间、随机数或当前用户字段，先判断它们是否属于任务要求。

### 先确定保存时机

编辑器里显示的内容可能尚未持久化。先用草稿验证需要点保存、退出编辑器、等待明确的完成提示，还是应用会异步保存。必要时对照两份 `--capture-only` 记录，正常重开页面核实数据。在正式验收前约定读取时机、超时和需要稳定的字段，正反例用同一标准。保留过早采样时的失败，不允许反复判到想要的分数。读数确实不足时说明缺口，区分尚未提交的操作和无法观测的状态。

## 判分契约

```python
def judge(before, after, answer, bridge, cache):
    app = 'mobilegym-plusplus/alipay'
    history = before[app]['app']['billSearchHistory']
    if history:
        raise ValueError('Expected empty initial search history')
    return {'latest_search': bridge.searched(before[app], after[app], 'GitHub')}
```

- `before`、`after` 是以实现 ID 为键的观察字典。当前状态缺少必需字段时应抛异常。不能用默认空列表掩盖读取失败。判分阶段不要安装、重置或模拟点击。
- `answer` 是 `--answer` 提供的最终答案。离线复判也要传入相同答案，原始快照不包含这个命令行参数。`bridge` 为配对的初始化模块，含 `SPEC` 和可复用读取与判定函数。`cache` 为主机缓存路径。可参考[内置规则](../mtb/templates/rules)和[完整邮件示例](../examples/mark-email-read/README.md)。
- 函数返回非空字典，键为具名检查点，值必须是 Python 布尔值。所有检查都通过才得 1 分。无有效观察、已满足的初态、错版本或证据不全时抛出异常。上游判分器可能有部分分，当前统一输出为二元任务成功。
- 导出对由同一标识关联。初态还绑定设备、测试包哈希和本次运行标记。WebView 重建会导致本轮无效。外部手工更改设备状态、手工改写脚本或离线 JSON 并非可信执行环境能防止的情形。离线复判用于调试，不能作为防篡改证据。

| 状态 | 退出码 | 分数 | 含义 |
| --- | ---: | --- | --- |
| `pass` | 0 | 1 | 全部条件满足 |
| `fail` | 1 | 0 | 证据可用，至少一个条件未满足 |
| `invalid` | 2 | `null` | 任务未配置、读数异常、资源缺失或运行失效。训练前单独排查 |
| `captured` | 0 | `null` | 仅采样，没有执行判分 |

## 过程要求和跨应用依赖

[邮件归档再撤销的判分边界](validation.md#examples)需要应用受理的事件和当时的目标 ID。起点和终点都是收件箱，终态不能单独证明过程。MAI-Gym 通过固定脚本取得这种事件，其他来源逐项核实。

`music-handoff` 同时检查原题喜欢集合和目标歌单增量。`price-note` 准备时调用模拟微信自己的登录逻辑，使用虚拟会话，不连接真实账号。判分时查验固定商品价格与微信新增消息，能确认收件人、文本和次数，无法证明代理访问过商品页。若用户坚持特定信息来源或顺序，必须增加有效过程证据，或与用户确认缩小验收范围。

## 同一条规则跨项目复用

[退款记笔记](../examples/refund-note/README.md)固定任务语义和判分函数，替换两端的具体安装包。源端以初始账单的唯一匹配行推导金额，操作端需要从可见 GUI 提取金额，不能访问初态文件。目标端按稳定 ID 比较增量，拒绝多建、入回收站、改旧笔记或金额错误。已有搜索痕迹、重复主键和进程重启按证据无效处理。用真实 GUI 负例检验未完成的操作，再对离线证据做[受控改动](../tools/check_refund_cases.py)，覆盖 GUI 难以制造的异常。

代码相同、字段名相同或实现同名都不足以推断功能相同。请保留用户指定的版本、输入和过程限制。`show` 的 `observations.same_app_files` 只比较打包清单里应用自身目录下的文件，不含共享系统。
