# Contributing · 参与贡献

Start from a full checkout. The portable ZIP contains only the user-facing files. See [development](docs/development.md), [adapters](docs/adapters.md), [task rules](docs/authoring.md) and [source examples](docs/source-examples.md). Please use English or Chinese.

请使用完整仓库进行开发。便携包只包含用户运行所需文件。可使用中文或英文提交问题与改动。用合成用例说明复现步骤，按 [AGENTS.md](AGENTS.md) 核对权限。

Sharing an exported task or reusable component? Follow [Share your task](docs/community.md). Include only the reviewed source folders. Leave registration and verification badges to the maintainers.

分享任务、初态、补丁或独立应用时，请按[社区投稿流程](docs/community.md#中文说明)整理源码。提交前检查改动清单，确保只包含选中的内容和必要依赖。收录版本和验证标签由维护者登记。

1. For a source, identify the primary project and version, license, preview type, setup inputs, reset behavior, observable evidence and limitations. Distinguish independent open-source apps from benchmark-specific builds. Keep missing information explicit.
2. For an example, include a reproducible selection, synthetic starting data where relevant and a deterministic rule. Check no action, partial completion, wrong target, success, reset and replay. Explain what cannot be inferred from final state. Record the device and version for live checks.
3. Keep private device state, accounts, local extensions, caches, APKs, upstream code and screenshots out of submissions. Use a disposable emulator. Only contribute code you can license under the project's [MIT terms](LICENSE). See [NOTICE](NOTICE.md).
4. Add portable tests, update both READMEs when relevant and report which checks you actually ran. Avoid changing historical results to make new tests pass.

新增来源需记录上游页面、固定版本、使用条件、接入方式、可读状态和限制。为新增判分器覆盖未操作、部分完成、错误目标、成功、重置与复判。只用合成数据和专用模拟器。不要提交原始设备证据、账号、私有补丁、缓存、上游代码、图片或 APK。说明实际执行的验证范围，涉及用户流程请同步两份 README。

```sh
python3 -m unittest discover -s tests
python3 -m mtb community check --root community
python3 tools/check_public.py
python3 tools/check_samples.py
python3 tools/build_release.py --out out/release
```

For browser changes run `python3 tools/check_ui.py` with Playwright and Chromium. See [release checks](docs/release.md) for the portable build. If an exported file intentionally changes, keep the earlier checksums as historical evidence and document the new results separately.
