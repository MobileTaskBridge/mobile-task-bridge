# Your first task

[Documentation](README.md) · [中文说明](#中文说明)

In the **listening diary**, the GUI agent reads the current track in MAI-Gym Sonora Music and saves its title in MobileGym++ Notes. You can inspect this task locally, run it on Android, or use the same apps to build your own.

## Inspect the scripts

Start at the root of a clone or an extracted [portable ZIP](../README.md#documentation-and-contributing). Python 3.10+ is enough for this step. If you already exported the diary in the quick start, skip to the last command.

```sh
python3 -m mtb.cases diary --out out/diary
python3 out/diary/setup.py describe
```

Look for `maigym/sonora_music` and `mobilegym-plusplus/notes` in the output. Exporting the example writes a matched pair of scripts. Keep the two files together.

- `setup.py` prepares the pinned apps and saves a baseline for grading when you initialize the emulator.
- `evaluator.py` compares the final state to that baseline. The [grading function](../examples/cases/diary/judge.py) checks the new note, existing notes and liked songs.

## Run on Android

Use a **dedicated test emulator** and synthetic data. This example needs Android SDK Platform-Tools (`adb`), SDK Platform 36, Build-Tools 36.0.0, a JDK, Node.js and npm. We tested with JDK 21 and Node.js 24. The built-in launcher uses Android Emulator and an Android 13 Google APIs image. [Environment setup](agent-workflow.md#run-on-a-dedicated-emulator)

1. Set `ANDROID_HOME` to the SDK directory. In terminal A, check the tools, fetch and build the apps, then start the emulator. First-time preparation needs internet access. Leave this terminal open.

```sh
python3 -m mtb doctor
python3 out/diary/setup.py prepare
python3 -m mtb emulator
```

2. In terminal B, start at the project root. Replace `SERIAL` with the device ID printed in terminal A. The `--offline` option uses the host cache prepared above.

```sh
cd out/diary
python3 setup.py init --serial SERIAL --offline
```

3. Have your GUI agent perform the task, or try it manually. Read the current song in Sonora Music. In Notes, create exactly one note titled `Now Playing`. Write only the song title in its body. Save, return to the list and wait for the change to persist. Leave old notes and likes untouched.
4. In terminal B, score the result and repeat the check on the saved evidence.

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
```

A correct note should score **1**. Add a second identical note and evaluate again with a different filename. The duplicate should score **0**. Missing evidence can produce `invalid`. See the [recorded checks](validation.md#coding-agent-trial) and [replay requirements](validation.md#replay).

To retry, `python3 setup.py init --serial SERIAL --offline --reset` clears the selected test apps and restores the start. Stop the temporary emulator with Ctrl+C in terminal A. Keep saved evidence private.

## Choose apps for a new task

You can start [directly in your coding agent](../README.md#build-your-own-task). If you prefer to pick versions yourself, run `python3 -m mtb browse` from the project root.

1. In **App Catalog**, add the versions you want. **App setup** exports only `setup.py`.
2. Choose **Build with an agent**. Mark versions as suggested or required. Set permissions for changes and choose whether to request an [independent review](evaluator-review.md).
3. Choose **Generate prompt → Copy prompt**. Paste it into your coding agent with the project open. Discuss any missing capabilities there.

<details>
<summary>Example prompt settings with two music apps</summary>

![Two required app versions, environment permissions and review choices](images/agent-prompt-en.png)

</details>

**Examples** includes [34 case reports](validation.md#examples). You can inspect and export the two scripts for 27 of them. The other seven have reports only. **My Tasks** starts empty and shows local attempts and exports. Open **Community** to [reuse or share a task](community.md).

## 中文说明

[文档目录](README.md#中文文档) · [English](#your-first-task)

「听歌日记」要求 GUI Agent 先查看 MAI-Gym 的 Sonora Music 正在播放哪首歌，再把歌名记到 MobileGym++ 的笔记应用里。你可以先查看脚本，再上机试跑，也可以用这两个应用构建自己的任务。

### 查看脚本

克隆仓库或解压[便携包](../README.zh-CN.md#文档与贡献)，进入项目根目录。这一步只需要 Python 3.10 或更高版本。如果已经按「快速开始」导出过这道题，直接运行最后一条命令即可。

```sh
python3 -m mtb.cases diary --out out/diary
python3 out/diary/setup.py describe
```

在输出中查找 `maigym/sonora_music` 和 `mobilegym-plusplus/notes`，确认任务选用了这两个应用。请将同一次导出的两份脚本放在一起。

- `setup.py` 准备指定版本的应用，初始化模拟器时保存初始状态。
- `evaluator.py` 对照初始状态和操作结果[判分](../examples/cases/diary/judge.py)，检查新增笔记、原有笔记和喜欢的歌曲。

### 在模拟器上试跑

请使用**专用测试模拟器**和合成数据。这道题需要 Android SDK Platform-Tools（含 `adb`）、SDK Platform 36、Build-Tools 36.0.0、JDK、Node.js 和 npm。我们用的是 JDK 21 和 Node.js 24。项目自带的启动命令还需要 Android Emulator 和 Android 13 Google APIs 系统镜像。详见[工具配置](running.md#主机准备)。

1. 将 `ANDROID_HOME` 指向 SDK 目录。在终端 A 检查依赖、联网准备应用，再启动模拟器。保持该终端运行。

```sh
python3 -m mtb doctor
python3 out/diary/setup.py prepare
python3 -m mtb emulator
```

2. 新开终端 B，从项目根目录进入导出目录。将 `SERIAL` 换成终端 A 显示的设备序列号。`--offline` 表示使用上一步准备好的主机缓存。

```sh
cd out/diary
python3 setup.py init --serial SERIAL --offline
```

3. 让 GUI Agent 操作模拟器，也可以自己试做。查看 Sonora Music 当前播放的歌曲，新建一条标题为 `Now Playing` 的笔记，正文只写歌名。保存后返回列表，等到内容写入完成。保留原有笔记和喜欢的歌曲。
4. 回到终端 B，运行评估器，再用保存的记录离线复判。

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
```

正确完成应得 **1 分**。再添加一条相同笔记，换个文件名保存判分结果，这次应得 **0 分**。如果返回 `invalid`，先检查判分证据是否齐全。参见[实测结果](validation.md#coding-agent-trial)和[复判要求](validation.md#replay)。

想重试时，`python3 setup.py init --serial SERIAL --offline --reset` 会清除所选测试应用的数据并恢复初态。完成后在终端 A 按 Ctrl+C 关闭临时模拟器。请妥善保管本地判分记录。

### 为新任务选择应用

你可以[直接在 coding agent 里描述任务](../README.zh-CN.md#构建自己的任务)。如果想自己选版本，在项目根目录运行 `python3 -m mtb browse --lang zh`。

1. 在「应用目录」添加想用的版本。「应用初始化」只能导出 `setup.py`。
2. 点「用 Agent 构建任务」，指定哪些版本必须使用、哪些仅供参考，再选择允许的改动范围和是否需要[独立审查](evaluator-review.md)。
3. 生成并复制提示词。用 coding agent 打开项目，粘贴提示词，后续直接在对话里讨论。

<details>
<summary>查看选中两款音乐应用后的提示词设置</summary>

![指定应用版本、允许的环境改动和审查方式](images/agent-prompt-zh.png)

</details>

「实测案例」中的 [34 个案例](validation.md#examples)有 27 个可以查看和导出两份脚本，另外 7 个只提供报告。「我的任务」记录本地的构建尝试和导出版本，首次打开时为空。想[复用或分享任务](community.md#中文说明)，可以去「社区」看看。
