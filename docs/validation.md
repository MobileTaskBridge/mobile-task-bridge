# What we tested · 验证范围

[Home](../README.md) · [中文首页](../README.zh-CN.md) · [Versions](sources.md) · [Build instructions](release.md)

## Overview illustrations · 首页图解

The four interactive previews show [pickup codes, the listening diary, price comparison and debit alerts](../mtb/data/cases.json). Each button selects one saved Android check. The drawings illustrate the two screens, with sample values such as the pickup codes. They do not establish how an agent obtained the information. The file viewer shows excerpts from the [price comparison sources](../examples/cases/prices) and their exported scripts. The public checkout test checks each excerpt against its source.

首页展示了取件码、听歌日记、跨平台比价和行信记账四个案例。每个选项对应一次已记录的 Android 判分。界面和取件码等具体数值用来说明任务，不能据此推断 GUI agent 的操作过程。网页不会启动模拟器。文件预览摘自[跨平台比价任务源码](../examples/cases/prices)和对应的导出脚本，打包前逐项核对。

## Music

The overview shows a recorded Android 13 run of the English `music-handoff` task. A scripted GUI replay read the song title on the Sonora Music screen with OCR, tapped Like and typed the title into DigiWorld Music. The judge separately checked both state changes. A fresh API 33 arm64 emulator ran offline after the host populated an empty cache. The [run summary](music-handoff.json) contains the two script digests, checks, scores and reset differences. It omits screenshots and raw app state.

项目介绍展示的是一次英文版 GUI 脚本回放。脚本从界面识别曲名，点喜欢，再跨应用输入曲名。判分器另行读取两边的状态。这里检验的是应用组合和判分规则。它不能说明某个 GUI Agent 的任务成功率。

| Checkpoint · 阶段 | Only this song newly liked · 只新增该曲目 | Matching new playlist · 新增同名歌单 | Score · 得分 | Offline replay · 离线复判 |
| --- | --- | --- | --- | --- |
| No action · 未操作 | No | No | 0 | Matched |
| Like only · 只点喜欢 | Yes | No | 0 | Matched |
| Both done · 两项完成 | Yes | Yes | 1 | Matched |
| Reset · 重置 | No | No | 0 | Matched |

The score and relevant state returned to baseline. Sonora Music assigned a different `epoch` on reset. The evaluator checks the resulting liked songs and playlists. A correct final title alone cannot prove how the operator learned it.

重置后判分条件恢复，Sonora Music 的会话标识 `epoch` 会变化。如果任务强制要求某一步，需有相应的过程证据。

### Run the demo · 复跑演示

