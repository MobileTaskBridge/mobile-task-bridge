# L2 repairs and L3 features · 修复和局部功能

[Local extension manifest](../extensions/README.md) · [Approval scope](review.md) · [Example with device checks](../examples/patch-business/README.md)

Use an L2 patch to restore an existing interaction or an L3 patch to add a reusable feature. Check the user's approval and upstream terms before creating or applying either one. In your local extension directory, `changes.json` accepts both exact replacements and new files. Keep the code independent of the test data, expected answer and evaluator.

先查原版和已有扩展，确认用户授权与上游条件。L2 修复已有行为，L3 新增可复用的功能。两种改动都写入本地扩展目录的 `changes.json`。例如下面的网页操作用独立的 CSS 文件改善可读性，替换一处标签来引入样式。

```json
[
  {"path": "legibility.css", "create": "button:focus-visible { outline: 3px solid teal }"},
  {"path": "index.html", "before": "</head>", "after": "<link rel=\"stylesheet\" href=\"./legibility.css\"></head>"}
]
```

Use `create` for complete UTF-8 text up to 256 KiB. The entire JSON file including escapes is limited to 512 KiB. Use an existing app folder and a new filename, for example `CopyNotes.tsx`. The filename stem starts with an ASCII letter and allows up to 95 more letters, digits, hyphens or underscores. Use a single lowercase extension. Build and manifest names and Windows device names are reserved. New paths cannot overwrite other inputs, even if the only difference is letter case. Use `before` and `after` only on existing, pinned app files. Each replacement must have one match at the time it runs.

| Source | Location of new files | Suffix |
| --- | --- | --- |
| MAI-Gym | Next to the app's index.html | js, css, json, html |
| ScaleWoB | Alongside a file in the selected page inventory | js, css, json, html |
| MobileGym, MobileGym++, FoldMobileGym | Alongside files in the selected app's own source inventory | js, ts, jsx, tsx, css, json |
| PhoneWorld | Alongside a selected app's listed files under app/src/main | kt, xml, json, html, css, js |

新增文件放在相应实现已收录文件的同一目录，不能覆盖已有文件、创建新目录、修改宿主、引入依赖包或修补预编译 APK。文件内容通过 `create` 提供，按 UTF-8 计算最多 256 KiB，整个 `changes.json` 最多 512 KiB。新增文件通常还要用原页面的唯一片段替换来引入，需实际构建核对。扩展会随应用执行代码，使用可信文件，并核对导出内容。

Run `python3 -m mtb extensions` to get the reviewed ID and digest. Use the pinned `--extension ID@SHA256` for both `plan` and `export`. Each exported pair includes the changes and checks their digests when applying them to the temporary build. Review app versions and extension dependencies again if a digest changes. Test a second object, a negative case and reset. Record the result separately from the original implementation.

用 `python3 -m mtb extensions` 查实际版本，把同一个 `--extension ID@SHA256` 传给 `plan` 和 `export`。导出脚本内嵌修改，不依赖本地扩展目录。重新使用时核对原版、修改内容和依赖。测试不同对象、错误输入及重置，区分原版证据和扩展版证据。
