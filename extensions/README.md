# Local app extensions · 本地应用扩展

[Agent workflow](../docs/agent-workflow.md) · [任务构建](../docs/authoring.md) · [Batch review · 批量审核](../docs/review.md)

A checkout can keep reusable edits under `extensions/<source>/<app>/<name>/`. Git ignores local extension data. CLI search, `show` and `extensions` can discover it. The web server does not accept patch files. The base catalog and its test results stay unchanged.

本机修复和新增能力按具体实现登记。先检查原版、不同来源的组合和允许调整的初始数据。用户已限定版本、功能或数据时保留这些约束。应用的可修改范围取决于[上游条款](../NOTICE.md)与用户授权。扩展内容会进入导出的脚本，分享前检查许可、代码和数据。

| Level | What belongs here · 管理方式 |
| --- | --- |
| L0 | Use the original implementation. 保留原版。 |
| L1 | Write a [trusted initializer](../docs/initial.md). 获准后编写初态函数，验证回读与重置。 |
| L2 | Repair an existing interaction. 例如修复已有按钮无法保存的问题。 |
| L3 | Add a reusable feature. 复用原有逻辑，检查其他对象、错误输入和副作用。 |
| L4 | Register a project or [deploy a local web app](../docs/local-web.md). 可导出自包含的离线网页，其他独立应用仅登记。 |

## Try a local edit · 试用本地修改

Check terms and approval first. This optional L3 example adds a CSS preference in the Sonora WebView. It exercises packaging. No task answer or grading logic belongs here. Run `python3 -m mtb show maigym/sonora_music` to confirm the base fingerprint. Review the actual upstream file before adapting to a newer version.

下面以 Sonora Music 响应系统减少动画偏好为例。先核对 `show` 的 `fingerprint`，在本地新建 `extensions/maigym/sonora_music/motion/`，仅在使用者同意后创建这两个文件。

**manifest.json**

```json
{
  "level": "L3",
  "base": "4a6d49df0f4f494394fbf708",
  "summary": "Respect reduced motion",
  "capabilities": ["减少动画", "reduced motion"]
}
```

**changes.json**

```json
[
  {
    "path": "index.html",
    "before": "</head>",
    "after": "<style>@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}</style></head>"
  }
]
```

```sh
python3 -m mtb extensions "reduced motion"
python3 -m mtb plan --app maigym/sonora_music --extension maigym/sonora_music/motion
python3 -m mtb export --allow L3 --app maigym/sonora_music --extension maigym/sonora_music/motion --out out/motion
python3 out/motion/setup.py describe
python3 out/motion/setup.py prepare
```

This demonstration exports a setup and a starter evaluator. For a graded task supply a custom `--selection` and a reviewed local `--judge`. To freeze the reviewed revision, use the full `pin` from `extensions` in both `plan` and `export`. Repeat `--extension` to combine edits. Each pair embeds the selected edits. A new computer still needs the base resources and the build tools. The original and edited app have the same Android package name, so compare on clean test devices.

本例未提供业务判分规则，正式任务请同时传入自定义 `--selection` 与 `--judge`。确认后用完整的 `--extension ID@摘要` 导出。修改后的应用有单独的构建缓存。导出文件可以脱离扩展目录运行，仍需基础资源和相应工具链。修改版与原版共用 Android 包名，已有不同签名或内容的包不会被覆盖。分开使用干净的专用模拟器。

## Compatibility · 兼容范围

| Driver | Edit paths · 可修改的已有文本文件 |
| --- | --- |
| MAI-Gym | `index.html` from the pinned app |
| ScaleWoB | Frozen local site after adapter transforms, e.g. `js/store.js` |
| MobileGym, MobileGym++, FoldMobileGym | App source before compilation, e.g. `apps/Cainiao/CainiaoApp.tsx` in MobileGym++ |
| PhoneWorld | Paths under the selected app’s `app/src/main` after compatibility fixes, e.g. `assets/seed.json`. Research terms apply. |

A replacement edits one unique text fragment. A [file addition](../docs/patches.md) creates a new source file alongside existing app files. Check all edits with `setup.py prepare`. Build scripts, host probes, prebuilt APKs and the PhoneWorld manifest are outside this interface. Changes that require new probes or readers go through [driver review](../docs/development.md). The CLI accepts extensions for custom plans only. Preserve tested examples and upstream graders.

用 `create` 在现有应用目录增加文件，用 `before` 和 `after` 接入已有页面。见[笔记批量创建副本](../examples/patch-business/README.md)。修改只发生在已校验的临时构建副本里。创建相同功能前先搜索，复用时审阅实际补丁及依赖。每段 `before` 必须在应用前唯一匹配。基础版本漂移、依赖成环、补丁冲突、文本不匹配都会阻止相应导出或构建。代码可能随应用构建或运行而执行。摘要用于核对版本，不能替代人工审查。请勿在补丁中嵌入凭据、私有数据、整份上游资源或绕过任务的快捷方式。

- `requires` and `conflicts` are optional arrays of sibling names such as `["cart-fix"]`. Dependencies apply first and their digests contribute to the parent pin. 使用同一应用下的扩展名，执行顺序为依赖优先，重复依赖只应用一次。
- `observations` lists evidence hints. Verify them and configure supported `observe` fields separately. 提示字段不会自动增加读取权限。
- Optionally record `validation.json` with `digest` and a short `evidence` note covering devices, positive, negative and reset checks. Local evidence expires when the pin changes. 本地验证说明不计入原版的任务实测统计。私有复跑脚本可放在扩展下的 `tests/`，不会自动执行。

## Independent projects · 独立项目

A separate implementation can register `extensions/local/my-app/manifest.json`. Use `{"level":"L4","project":"relative project location","revision":"fixed revision","summary":"Local calendar","capabilities":["calendar"]}`. The CLI lists it as `registered-only`. The locator is informational. Review and integrate its build, reset and observation contracts before deployment.

独立应用可按上例登记，供 Agent 检索。使用 [WebView 接口](../docs/local-web.md)的独立网页可直接在本机部署。其他形态仍须完成[来源适配](../docs/development.md#add-an-app-or-source--新增来源)。
