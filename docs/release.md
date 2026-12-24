# Mobile Task Bridge v0.1.0

[English README](../README.md) · [中文说明](../README.zh-CN.md) · [Demo / 完整演示](validation.md#music) · [Terms / 使用范围](../NOTICE.md)

The source repository includes tests, CI and device replay helpers. The portable ZIP is for browsing, developing and running tasks with your own Coding Agent. A task export is smaller and contains only `setup.py` and `evaluator.py`. Installing a selected app can still require the network and SDK tools.

源码仓库包含测试、CI 和设备回放工具。便携包可以直接用于浏览目录与开发任务。单个任务导出的两个脚本只服务于该任务，实际初始化仍可能需要访问上游资源和 SDK。

## Portable ZIP · 便携包

[Download v0.1.0 · 下载便携包](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip) · [SHA256SUMS](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/SHA256SUMS) · [Release notes · 发布说明](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/tag/v0.1.0)

Use Python 3.10+ from the extracted directory. You can open that folder in your Coding Agent or start the optional catalog. No pip install is required. The catalog, CLI, examples, adapters and task skill work locally. The ZIP omits the Git history, tests, development tools, private extensions, APKs and caches. Commands under `tools/` require the source checkout. The [Android prerequisites](running.md) and source-specific access conditions still apply to live runs.

在解压目录中用 Python 3.10+ 运行，或直接用自己的 Coding Agent 打开。目录和导出只需标准库。便携包不含 Git 历史、测试与开发工具、私有扩展、APK 或缓存。文档中的 `tools/` 命令需在完整源码目录运行。实际安装及验证仍需 Android 工具、专用测试设备和相应上游资源。

Keep the extracted `.gitignore` when copying the folder into a Git repository. Save drafts, exports and captures under `out/`. Git ignores that directory, local changes under `extensions/` except its README, and device state under `.mtb-runs/`. Check any custom paths and review staged files before sharing. Ignore rules do not protect files Git already tracks.

把解压目录复制到 Git 仓库时，请保留隐藏文件 `.gitignore`。草稿、导出和采集记录请放在 `out/`。Git 默认忽略该目录、`extensions/` 下除说明文件外的本地扩展和 `.mtb-runs/` 中的设备状态。自定义路径需单独核对。忽略规则对已跟踪文件无效，分享前请检查暂存内容。

```sh
# In the directory containing the archive and checksum file
LC_ALL=C shasum -a 256 -c SHA256SUMS
python3 -m zipfile -e mobile-task-bridge-0.1.0.zip .
cd mobile-task-bridge-0.1.0
python3 -m mtb --version
python3 -m mtb batch examples/initial-state/batch.json --allow L1 --out out/demo
python3 out/demo/receipt/setup.py describe
python3 -m mtb browse
```

On Linux, `sha256sum -c SHA256SUMS` also works. Use an empty destination. Only run trusted code. The checksum detects a changed archive when compared with a trusted digest. It does not authenticate a publisher.

For [offline replay](validation.md#replay) of the music demo, keep the prepared MAI-Gym cache. On a new host, run `python3 setup.py prepare` in the task folder before disconnecting. 音乐示例需保留主机缓存。换机器后先准备对应版本的上游判分器和题库。

## Build from a full checkout · 从完整仓库构建

```sh
python3 tools/build_release.py --out out/release
```

Use a clean checkout and an unused output directory. The ZIP contains the files listed in `tools/release-files.txt` plus a `.gitignore` generated from fixed rules in the builder. The builder rejects symbolic links and allows six reviewed binary files with pinned SHA-256 digests, covering two screenshots, two demo covers and two videos. It builds twice with fixed ZIP timestamps, compares bytes, then verifies a fresh extraction in a temporary Python environment without pip. Review every addition to the list and its upstream terms. The smoke test checks the CLI, HTTP catalog, all 27 [downloadable cases](../examples/README.md#cases), samples, the default approval checks, Python initializers, local file additions, offline web apps and portable script entry points. It does not install Android apps. CI does not publish artifacts.

请在干净仓库使用未占用的输出目录。便携包由 `tools/release-files.txt` 中的文件和构建器按固定规则生成的 `.gitignore` 组成。构建器检查路径和类型，只接收已审核的两张项目截图、两张演示封面和两段视频，并逐一核对 SHA-256 摘要。两次构建并逐字节比较，在新建的无 pip 环境中检查解压结果和全部 27 个[可下载案例](../examples/README.md#cases)的脚本。两次构建使用相同运行环境，跨压缩库版本的 ZIP 字节可能不同。构建或 CI 均不会自动发布或在设备上安装应用。

## Static site

The full checkout can generate a read-only, bilingual site. It opens on Overview and includes Examples, App Catalog, Sources and Community. The site reads a static catalog. It cannot access local task history, import files, export scripts or publish contributions. Use `python3 -m mtb browse` for those local workflows.

```sh
python3 tools/build_site.py --out out/site --repository https://github.com/MobileTaskBridge/mobile-task-bridge
python3 -m http.server 8000 --bind 127.0.0.1 --directory out/site
```

Open `http://127.0.0.1:8000/`. Use an unused output directory for every build. GitHub Actions publishes the [live preview](https://mobiletaskbridge.github.io/mobile-task-bridge/) from `main` after the offline and browser checks pass. For your own site, set `--repository` to your GitHub URL. Publish only the generated directory to a static host, never the parent workspace. Relative paths support project subdirectories. HTTPS hosting enables public version links. See [sharing a version](community.md#share-a-registered-version).

在完整源码仓库运行上述命令，打开 `http://127.0.0.1:8000/`。只读站点默认进入项目介绍，可以查应用、看来源、浏览案例和复用社区条目。在本地运行 `python3 -m mtb browse` 才能导出、查看历史或准备投稿。主分支的离线测试和浏览器测试都通过后，GitHub Actions 会部署[在线预览](https://mobiletaskbridge.github.io/mobile-task-bridge/?lang=zh)。自行部署时请把 `--repository` 改为你的仓库地址。每次构建都用新目录，部署时仅上传该目录的内容，切勿直接公开项目工作区或整个 `out/`。

The demo loads only after **Watch demo** is pressed. The English page plays the narrated video and the Chinese page plays a silent version with Chinese captions. Serve MP4 files as `video/mp4` with HTTP byte ranges (206) for seeking. The simple static server above can preview the layout but may ignore ranges. For playback and seeking on your machine, use `python3 -m mtb browse` and open Overview.

点击「观看演示」才会加载视频。英文页面播放英文配音版，中文页面播放中文字幕静音版。静态站点应为 MP4 返回 `video/mp4` 并支持按字节范围读取（206），这样才能拖动进度条。上面的简易服务器适合检查页面布局，可能会忽略分段请求。在本地看视频可以用 `python3 -m mtb browse`，然后打开「项目介绍」。

## Scope and validation · 验证边界

Use the unified `--initializer` CLI for trusted L1 data. Examples cover Calendar, Mail, SMS and Notes on MobileGym++. Check the [source matrix](adapters.md), [grading guide](authoring.md) and [decision process](review.md). The [validation report](validation.md) distinguishes GUI checks from offline replay. Existing exported pairs include their own runtime.

日历、邮件、短信和笔记的初始化逻辑在[示例](../examples/initial-state/README.md)中。四者与其他应用共用[初态函数](initial.md)。详见[实际验证范围](validation.md)。已导出的脚本自带运行时。
