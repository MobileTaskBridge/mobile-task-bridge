# <img src="mtb/web/logo.svg" width="44" height="44" align="center" alt=""> Mobile Task Bridge

**Describe a task. Get a runnable Android environment and evaluator.**

Your coding agent combines mock apps from different projects and writes the grading rules. Mobile Task Bridge packages them into two Python scripts you can reuse to train or evaluate GUI agents.

[Quick start](#quick-start) · [Live preview](https://mobiletaskbridge.github.io/mobile-task-bridge/) · [Watch demo (2:40)](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/en.mp4) · [Documentation](docs/README.md) · [中文](README.zh-CN.md)

[![Watch a coding agent build a Taobao and JD price comparison task, test it on Android and prepare it for sharing.](site/demo/en.jpg)](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/en.mp4)

## Quick start

### Try an existing task

Export the listening diary with **Python 3.10+**. No model, emulator or extra Python packages needed for this step.

```sh
git clone https://github.com/MobileTaskBridge/mobile-task-bridge.git
cd mobile-task-bridge
python3 -m mtb.cases diary --out out/diary
python3 out/diary/setup.py describe
```

The last command prints the task and selected apps. In `out/diary/`, `setup.py` prepares or resets the emulator and `evaluator.py` scores the result. [Run the task on Android](docs/first-task.md#run-on-android).

### Build your own task

Open the project in your **coding agent** and paste this request or adapt it. Use your existing model configuration. Mobile Task Bridge needs no separate API key.

```text
Read @AGENTS.md and @.agents/skills/mtb-build-task/SKILL.md.
Build an Android task with MAI-Gym Sonora Music and MobileGym++ Notes.
Add one note titled Now Playing. Put only the current song title in the body.
Keep existing notes and liked songs unchanged.
Ask before changing the apps or starting data. Run basic checks and report the results.
```

To choose apps first, run `python3 -m mtb browse`. Android tests need `adb`, a **dedicated emulator** and the [build tools for your apps](docs/first-task.md). Check your setup with `python3 -m mtb doctor`.

## How it works

![The coding agent builds the task. Run setup.py, let the GUI agent operate the apps, then run evaluator.py.](docs/workflow.svg)

The [catalog](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=catalog) covers **305 apps** and **502 versions** from [15 sources](docs/sources.md). **413 versions** have setup scripts available for export.

| Level | What your coding agent can do |
| --- | --- |
| L0 | Select and combine existing apps |
| L1 | [Prepare synthetic data](docs/initial.md) |
| L2 | [Fix a broken interaction](docs/patches.md) |
| L3 | [Add a reusable feature](extensions/README.md) |
| L4 | [Build or integrate a local app](docs/local-web.md) |

Only L0 runs by default. L1–L4 require [permission](docs/review.md). Approve new app designs and changes to the task separately.

## Examples

| Task | What the evaluator checks |
| --- | --- |
| [Listening diary](docs/validation.md#coding-agent-trial) | One correct note scores 1. An artist name or duplicate scores 0. |
| [Taobao vs. JD](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=examples&case=prices) | Compare matching phones after coupons, without placing an order. |
| [Debit alerts](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=examples&case=sms) | Record each transaction once, even if the bank rewords an alert. |

[All 34 cases](examples/README.md#cases) · [Validation results](docs/validation.md) · [Reuse or share a task](docs/community.md)

## Documentation and contributing

[Guides](docs/README.md) · [Contribute](CONTRIBUTING.md) · [Cite](CITATION.cff) · [Release guide](docs/release.md) · [Download v0.1.0](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip)

Review scripts before running or sharing them. Keep device records private. Original project code is [MIT licensed](LICENSE). [Third-party terms](NOTICE.md) apply to upstream apps, content and data.
