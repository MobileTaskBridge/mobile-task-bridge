# Share your task · 分享任务

[中文说明](#中文说明)

The **Community** page in `python3 -m mtb browse` reads the reviewed collection in your checkout. **My Tasks** reads local history. A draft stays on your computer. The page has no upload endpoint, account system or publishing token. A newer checkout can contain additional reviewed versions.

## Use a contribution

**Download task ZIP** gives you `setup.py` and `evaluator.py`. **Download source ZIP** includes the editable inputs, README, dependent components and the project's `LICENSE` and `NOTICE.md`. Component source packages and `community get` include both notices too. Keep these two files together, unchanged, and check the source with the same version of the project. Open a component to download it on its own. **Adapt this task** prepares a prompt for your coding agent. Review code before running it. Check the requirements in [Running](running.md) and use a dedicated emulator.

```sh
python3 -m mtb community list
python3 -m mtb community export sms@1 --out out/sms
python3 -m mtb community get prices@1 --task --out out/prices-source
python3 -m mtb community get button-contrast@1 --out out/contrast-source
python3 -m mtb community check --root out/prices-source
```

Choose new output directories. The task version binds the exact component versions and the generated script pair in this checkout. Keep the checkout revision or release ZIP with your experiment. A download never installs an app, runs submitted code, registers extensions, or imports someone else's history. A setup script may still require upstream downloads or user-supplied resources.

| Level | What can be reused | How to use it |
| --- | --- | --- |
| L0 | App IDs, observations, task and rule | Inspect `selection.json` and `judge.py`. Built-in templates can specify a named rule instead. |
| L1 | Synthetic starting data | Pass the reviewed `initializer.py` as [`--initializer`](initial.md). One initializer can cover multiple apps. Copy any `observe` and `restore` settings from its optional `options.json` into the new selection. |
| L2 / L3 | Bug fix or added behavior | Inspect the manifest and edits. In a disposable checkout copy the reviewed `registry/` contents into `extensions/` without overwriting local work. Use [`--extension`](patches.md) with the registration ID. |
| L4 | A self-contained WebView app with text assets (HTML, JS, CSS, JSON, SVG) | After review, use the same directory layout and [`--local-app`](local-web.md). The original SMS Tables task uses `local/sms-tables`. For new tasks the vetted catalog version is `mtb/sms-tables`. |

For instance, `out/contrast-source/patches/button-contrast/1/registry/mobilegym-plusplus/taobao/button-contrast/` contains the fix and its target fingerprint. The price task also needs matching phone listings and the JD checkout record. Downloading the fix alone does not pull in either. See [permissions](review.md) before adapting a task. Approval for an old build never authorizes a new one.

## Share a registered version

Use **Copy pinned command** on a local entry. Send the command and your checkout or release version. The recipient runs it at the project root. `--revision` checks the exact digest of the entry and its dependencies before writing files. For a task, it also covers the script pair. If the check fails, use the matching checkout. Changing the output directory is safe.

On a public HTTPS site, **Copy version link** links to a specific entry and digest. The target page rejects a stale digest. The command below the entry works across machines, including for HTTP previews. A local browser address points to the current machine.

## Make a private draft

In **My Tasks**, open a formal export and choose **Share**. Pick the whole task or select components, then copy the prompt to your coding agent with the repository open. It follows [the sharing skill](../.agents/skills/mtb-share-task/SKILL.md). The browser requests an inventory of one verified event. The prompt contains local IDs and a digest. Keep it in your trusted workspace. A draft, a restored pair, an old script-only archive or an incomplete export cannot supply this inventory.

For the CLI, replace `ATTEMPT`, `N` and `REVISION` with values from that event. Add `--only COMPONENT_ID` once per desired component for a components-only submission. Dependencies are included or referenced by version. Use a short, unused ID.

```sh
python3 -m mtb share inspect ATTEMPT --event N
python3 -m mtb share draft ATTEMPT --event N --revision REVISION --id my-task --out out/share-my-task
```

`share inspect` lists tasks with identical script bytes in `matching_tasks` and component source matches (ignoring formatting in registry JSON) in `matching_sources`. Review the dependencies, too. For example, if a class initializer and its dependencies match `class-schedule@1`, reference that key in `components` and omit the duplicate initializer directory from your contribution. Verify both scripts again. If the entire task matches `classes@1`, share the pinned command for that task.

The output is **private, unredacted source material**. Selection text, rules and patches may contain personal data. Review all files, replace private records with synthetic ones and confirm you have rights to share the remaining material. Keep evidence, private history, device IDs, keys, accounts, APKs, generated scripts, third-party snapshots and caches out. The limited string and file checks cannot determine consent or detect every secret.

Complete each `manifest.json` with the author's chosen credit, license and English/Chinese pairs for `title`, `summary` and `validation`. Explain the observed outcomes and limitations. Replace the task README with prerequisites, instructions, grading criteria, reset and test steps. Keep the contribution in the ignored directory while editing. Verify it in a fresh folder.

```sh
python3 -m mtb community check --root out/share-my-task
python3 -m mtb community export my-task@1 --root out/share-my-task --out out/share-rebuild
```

Skip the second command for components alone. Compare both files against the archived version restored with [history](review.md). Explain any difference and revalidate changed inputs. Test success, inaction, an incorrect result, reset and replay when authorized. Summarize results without posting captured evidence. Ask for a separate decision before changing requirements or publishing.

## Submit and review

The full source checkout accepts pull requests. Copy only the reviewed version folders from the draft into `community/`. Prefer an existing component reference when its contents match. Keep the original export intact and recheck the resulting script digest.

- Use `tasks/ID/VERSION/`, `initializers/ID/VERSION/`, `patches/ID/VERSION/` or `apps/ID/VERSION/`. A version is a positive integer stored as a string. Revisions get a new folder. Never edit a published version in place.
- A task lists `components` in build order. Components list `dependencies` as exact `id@version` references. Local registrations retain the directory hierarchy under `registry/`. The project starters reuse the original files under `examples/` via a fixed mapping. Source downloads materialize those files.
- Run `python3 -m mtb community check --root community`. It checks unregistered inputs as well as existing pins without running their Python or web code. Include the output digests and a summary in the PR. Do not edit `community/registry.json` or grant your own badges.
- Maintainers review rights, privacy, code, prerequisites, source digests and the device claims. After approval, add each report entry to `community/registry.json` with `origin` set to `community` and an explicit `checks` list, update the distribution allowlist and run the release checks. Only registered versions appear in the browser. A community app needs a separate adapter review to enter the main catalog.

**Checks are independent.** A contribution records its origin. `reproducible` means the pinned files and build agree. `author_tested` and `maintainer_tested` identify who tested the task. `independent_review` denotes a separate evaluator review. Component records say when tests only covered the parent task. These labels do not certify code safety or future upstream availability.

## 中文说明

运行 `python3 -m mtb browse`，打开「社区」。这里列出当前仓库版本已收录的任务和组件。「我的任务」只展示这台电脑上的历史记录。网页不接收投稿文件，也不会自动上传。

**想直接使用**，下载任务 ZIP，解压后得到 `setup.py` 和 `evaluator.py`。先检查代码，按[运行指南](running.md)准备上游资源和专用模拟器。**想换一道题**，点「按此改编」，把提示词交给自己的 coding agent。**只想拿一个组件**，打开组件详情下载源码。例如比价任务用了同款商品数据、淘宝按钮配色修复和京东结算记录。只取配色修复，就不需要另外两项。上面的[命令示例](#use-a-contribution)也可以直接用。

- L0 可以复用应用组合、状态读取方式和判分逻辑。L1 的合成初态通过 `--initializer` 接入。如果附带 `options.json`，在新任务中核对并沿用相关的状态读取和恢复设置。
- L2 修复和 L3 功能扩展应先检查补丁和目标版本，再把 `registry/` 下的内容按原目录结构放到独立副本的 `extensions/`，用 `--extension` 指定。不要覆盖已有扩展。
- L4 分享的是独立应用源码，目前公共发行包仅收录 HTML、JS、CSS、JSON 和 SVG 等文本资源。检查后用 `--local-app` 引用。行信原题沿用 `local/sms-tables`，新任务可直接用目录里的 `mtb/sms-tables`。改编时重新核对[授权](review.md)。

**想分享自己的成果**，在「我的任务」里找到对应的正式导出，选择分享整题或勾选组件，把生成的提示词复制给 coding agent。它会按[分享指南](../.agents/skills/mtb-share-task/SKILL.md)核对这次导出的归档和版本摘要，在 `out/` 下整理草稿。草稿导出、只有脚本的旧记录和缺少输入的归档无法直接分享。也可以按[命令行步骤](#make-a-private-draft)操作。

如果社区已有相同脚本，在详情页点「复制带版本的命令」，把命令和当前仓库版本发给对方。对方在同版仓库中运行即可。`--revision` 会在写入前核对版本摘要。正式 HTTPS 站点还可以「复制版本链接」，链接中的摘要不匹配时会提示版本不可用。请勿直接发送本机网页地址。

下载整题或组件源码时会附带项目的 `LICENSE` 和 `NOTICE.md`。请成对保留这两份文件，用同版仓库核对。如果只是组件源码相同，先核对依赖，再用已有版本号替换重复组件，重新验证两份脚本。

草稿保留原始内容。请逐一检查题面、代码、补丁和初态，把私人信息换成合成数据，核实署名和分发许可。不要提交历史记录、设备证据、账号、密钥、第三方资源包或 APK。补齐中英文简介、实测情况和复现步骤。用 `community check --root` 校验依赖，再在新目录重建整题，对照归档的两份脚本。只分享组件时核对其依赖和适用范围。若脱敏影响任务要求，先与用户确认，再按需重新验收。

**决定投稿后**，只把审查过的版本目录放进 `community/`，按[投稿流程](#submit-and-review)提交 PR。未经用户明确同意，coding agent 应停在本地草稿。每次修改都用新版本号，任务通过 `id@版本号` 引用组件。维护者审核后登记到 `registry.json`，网页随仓库更新。是否由作者实测、维护者复测、通过独立审查，与能否按同一版本重建分别标注。组件如果只随整题测过，会写清楚验证范围。
