# Your first task

[Documentation](README.md) · [中文说明](#中文说明)

Use this guide with the [quick start](../README.md#quick-start). Your coding agent builds and checks the task. Later, the GUI agent you want to evaluate operates the emulator.

## Install the tools

The pickup example uses two web apps packaged for Android. The following setup also covers the listening diary. Other sources have [different requirements](agent-workflow.md#run-on-a-dedicated-emulator), including [Docker for GMA](gma.md).

1. Install Git, Python 3.10+, a JDK with `javac` and `keytool`, and Node.js with npm. We tested JDK 21 and Node 24. Make the tools available to the shell used by your coding agent.
2. Open **Android Studio → SDK Manager**. Note the Android SDK Location. Under **SDK Platforms**, install Android SDK Platform 36 for compilation and the Google APIs system image for Android 13 (API 33) for the emulator. Choose `arm64-v8a` on Apple Silicon or `x86_64` on Intel/AMD.
3. Under **SDK Tools**, enable **Show Package Details** to select Build-Tools 36.0.0, then install Platform-Tools and Android Emulator. You can also install [these packages with sdkmanager](running.md#主机准备).
4. Point `ANDROID_HOME` to the directory shown in SDK Manager. For a POSIX shell, replace the example path below. On Windows, set the same environment variable and add the two corresponding directories to Path.

```sh
export ANDROID_HOME="/path/to/your/Android/sdk"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
python3 -m mtb doctor
```

Run `doctor` from the repository root. Check `binaries` for missing tools, `sdk_platforms` for `android-36`, `sdk_build_tools` for `36.0.0` and `emulator_images` for the matching API 33 image. The command inspects the host. It does not start a device or confirm access to upstream files.

## Build with your coding agent

Open this checkout in a coding agent with permission to edit files and run commands. Paste the [pickup request](../README.md#3-build-your-own-task). It asks the agent to select the apps. In our test, the original MobileGym++ inbox in Cainiao had only one pending parcel. ScaleWoB Cainiao had twelve, so we kept MobileGym++ Notes and changed only Cainiao. Actual app availability and starting data must be checked each time.

- If an app or its data needs changes, review the gap, scope and alternatives in the conversation. You can also decline. Changing the task requires separate approval.
- Expect the paths to the paired scripts, instructions and an account of success, wrong or partial results, inaction, reset and replay. If a build or access prerequisite is missing, an export alone does not confirm device validation.
- **Optional version selection.** Run `python3 -m mtb browse`. Add versions in **App Catalog**, choose **Build with an agent**, mark versions as required or suggested, then set permissions and review preferences. Choose **Generate prompt → Copy prompt** and continue in your coding agent. **App setup** exports only `setup.py`.

<details>
<summary>Example prompt settings with two music apps</summary>

![Required app versions, permissions and review choices](images/agent-prompt-en.png)

</details>

## Run on Android

Use a dedicated emulator and synthetic data. Run `python3 -m mtb emulator` from the repository root in terminal A. Keep it running and note the serial on the `Ready` line. In terminal B, enter the export folder reported by the agent. Keep both scripts together. Replace `SERIAL` with that serial in every command.

```sh
python3 setup.py describe
python3 setup.py prepare
python3 setup.py init --serial SERIAL --offline
```

The first build normally needs internet access on the host. `--offline` uses prepared files on the host. If a ScaleWoB page cannot be fetched, check [resource access](agent-workflow.md#run-on-a-dedicated-emulator) before grading.

Give the GUI agent the task instruction, or try the task manually. For the pickup task, save exactly one new `Pickup` note with the two codes in order. Return to the notes list and allow the change to persist. Then grade the result.

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
```

A correct result should score **1**, reversed codes **0**. An `invalid` result needs investigation. For a new attempt on this dedicated device only, `python3 setup.py init --serial SERIAL --offline --reset` clears the selected test apps and restores the start. Use a new evidence filename for each attempt. Stop the emulator with Ctrl+C in terminal A.

## Reuse and inspect

- **Examples** offers [34 reports](validation.md#examples), including 27 downloadable tasks. To inspect a published listening diary without a model or emulator, run `python3 -m mtb.cases diary --out out/diary` and `python3 out/diary/setup.py describe`. [Recorded checks](validation.md#coding-agent-trial)
- **My Tasks** starts empty and tracks local attempts. The [history archive](review.md) stores script versions and build inputs. Keep it, the initialization baseline in `.mtb-runs/` and saved evidence private.
- **Community** provides [task and source ZIPs](community.md). Source packages include editable inputs and dependent components. [Independent review](evaluator-review.md) is optional.

## 中文说明

[文档目录](README.md#中文文档) · [English](#your-first-task)

配合[快速开始](../README.zh-CN.md#快速开始)使用这份指南。coding agent 负责构建任务、验证判分规则。评测时，由你要测试的 GUI Agent 操作模拟器。

### 安装工具

取件码任务需要将两款网页应用打包到 Android。以下配置也能用于听歌日记。其他来源请查看[各类应用的依赖](running.md#主机准备)，例如 [GMA 的 Docker 后端](gma.md)。

1. 安装 Git、Python 3.10 或更高版本、带 `javac` 和 `keytool` 的 JDK、Node.js 和 npm。实测使用 JDK 21 和 Node.js 24。确认 coding agent 的终端也能找到这些工具。
2. 在 **Android Studio → SDK Manager** 记下 Android SDK Location。在 **SDK Platforms** 中安装编译用的 Android SDK Platform 36 和模拟器用的 Android 13（API 33）Google APIs 系统镜像。Apple Silicon 选 `arm64-v8a`，Intel 或 AMD 选 `x86_64`。
3. 在 **SDK Tools** 勾选 **Show Package Details**，选择 Build-Tools 36.0.0，并安装 Platform-Tools 和 Android Emulator。也可以[用 sdkmanager 安装](running.md#主机准备)。
4. 把 `ANDROID_HOME` 指向上面记下的 SDK 目录。在 macOS 或 Linux 中，将下方示例路径换成实际路径。Windows 用户请设置同名环境变量，并把对应的两个目录加入 Path。

```sh
export ANDROID_HOME="/path/to/your/Android/sdk"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
python3 -m mtb doctor
```

在项目根目录运行 `doctor`。检查 `binaries` 中是否缺少工具，`sdk_platforms` 中是否有 `android-36`，`sdk_build_tools` 中是否有 `36.0.0`，`emulator_images` 中是否有匹配的 API 33 镜像。这条命令只检查主机，不会启动模拟器或验证上游文件是否可下载。

### 用 coding agent 构建任务

用可以读写文件、运行命令的 coding agent 打开仓库，粘贴[取件码任务](../README.zh-CN.md#3-构建自己的任务)。让它自行选版。我们实测时，MobileGym++ 的菜鸟只有一个待取包裹，ScaleWoB 的菜鸟有十二个。只换菜鸟，就能继续使用 MobileGym++ 的笔记。每次构建仍需核对资源和初始数据。

- 需要修改数据或应用时，在对话中了解具体缺口、改动范围和备选方案，再决定是否继续。改题需要单独同意。
- 交付时应拿到两个脚本的位置、运行方法，以及正确操作、误操作或部分完成、未操作、重置和复判的结果。若构建依赖或访问条件不满足，仅导出脚本不能证明上机验收通过。
- **也可以自己选版。** 运行 `python3 -m mtb browse --lang zh`，在「应用目录」添加版本，点「用 Agent 构建任务」。设定必须使用或仅供参考的版本、修改权限和审查偏好，生成并复制提示词，回到 coding agent 对话继续。「应用初始化」只导出 `setup.py`。

<details>
<summary>查看选中两款音乐应用后的提示词设置</summary>

![指定应用版本、允许的环境改动和审查方式](images/agent-prompt-zh.png)

</details>

### 在模拟器上试跑

请使用专用测试模拟器和合成数据。在终端 A 的项目根目录运行 `python3 -m mtb emulator`，记下 `Ready` 一行的设备序列号，保持终端开启。在终端 B 进入 coding agent 给出的导出目录，将两份脚本放在一起。将命令中的 `SERIAL` 替换为刚才的设备序列号。

```sh
python3 setup.py describe
python3 setup.py prepare
python3 setup.py init --serial SERIAL --offline
```

首次构建通常需要主机联网。`--offline` 让主机使用提前准备好的文件。如果无法下载 ScaleWoB 网页，请先[检查资源获取条件](adapters.md#scalewob-独立网页)。

将原始任务交给 GUI Agent，或者手动试做。以取件码任务为例，只新建一条标题为 `Pickup` 的笔记，按顺序填入两个取件码。保存后退回列表，等内容写入完成，再执行判分。

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
```

写对两个码应得 **1 分**，顺序写反应得 **0 分**。出现 `invalid` 时请检查初态和判分证据。要在专用设备上重试，执行 `python3 setup.py init --serial SERIAL --offline --reset` 清除所选测试应用的数据并恢复初态。每次请换一个文件名保存证据。结束后在终端 A 按 Ctrl+C 关闭模拟器。

### 查看与复用

- 「实测案例」中有 [34 份报告](validation.md#examples)，其中 27 个可以下载任务。只想查看现成脚本，可以运行 `python3 -m mtb.cases diary --out out/diary` 和 `python3 out/diary/setup.py describe`，无需模型或模拟器。[听歌日记实测](validation.md#coding-agent-trial)
- 「我的任务」首次打开时为空，记录本地构建尝试。[历史归档](review.md)保存脚本版本和构建输入。归档、`.mtb-runs/` 中的初态基线和判分证据应保留在本地。
- 「社区」提供[任务包与源码包](community.md#中文说明)。源码包包含可编辑的构建输入和依赖的组件。需要时还可以安排[独立审查](evaluator-review.md)。
