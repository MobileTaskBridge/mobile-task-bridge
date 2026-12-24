# Local WebView apps (L4) · 接入独立网页应用

Bring a trusted, self-contained web project into a custom task. The CLI builds an offline Android WebView with the selected assets and a fixed state reader. Use [the local extension registry](../extensions/README.md) for discovery. A plain L4 registration without a `web` section remains informational.

独立开发的静态网页可以作为一个新应用导出，与现有应用一起安装、重置和判分。只处理已获准使用的代码与素材。新应用应按自建实现单独报告。用户点名某个平台时，替换产品需另行确认。

## SMS Tables · 行信

Search for **SMS Tables** (`mtb/sms-tables`) in **App Catalog**. The preview simulates messages in the current tab’s memory and resets when you reload it. It never accesses your phone or personal messages. To install the app, select it and export **App setup**. The [source](../examples/cases/sms/registry/local/sms-tables/site) ships with this project. With the [Android build tools](running.md#主机准备) installed, you can build the APK offline.

在应用目录里搜「行信」（`mtb/sms-tables`）。预览只在当前标签页的内存里模拟收发短信，刷新后恢复初始数据。它不会访问手机或读取个人短信。想把行信装到模拟器上，选中它并导出「应用初始化」脚本即可。项目自带[源码](../examples/cases/sms/registry/local/sms-tables/site)，备好 [Android 构建工具](running.md#主机准备)后就能离线打包。

To reuse the app in a new task, obtain [L4 reuse permission](review.md) and read `after['mtb/sms-tables']['app']` in your judge. To reproduce the original bookkeeping task, run `python3 -m mtb.cases sms --out out/sms`. That [judge](../examples/cases/sms/judge.py) uses the archived ID `local/sms-tables`. Both IDs refer to the same Android package. Choose one per environment.

在新任务里复用行信需要获得 [L4 复用授权](review.md)。判分时可从 `after['mtb/sms-tables']['app']` 读取短信、规则、表格和事件记录。要复现实测的短信记账任务，请运行 `python3 -m mtb.cases sms --out out/sms`。原案例的[判分规则](../examples/cases/sms/judge.py)按归档时的 ID `local/sms-tables` 读取状态。两个 ID 对应同一个 Android 包，每个环境只选一个。

## Run Parcel Desk · 运行示例

From the repository root, copy the [example](../examples/local-web/parcel-desk) into an unused registry entry. The Python copy refuses an existing destination. Review the manifest and source files. Look for the full `pin` in the listing. You can substitute the pin for the bare ID in both commands to reject changes after review.

在仓库根目录执行。逐项审查文件后，可把下方两个命令中的 `local/parcel-desk` 替换为查询结果里的完整 `local/parcel-desk@摘要`，锁定此次审阅过的版本。

```sh
python3 -c "import shutil; shutil.copytree('examples/local-web/parcel-desk', 'extensions/local/parcel-desk')"
python3 -m mtb extensions "parcel pickup"
python3 -m mtb plan --local-app local/parcel-desk --selection examples/local-web/selection.json
python3 -m mtb export --allow L4 --local-app local/parcel-desk --selection examples/local-web/selection.json \
  --judge examples/local-web/judge.py --out out/desk
python3 out/desk/setup.py describe
python3 out/desk/setup.py prepare --offline
```

Use the [Android tools and a disposable emulator](agent-workflow.md#run-on-a-dedicated-emulator). From the same checkout, run each step individually. The first and last evaluations should exit 1. A saved result and its replay should agree. Exit 2 indicates missing evidence or a setup error.

使用专用测试模拟器，替换下面的序列号。逐条运行。未操作和重置后应为 `fail`，退出码 1。若为 `invalid`，退出码 2，需检查证据或环境。只在本机保存设备快照。

```sh
export ANDROID_SERIAL=emulator-5592
cd out/desk
python3 setup.py init --offline
python3 evaluator.py
# In Parcel Desk, mark A27 (North lobby) as collected, then confirm.
python3 evaluator.py --save pickup.json
python3 evaluator.py --replay pickup.json
python3 setup.py init --offline --reset
python3 evaluator.py
```

| Action · 操作 | Expected · 结果 |
| --- | --- |
| Open the confirmation dialog or cancel · 仅打开对话框或取消 | fail |
| Confirm A27 only · 仅确认 A27 | pass |
| Confirm A72 instead of A27, or collect both · 误选 A72 或两件都取 | fail |
| Reset · 重置 | fail |

The [judge](../examples/local-web/judge.py) checks saved parcel records. It cannot establish the exact sequence of taps. For the [batch equivalent](../examples/local-web/batch.json), return to the repository root and run `python3 -m mtb batch examples/local-web/batch.json --allow L4 --out out/desk-batch`. Each task supplies its own `local_apps` list of IDs or pins.

## Add an app · 新建应用

1. Place [manifest.json](../examples/local-web/parcel-desk/manifest.json) under `extensions/local/<slug>/`. Use a lowercase ASCII slug, set `level` to `L4` and supply a summary and a fixed revision. Set `project` to one child directory containing the compiled site. The CLI runs no project-specific build scripts.
2. Under `web`, provide a short launcher `label` and a list of `files` relative to the project. Include `index.html`. Use plain file names with ASCII letters or digits at the start of each component. Nested paths use forward slashes. No symlinks, hard links or hidden files. Include only needed assets, up to 256 nonempty files and 8 MiB combined. Supported types include UTF-8 HTML, JS, CSS, JSON, SVG, common raster images, WOFF2, WAV, MP3, M4A and OGG. Android WebView codec support varies.
3. Serve everything from the same page at `/index.html?bare=1` using local references. Keep the address unchanged throughout the run. The host has no network permission. Use in-page controls instead of opening another document. A reload, process change or malformed state invalidates evidence.
4. Expose a synchronous, read-only `window.MTB.snapshot()` returning a plain JSON object. Keep its serialized form within 131,072 JavaScript string units. Read it as `before["local/<slug>"]["app"]` or `after["local/<slug>"]["app"]` in the judge. The app reports domain state. Keep the grading logic in the separate judge.
5. Define the default data on first launch. A reset clears the selected test packages, including WebView storage. For optional [custom initialization](initial.md) with `ctx.seed(fields)`, implement `window.MTB.seed(fields)` to update the underlying records and the UI. Use the plan's `local_digest` in `TARGETS`. The initializer's fields must be readable through `snapshot()`. Parcel Desk uses its own fixed defaults and only implements `snapshot()`.

[The example implementation](../examples/local-web/parcel-desk/site/app.js) stores confirmed pickups locally. An equivalent read contract for a list might be as simple as the following.

```js
window.MTB = {
  snapshot() {
    return {items: JSON.parse(localStorage.getItem('items') || '[]')}
  }
}
```

在 `extensions/local/<名称>/` 下登记清单，`project` 指向同目录的静态网页子目录。明确列出网页所需文件，包含入口 `index.html`。应用在本地 WebView 内运行，不能依赖远程服务。必须实现只读接口 `window.MTB.snapshot()`，同步返回业务状态对象。清空测试包后应恢复可复现的默认数据。只有需要通过 `ctx.seed` 写入数据时才另行提供 `window.MTB.seed`。请实测正确操作、误操作、未操作、重置和复判。

## Combine apps · 组合使用

```sh
python3 -m mtb plan --app mobilegym-plusplus/notes --local-app local/parcel-desk --focus local/parcel-desk
```

Repeat `--local-app` for each selected local application. A locked selection must already list the local IDs under `apps`. Public web requests cannot authorize local projects. Use custom selections and judges only. Existing examples and upstream tasks retain their original inputs.

The generated setup embeds all listed files. Changing the manifest or an asset changes the pin and Android package. Keep the same build cache for repeated runs on one emulator. The CLI can rebuild from the exported pair on another host with the Android tools, even after the source folder has moved. Review the files before sharing any export.

可重复传入 `--local-app`。锁定的选择文件要明确列出所有本地应用 ID。网页请求不能启用私有项目。清单和文件内容决定版本摘要与包名。资产会嵌入初始化脚本，跨机器运行只需导出的脚本及相应构建工具与其他来源输入。分享前请检查授权和私有数据。
