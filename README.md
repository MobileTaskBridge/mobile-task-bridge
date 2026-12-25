# <img src="mtb/web/logo.svg" width="44" height="44" align="center" alt=""> Mobile Task Bridge

**Build Android environments and evaluators from natural language tasks.**

Mobile Task Bridge brings together mock apps from GUI agent research projects including **ScaleWoB, MobileGym++, MAI-Gym and GMA**, alongside open-source Android apps. Compare implementations of the same app and install apps from multiple sources on one emulator.

Describe a task to your coding agent. It selects apps, adapts them with your approval and tests the grading rules. You get a repeatable Android task for training or evaluating GUI agents.

[15 sources](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=sources) · [305 apps · 502 versions · 413 exportable](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=catalog)

[Quick start](#quick-start) · [Live preview](https://mobiletaskbridge.github.io/mobile-task-bridge/) · [Watch demo (2:40)](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/en.mp4) · [Documentation](docs/README.md) · [中文](README.zh-CN.md)

## Quick start

### 1. Prepare your tools

For the pickup task below, use a **dedicated test emulator** and synthetic data.

| Tool | What to install |
| --- | --- |
| Coding agent | A tool that can edit files and run commands, such as Codex or Claude Code. Use your existing model configuration. No separate API key is needed. |
| Host | Git, Python 3.10+ and internet access for the first build. |
| Android Studio | Recommended for SDK Manager. Install Platform-Tools (`adb`), Android Emulator and the Android 13 (API 33) Google APIs image for your CPU. Set `ANDROID_HOME` to the SDK directory. |
| App builds | SDK Platform 36, Build-Tools 36.0.0 and a JDK with `javac` and `keytool`. MobileGym++ also needs Node.js and npm. We tested with JDK 21 and Node.js 24. |

You can also use the Android command-line tools. Other sources may have extra requirements, such as Docker for GMA. [Installation and troubleshooting](docs/first-task.md#install-the-tools)

### 2. Clone and check your environment

```sh
git clone https://github.com/MobileTaskBridge/mobile-task-bridge.git
cd mobile-task-bridge
python3 -m mtb doctor
```

### 3. Build your own task

Open the project in your coding agent and paste the following. Replace the request with your own when ready.

```text
Read @AGENTS.md and @.agents/skills/mtb-build-task/SKILL.md.
Build and validate an Android task for this request:

"Save the first two pending pickup codes from Cainiao in a new note titled Pickup.
Keep the codes in screen order, separated by one space. Leave parcels and old notes intact."

Select compatible app versions. Ask before changing data, apps or the request.
Run standard validation on a dedicated emulator. Report the checks, any gaps
and the location of setup.py and evaluator.py.
```

Prefer to choose versions yourself? Run `python3 -m mtb browse` and use **Build with an agent** to generate a prompt.

### 4. Run and evaluate

For a fresh run, start `python3 -m mtb emulator` from the project root. Leave it running. In another terminal, open the exported task folder and replace `SERIAL` with the device ID.

```sh
python3 setup.py prepare
python3 setup.py init --serial SERIAL --offline
```

Let your GUI agent perform the task, or try it manually.

```sh
python3 evaluator.py --serial SERIAL --save result.json
python3 evaluator.py --replay result.json
```

Check the score and individual conditions. The replay should match the device result. [Run and reset a task](docs/first-task.md#run-on-android)

## App catalog

In our [two-code test](https://mobiletaskbridge.github.io/mobile-task-bridge/?view=examples&case=pickup-two), MobileGym++ Cainiao had one pending parcel. ScaleWoB Cainiao had twelve. Switching just Cainiao let us keep MobileGym++ Notes and the original task.

Browse [versions and setup support](docs/sources.md). The local catalog also lets you export `setup.py` alone. A setup plan does not guarantee that a particular task works.

## How it works

![The coding agent builds a listening diary. Run setup.py, let the GUI agent operate the apps, then run evaluator.py.](docs/workflow.svg)

| Level | Environment change | Example |
| --- | --- | --- |
| L0 | Select and combine apps | Read pickup codes in ScaleWoB and save them in MobileGym++ Notes. |
| L1 | [Prepare data](docs/initial.md) | Stock both stores with the same phone and add a JD coupon. |
| L2 | [Fix an interaction](docs/patches.md) | Restore contrast on a Taobao button. |
| L3 | [Extend a feature](extensions/README.md) | Record JD checkout totals for grading. |
| L4 | [Build or integrate a local app](docs/local-web.md) | Use SMS Tables to log debit alerts. |

Only L0 runs automatically by default. [Authorize L1–L4](docs/review.md) in advance or when a gap arises. Approve new app designs and changes to the goal separately.

**Run** the matched `setup.py` and `evaluator.py`. **Adapt** the [source](examples/cases/prices) using `selection.json`, a custom `judge.py` and any initializer, patches or local app source. [Task history](docs/review.md) keeps versions locally. You can request an [independent evaluator review](docs/evaluator-review.md).

## Examples

[Four apps from four sources](examples/day-brief/README.md) · [Compare prices](community/tasks/prices/1/README.md) · [Log debit alerts](community/tasks/sms/1/README.md) · [All 34 cases](examples/README.md#cases) · [Validation results](docs/validation.md)

[![Watch a coding agent build a Taobao and JD price comparison task, test it on Android and prepare it for sharing.](site/demo/en.jpg)](https://mobiletaskbridge.github.io/mobile-task-bridge/about/demo/en.mp4)

## Documentation and contributing

[Guides](docs/README.md) · [Share a task or component](docs/community.md) · [Contribute](CONTRIBUTING.md) · [Cite](CITATION.cff) · [Release guide](docs/release.md) · [Download v0.1.0](https://github.com/MobileTaskBridge/mobile-task-bridge/releases/download/v0.1.0/mobile-task-bridge-0.1.0.zip)

Review scripts before running or sharing them. Keep device records private. Original project code is [MIT licensed](LICENSE). [Third-party terms](NOTICE.md) apply to upstream apps, content and data.
