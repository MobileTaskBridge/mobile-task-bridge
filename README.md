# <img src="mtb/web/logo.svg" width="44" height="44" align="center" alt=""> Mobile Task Bridge

**Describe a task. Get a runnable Android environment and evaluator.**

**[Live preview](https://mobiletaskbridge.github.io/mobile-task-bridge/)** · [Download v0.1.0 ZIP](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip) · [SHA-256 checksums](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/SHA256SUMS)

[中文](README.zh-CN.md) · [Watch demo](site/demo/en.mp4) · [Requirements](#requirements) · [Quick start](#quick-start) · [Examples](examples/README.md#cases) · [Sources](docs/sources.md) · [Community](docs/community.md) · [v0.1.0](docs/release.md)

Describe a task for GUI agent training or evaluation. Your **Coding Agent** combines mock apps from different projects, adapts them as needed and tests its grading rule. Mobile Task Bridge packages the result as `setup.py` and `evaluator.py`.

[![Watch the 2 min 40 sec demo with English narration. Build a price comparison task, test it on Android, and share it with the community.](site/demo/en.jpg)](site/demo/en.mp4)

### Another example · Listening diary

> I'm keeping a listening diary. In Notes, add exactly one new note titled Now Playing. Its body should contain only the title of the current track in Sonora Music. Keep my old notes and my liked songs unchanged.

We gave [a fresh Codex session](docs/validation.md#coding-agent-trial) this request and two app versions. The resulting evaluator scored the correct note **1**, the artist’s name **0** and a duplicate **0**.

![Your Coding Agent builds the task. Run setup.py, let the GUI agent operate the Android apps, then run evaluator.py to score the result.](docs/workflow.svg)

## Requirements

| What you want to do | What you need |
| --- | --- |
| Browse apps or export an example | **Python 3.10+** with the standard library. The local interface also needs a browser. You can try this without a model or emulator. |
| Build a task from a description | A **Coding Agent** such as Codex or Claude Code that can edit the project and run commands. Keep your existing model configuration. Mobile Task Bridge needs no separate API key. |
| Run or validate a task on Android | **`adb`** from Android SDK Platform-Tools and a **dedicated emulator**. Use an existing virtual device or install Android Emulator and an Android 13 (API 33) Google APIs system image for the built-in launcher. |
| Evaluate a GUI agent | Bring the **GUI agent** you want to test. To check the task and grading rules yourself, you can also operate the emulator manually. |

Preparing apps for the first time usually requires internet access. Build tools depend on the apps. The listening diary uses Android SDK Platform 36, Build-Tools 36.0.0, a JDK, Node.js and npm. We tested with JDK 21 and Node.js 24. The SDK used to build an app can differ from the Android version running on the emulator.

Run `python3 -m mtb doctor` from the project root to check installed tools and system images. See the [Android setup guide](docs/agent-workflow.md#run-on-a-dedicated-emulator) for details.

## How it works

### 1. Combine apps across projects

The [app catalog](#explore-the-catalog) groups **502 versions** under **305 app names**. The [15 sources](docs/sources.md) include 14 external projects and platforms plus Mobile Task Bridge’s own apps. **413 versions** have setup plans. The remaining 89 are listed for reference. The diary combines MAI-Gym’s Sonora Music and MobileGym++ Notes on one emulator. You can also export the app setup alone.

[MobileWorld Mail](examples/mobileworld-mail/README.md) and [Taodian](docs/taodian.md) run without the full MobileWorld image. You can also choose any of [five GMA apps](docs/gma.md) individually. Each runs its own backend in local Docker. For example, the [Meituan](docs/meituan.md) evaluator checks the demo account’s cart directly in MongoDB.

### 2. Fit the environment to the request

Your Coding Agent checks the UI, starting data and grading evidence. It explains any gaps, the work involved and alternatives. One task can involve multiple levels.

| Level | What the Coding Agent does | Example |
| --- | --- | --- |
| L0 | Select and combine existing apps | Pair a music player with a notes app. |
| L1 | [Prepare synthetic data](docs/initial.md) | Give two music services the same recording and several covers. |
| L2 | [Repair an existing interaction](docs/patches.md) | Make an unreadable Taobao button label visible. |
| L3 | [Add a reusable feature](extensions/README.md) | Enable bulk removal of tracks from a playlist. |
| L4 | [Integrate a local app](docs/local-web.md) | Find [SMS Tables](examples/cases/sms/registry/local/sms-tables/site) in the catalog as `mtb/sms-tables`. Set a rule to log simulated debit alerts in a table. |

L0 runs automatically. L1–L4 need [your permission](docs/review.md), which you can give up front. Approve new app designs and changes to the task separately.

### 3. Validate the task and reuse it

1. Run `setup.py` to install pinned versions, initialize the apps and save the starting state. Reuse it to reset the task.
2. Let the **GUI agent under test** operate the apps on a dedicated emulator.
3. Run `evaluator.py` to score the result and save evidence for replay.

Before delivery, your Coding Agent checks success, inaction, a plausible mistake, reset and replay. Required steps may need evidence beyond the final state. You can request an [independent review](docs/evaluator-review.md) of the grader using saved evidence.

## Examples

| Request | What the case tests |
| --- | --- |
| [Keep a listening diary](docs/validation.md#coding-agent-trial) | Does the note contain only the title, with no duplicates? |
| [Favorite the same recording on another service](examples/custom-initializer/README.md) | Does the selected track match the original artist and recording? |
| [Compare prices on Taobao and JD](examples/README.md#cases) | Did it match phone variants, apply coupons and stop before ordering? |

[Explore all cases](examples/README.md#cases) · [What we verified](docs/validation.md)

## Reuse or share a task

Open **Community** in `python3 -m mtb browse`. Download a complete task, adapt it with your coding agent or take just the part you need. For example, you can reuse the Taobao button fix without adding the phone listings from the price comparison.

In **My Tasks**, choose a specific export and select **Share** to prepare a local draft with your coding agent. Review the files and distribution rights before submitting a pull request. [Sharing guide and CLI](docs/community.md)

## Quick start

Explore the [online catalog](https://mobiletaskbridge.github.io/mobile-task-bridge/) in your browser. To export scripts or build a task, extract the [portable ZIP](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip) or clone the repository.

```sh
git clone https://github.com/MobileTaskBridge/mobile-task-bridge.git
cd mobile-task-bridge
```

### Build your first task

Open the project folder in your Coding Agent and paste the request below, or replace the goal with your own. The web interface is optional.

> Read @AGENTS.md and @.agents/skills/mtb-build-task/SKILL.md. Build an Android task using MAI-Gym Sonora Music and MobileGym++ Notes. Add exactly one note titled Now Playing, with only the current song title in its body. Preserve existing notes and liked songs. Ask before modifying the apps or their data. Run basic checks only and report what you verified.

### Explore the catalog

```sh
python3 -m mtb browse
```

Add app versions and choose **Build with an agent**. Suggest or require versions, then set permissions and review preferences. Choose **Generate prompt → Copy prompt** and continue in your Coding Agent.

<details>
<summary>See the prompt builder with two music apps selected</summary>

![Two required app versions, environment permissions and evaluator review options](docs/images/agent-prompt-en.png)

</details>

**App setup** exports only `setup.py`. **Examples** shows how tasks were built. **My Tasks** starts empty and tracks your local attempts and versions.

### Inspect the listening diary

Export the tested task from the opening example. You can inspect both scripts without an emulator.

```sh
python3 -m mtb.cases diary --out out/diary
python3 out/diary/setup.py describe
```

Keep the two scripts together. In **Examples**, 27 of the [34 cases](examples/README.md#cases) offer script previews and a ZIP for the featured setup. The other 7 have reports only. Some cards offer **Configure task** to choose another setup or edit a template, or **View setup** to inspect a fixed configuration.

All 27 downloadable cases have [device checks or offline replay](docs/validation.md#examples) for the published script pair. For a walkthrough with the published scripts, try the [playlist task](docs/validation.md#music).

## Guides and contributing

[Build a read-only site](docs/release.md#static-site) · [Changelog](CHANGELOG.md) · [Cite Mobile Task Bridge](CITATION.cff)

[Agent guide](docs/agent-workflow.md) · [Examples by source](docs/source-examples.md) · [Writing a judge](docs/authoring.md) · [Contributing](CONTRIBUTING.md)

Use synthetic data and keep history and device captures private. Review scripts before running or sharing them. They can contain your task, rules, patches and data.

The [MIT License](LICENSE) applies to original project code the contributors may license. Third-party apps, content, screenshots and data have their own [terms and restrictions](NOTICE.md).