Use a new folder and review the [Android prerequisites](agent-workflow.md#run-on-a-dedicated-emulator) and [source terms](../NOTICE.md). Live runs can download and run upstream code. This example needs the Android SDK, JDK and upstream network access during host preparation. From the project root in terminal A, run the export once and keep the emulator open.

请在项目根目录运行，使用新的输出目录。如果已导出英文版 `music-handoff`，跳过第一行，后续命令中的 `out/music` 换成你的目录。中文版也可手动执行，记录中的脚本摘要对应英文版。先检查[设备条件](running.md#主机准备)，终端 A 在主机联网准备资源，随后启动专用模拟器。

```sh
python3 -m mtb.cases music-handoff --out out/music
python3 out/music/setup.py prepare
python3 -m mtb emulator --compact
```

In terminal B set `ANDROID_SERIAL` to the serial printed by terminal A. Initialize the emulator, like the current track in Sonora Music and note its title. The optional first evaluation should return `fail` with exit code 1. Switch to DigiWorld Music, create exactly one playlist with that title and keep all other playlists. Then save the result and replay it.

在终端 B 把序列号换成终端 A 实际打印的值。初始化后，在 Sonora Music 打开当前曲目、记下歌名并点喜欢。此时判分预期返回 `fail`，退出码为 1。切到 DigiWorld Music 后，手动新建一个同名歌单，不动原有歌单，再保存结果并复判。

```sh
cd out/music
export ANDROID_SERIAL=emulator-5592
python3 setup.py init --offline
# Like the current song, then check this partial result.
python3 evaluator.py --save partial.json
python3 setup.py open digiworld/music
# Create the playlist in the app, then continue.
python3 evaluator.py --save done.json
python3 evaluator.py --replay done.json
```

To start a new attempt on this disposable device only, run `python3 setup.py init --offline --reset`. This clears the selected test apps. Run `python3 evaluator.py --save reset.json` to confirm the expected negative. Stop the temporary emulator with Ctrl+C in terminal A. Device evidence stays local.

**只在专用测试机上重置。** `--reset` 会清除所选测试应用的数据。回到初态直接判分应为 0 分。终端 A 按 Ctrl+C 结束临时模拟器。原始读数和截屏保存在本机。

For the automated replay, use a new, empty MTB emulator at 1080 × 2400 and 480 dpi, the exact English pair and Tesseract with English data. In the full source checkout, run this **instead of** the manual session in terminal B. The script refuses a different pair, display or AVD type. Replace the sample port if needed.

```sh
python3 tools/check_handoff_android.py --serial emulator-5592 --pair out/music \
  --instruction-lang en --output out/music-check --reset
```

## Replay

Keep the matching `setup.py` and `evaluator.py`, the private file saved with `--save` and any `--answer` value. Replay does not need Android access. Some judges also use files on the host.

- **Music demo and MAI-Gym originals.** The official checker and task definitions are pinned but downloaded separately. On a new machine, review the [source terms](../NOTICE.md), then run the first command below with network access and the usual build tools. If you already have a trusted prepared cache, point `MTB_CACHE` to it and skip preparation.
- **Listening diary.** The custom rules used in both trials read only the captured app data. We verified all 16 saved checkpoints with an empty cache, split across two different judges.

For the music demo, run these commands from the export folder with your own saved `done.json`.

```sh
python3 setup.py prepare
python3 evaluator.py --replay done.json
```

With an empty cache, replay of the music demo returned `invalid` and a missing file under `blobs/`. After preparing the resources on the host, the four scores again matched the Android run. Check the cache path and the script pair before treating an invalid result as a task failure.

**换机器复判**时，保留同次导出的两个脚本、`--save` 存下的私有证据和适用的 `--answer` 值。音乐示例和 MAI-Gym 原题依赖主机缓存中的固定题库和官方判分器。如已有可信缓存，指定原 `MTB_CACHE` 即可。否则先按上面第一条命令联网准备资源，再用第二条命令离线复判。空缓存下若提示 `blobs/` 文件缺失，会返回 `invalid`，不能按任务失败计分。准备好缓存后，四次得分均与设备一致。下方听歌日记的两份自定义判分器只读取保存的状态，空缓存下共 16 个检查点均能复判。

## Coding agent trial

We selected two apps in the English catalog, required both versions and copied the resulting prompt into a new Codex session with a clean checkout. We requested the original apps and basic checks only. The agent received the project instructions and test environment constraints. It received no previous conversation, task solution or device recordings.

> I'm keeping a listening diary. In Notes, add exactly one new note titled Now Playing. Its body should contain only the title of the current track in Sonora Music. Keep my old notes and my liked songs unchanged.

The agent locked MAI-Gym Sonora Music and MobileGym++ Notes, recorded the request, wrote a judge and used a disposable offline Android 13 emulator. Host preparation and device access needed sandbox approvals. The agent chose its own implementation and operated the emulator without human guidance.

| Device checkpoint · 设备检查点 | Score · 得分 | Replay · 复判 |
| --- | --- | --- |
| No action · 未操作 | 0 | Matched |
| Artist in place of the title · 将歌手名写成正文 | 0 | Matched |
| After reset, save the correct note · 重置后保存正确笔记 | 1 | Matched |
| Add a second matching note · 再加一份相同笔记 | 0 | Matched |

The reset restored the five original notes, three likes and starting track. Rebuilding the archived export produced both scripts byte for byte. The judge checked the old notes and likes, but this run did not deliberately change either in isolation. It graded the saved result. It cannot prove how the track title was learned.

在目录里选定两款应用后，直接把网页生成的提示词交给没有前序会话的 Coding Agent。它自行编写判分器，在专用模拟器上通过上述四个检查点，归档重建得到相同的两个文件。主机下载和设备访问经过运行环境授权，未人工代写或操作界面。重置前后五条原笔记、三首喜欢的歌曲和初始曲目一致。没有分别改动旧笔记或喜欢列表来验证这两个保护条件。本次只做基础验收。

One earlier rehearsal had project background and sampled a title before autosave finished. The fresh session used Save, returned to the list and waited before each reading. See [when to take the final reading](agent-workflow.md#when-to-take-the-final-reading). These observations describe one synthetic task. We did not run an independent evaluator review or measure a general success rate.

先前一次带项目背景的试跑曾在自动保存完成前读到旧标题。本轮采用相同的保存和读取步骤来检查正反例。参见[判分时机](authoring.md#先确定保存时机)。这是一个手工设计的任务，未做独立判分器审查，不能据此估计任意任务的成功率。

## Examples

The [34 cases](../examples/README.md#cases) include scripted Android runs, tasks built in fresh Coding Agent sessions and follow-up checks after repairs. The case count does not measure independent agent success. Android results come from device actions. Offline variants change saved evidence to probe a rule. A wrong action should fail. Missing or contradictory evidence can produce an invalid result.

[34 个实测案例](../examples/README.md#cases)包括用脚本操作 Android 的测试、Coding Agent 在新会话中独立构建的任务，以及修复后的复测。不能用案例数量计算 Coding Agent 独立完成任务的成功率。Android 实测记录了设备上的操作结果，离线变体则通过修改保存的证据来检验判分规则。做错了应判为未通过，证据缺失或矛盾时可能判为无效。

### Script versions · 脚本版本

All 27 downloadable cases have device checks or offline replay of saved evidence for their published script pairs. Seven other cases have reports only. The figures below describe evaluations of scripted actions, not a GUI agent success rate.

We retested the 12 featured configurations below on two dedicated offline Android 13 emulators. The [retest record](../mtb/data/case-rechecks.json) binds each run to the exact pair and individual file hashes. All 60 device checkpoints matched offline replay, including a second replay with a separate export. The evaluator accepted 13 successful states and rejected 47 negative controls, including partial completion, inaction and resets. In a separate test of 10 edited evidence copies, 8 returned a failing grade and 2 reported invalid evidence or starting conditions. No device snapshots are distributed.

27 个可下载案例都用当前版本的脚本做过设备测试或离线复判。另有 7 个案例只提供报告。下表列出的 12 个默认配置在两台专用的离线 Android 13 模拟器上重新做了测试。[复测记录](../mtb/data/case-rechecks.json)包含每道题的脚本摘要和各项判分结果。

60 个设备检查点中，13 次操作符合要求，47 次未操作、部分完成、操作错误或重置后未完成。每个检查点都用原脚本和另行导出的同版脚本各复判一次，结果均与设备一致。另在证据副本上构造了 10 个离线变体，8 个判负，2 个因证据或初态无效而无法计分。这些数量用于核对判分规则，不能用来计算 GUI Agent 的成功率。

| Configuration · 配置 | Retested on Android · 已在设备复测 |
| --- | --- |
| Templates with default values · 模板默认参数 | `music-mirror`, `bill-search`, `add-ball`, `create-playlist`, `like-current` |
| Featured fixed setups · 案例展示的固定组合 | `pickup-one` (`pickup-note/plus-one`), `refund`, `playlist`, `theme`, `email`, `expense`, `reorder` |

`brief`, `prices` and `song` also changed after earlier runs. Their published versions passed fresh Android checks and replay. For `diary`, `receipt` and `sms` we replayed archived evidence. A [case lock](../mtb/data/case-lock.json) identifies the two scripts delivered together. It cannot verify device behavior.

`brief`、`prices` 和 `song` 的脚本也曾更新，发布的版本已经重新通过 Android 实测和离线复判。`diary`、`receipt` 和 `sms` 使用保存的设备记录做了离线复判。[案例脚本摘要](../mtb/data/case-lock.json)用来核对交付的两个文件，不能代替上机验证。

The [11 fixed case tasks](../examples/README.md) cover 23 combinations. The seven adapter examples cover MobileWorld Mail and Taodian plus [five GMA apps with local Docker services](gma.md). The [sample lock](../mtb/data/sample-lock.json) binds each combination to its inputs. Changes to parameters, app versions, starting data or grading rules need their own checks.

[案例中的 11 个固定任务](../examples/README.md)共测试了 23 种组合。另有 7 个单应用示例，覆盖 MobileWorld 的邮件和淘店，以及 [5 个用本地 Docker 运行的 GMA 应用](gma.md)。可在应用目录里打开对应版本的详情下载。[配置摘要](../mtb/data/sample-lock.json)记录各组合的输入。改动参数、应用版本、初始数据或判分规则后，都要重新验证。

### App comparisons · 应用组合对照

| Task | What the comparison established |
| --- | --- |
| [Daily brief](../examples/day-brief/README.md) and [venue calendar](../examples/venue-calendar/README.md) | One MobileGym++ inbox had 45 emails but lacked the required invitation. Replacing that inbox with DigiWorld supplied the missing message. These two tasks share a dependency. |
| [Price watch](../examples/price-watch/README.md) | AppSim supplied the product and MobileGym++ supplied Notes. The result is observable even though the final note alone cannot prove a particular reading path. |
| [Refund note](../examples/refund-note/README.md) | Nine tested pairs include three same-source pairs. A combination across sources can offer variation without being necessary. |
| [Pickup note](../examples/pickup-note/README.md) | Check how many codes are present before grading. An insufficient initial state is invalid evidence. |
| [MAI-Gym](adapters.md#mai-gym-的原题) | Three upstream IDs were directly replayed. For archive-then-undo, final inbox membership is insufficient. Accepted events supply the process evidence. |

历史样例可查[应用验证摘要](../mtb/data/verified.json)。固定样例和可调整模板有重叠。跨来源有时能补齐缺失的数据，有时只提供等价组合。以上结果仅适用于所列条件，不能推断其他组合都不可行。

## Recheck locally · 本地复查

```sh
python3 tools/check_public.py
python3 tools/check_samples.py --report
```

These offline checks verify file references, recorded outcomes and the current script hashes. They do not operate a device. For an independent review of a specific user-built task, use the [review workflow](evaluator-review.md). Treat untested paths, invalid observations and wrong task outcomes separately.
