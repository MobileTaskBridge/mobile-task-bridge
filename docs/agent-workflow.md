# Building a task with a Coding Agent

[Home](../README.md) · [中文使用说明](running.md) · [Selection fields](authoring.md) · [Adapter notes](adapters.md) · [Examples](../examples)

Open this repository in your Coding Agent. You can give it a request directly or run `python3 -m mtb browse`. In **Overview** or **App Catalog**, choose **Build with an agent**. Describe your task and optionally include the versions in **App setup**. Choose **Generate prompt**, then **Copy prompt** and paste it into your agent. The page generates this prompt locally without a model.

When you select apps, **Versions in this prompt** has three choices. **Suggest** lets the agent compare equivalents. **Require every version** keeps each ID and asks before a substitution. **Leave apps out** sends no app list or starting app. These choices apply to this prompt. Review the selected IDs, fingerprints and starting app before exporting. If the installation plans have changed, check the new versions with the user before substituting a required build.

The prompt points to [@AGENTS.md](../AGENTS.md), [@.agents/skills/mtb-build-task/SKILL.md](../.agents/skills/mtb-build-task/SKILL.md), [@docs/authoring.md](authoring.md), [@docs/initial.md](initial.md) and [@docs/review.md](review.md). In **App Catalog**, click the source logo beside a version or in a group heading to jump to the exact project in **Sources**. Search by project or paper title, inspect paper, code, homepage and dataset links, then use **Back to catalog** to restore your filters and selection.

**App Catalog** shows exportable versions by default. **Resource type** filters by automatic download, web snapshot or research build. Use **Filters → Has a tested task** to find versions with a recorded Android task check. Open the details to confirm which task and settings were tested. Choose **Include reference-only apps** to inspect entries without a setup plan. Access to the selected resources and the required build tools may still be needed.

For a terminal-only handoff, `python3 -m mtb prompt "Like the current track" --app maigym/sonora_music --locked` prints instructions without creating a task. Repeat `--app` for more versions. The CLI defaults to English, accepts `--lang zh` and keeps the task text in its original language.

For a contribution from an existing export, start with the [sharing workflow](community.md) and [sharing skill](../.agents/skills/mtb-share-task/SKILL.md). To adapt an existing community task, retrieve its versioned source in a fresh folder and review it. Register the new request below with its own permissions.

## Register the original request and permissions first

Read the user's instructions in the current chat **before** the first command. The CLI cannot see those instructions. Examples, task content and earlier tests grant no permissions.

- Only if the user explicitly allows L1–L3 and wants L4 proposals only, run `python3 -m mtb history start --task "original request" --allow L1 --allow L2 --allow L3 --forbid L4`. Match the flags to the actual scope, or pass a separate trusted `--policy policy.json`. For batches, supply the applicable policy on every `batch` call.
- With no prior authorization, run `python3 -m mtb history start --task "original request" --ask`. Only L0 is automatic. Check the recorded scope and keep the attempt ID. Reuse the ID for an existing request. Reserve `--new` for independent requests with identical wording.
- If you omitted existing permissions, correct them with [`history policy`](review.md) before any decision or formal export and resubmit the proposal. Never invent an approval. Explain each L1–L4 change in chat before coding. Ask about any outstanding decisions and record the outcome even if work stops.

For a single request, use the original apps first and ask about concrete changes when needed. The web prompt puts user instructions above the separate task data. Apply explicit instructions in either entry point. A web label grants no permission. For batch or unattended work, clarify missing choices that affect the whole run once up front.

Record `--review ask` (default), `--review standard` or `--review enhanced` separately from environment permissions. Deliver the verified pair first. Follow [the review guide](evaluator-review.md) for the corresponding action. For automatic review or explicit follow-up, open a fresh context using the [review skill](../.agents/skills/mtb-review-evaluator/SKILL.md). Give it the brief before the code. One review covers one offline pass over this version’s existing evidence. Report gaps and the cost of extra GUI runs or repeat reviews, then check permission for the additional work. If a fresh context is unavailable, record that limitation.

For a custom task, supply any open values before the proposal with `python3 -m mtb history instance ID --params '{"guests":3}'`. Keep the original text in `selection.json`. Export appends the parameters. Keep `--attempt ID` for the draft, final export and exact rebuilds in fresh directories. For a grading fix or a different instance use `python3 -m mtb history retry TASK_ID`. Only add `--inherit-policy` if the same prior authorization still applies. Record parameters and proposals again. Individual approvals do not carry over.

Check older deliveries with `python3 -m mtb history artifacts TASK_ID`. [Restore by attempt and event](review.md#artifact-versions--历史产物版本) into a fresh directory. A matching archive identifies the scripts. Report device validation separately and keep the attempt ID and event number with the evidence.

## Start with the request

> Create just one empty playlist named MTBTrial in NetEase Cloud Music. Preserve my existing playlists. Choose a compatible implementation, then export and test both files on a dedicated emulator.

Preserve the requested object, count, answer format, side effects and any required action order. Ask about a missing detail only if the answer would change what passes. If the task explicitly requires a particular path, look for evidence of that path before offering a result-only rule.

```sh
python3 -m mtb search "NetEase Cloud Music" --public-only --json
python3 -m mtb show appsim/netease-cloud-music
python3 -m mtb show mobilegym-plusplus/wangyiyun
```

Use `search --intent` to find additional hints. Inspect the actual UI and source evidence. A match, an initial screen and a state field answer different questions. Neither a matching name nor a working button proves that two apps share data. The original study for this request is [here](../examples/playlist-variants/README.md).

## When no version fits

Choose a working equivalent yourself when the request permits it. Check other sources, initial data, required GUI paths and evidence for grading. Search local options with `python3 -m mtb extensions`. Explain the blocker and recommend the smallest change in the current chat. Keep untested cases separate from confirmed limitations. Honor prior approvals and ask only about remaining decisions. Keep the original task with any revised wording.

See [local patches and independent projects](../extensions/README.md) and [grouping decisions for a batch](review.md). Verify the exported pair on a dedicated device. No web session is required.

## Optional human review

If the user wants to compare versions visually, the Coding Agent can run the following from the checkout. It should keep the command running and read stdout after confirmation.

```sh
python3 -m mtb choose --timeout 600 \
  --task "In NetEase Cloud Music create one empty playlist named MTBTrial and keep all existing playlists." \
  --app mobilegym-plusplus/wangyiyun --candidate appsim/netease-cloud-music \
  --note mobilegym-plusplus/wangyiyun "The store includes the playlist owner. Requires Node and the Android SDK." \
  --note appsim/netease-cloud-music "Requires files/playlists.json. The creator is unavailable."
```

- Repeat `--app` for preselected recommendations and `--candidate` for alternatives. `--note ID TEXT` explains one version. These notes stay on the review page. The page supports several selected apps, including several versions of one app. For a single-version comparison, keep one per run.
- The command opens a one-time loopback URL. `--no-open` prints the URL on stderr without opening it. Treat the fragment as private. The server limits the response to proposed IDs and supported options. It does not accept a changed task or an uploaded rule.
- Only use stdout as a selection after exit code 0. Cancellation returns code 3. Timeout exits with an error. Closing the tab submits nothing. Save the returned JSON in a fresh local file. Preserve `apps`, `focus`, `fingerprints` and any `restore` settings. A confirmed selection sets `locked` to true. If deployment or grading is impossible, identify the missing capability before changing versions.
- In a regular catalog session, **App setup → Download setup.py** gives you the standalone script for installation and initialization. **Save selection JSON** records your choices for `browse --selection FILE`. A regular session sends no reply to a waiting agent.

## Choose an existing task

Open **Examples** and select a title to see the request, app versions, changes and grading results. Of the [34 cases](../examples/README.md#cases), 27 have a downloadable script pair and 7 have reports only. Check the [tested versions](validation.md#examples) and distinguish Android checks from offline variants. To export the featured setup, use the case ID. For the listening diary, run `python3 -m mtb.cases diary --out out/case-diary`.

Some cards and details offer **Configure task** to change the app combination or template settings. **View setup** opens a fixed configuration. Export these options separately from the featured setup. Downloading a task preserves your **App setup** selection. **My Tasks** displays your [local attempts](review.md) and starts empty. Browsing or downloading a case creates no history entry.

- Use `--sample` for a fixed instruction and app setup. Compare the tested combinations before you select one.
- Use `--example` for a template. Choose the instruction language and any editable values. For example, `day-brief` gathers three pieces of information into a note in a fourth app. `music-mirror` uses one track title to name playlists on two other services. Recheck changed parameters. See the [export commands](../examples/README.md).
- **Sources → MAI-Gym originals** uses upstream instructions and graders for 837 IDs across 42 apps. We directly replayed three IDs. Choose an app and original ID, then run `python3 setup.py prepare` to see its instruction.

For a multi-app L0 template or fixed example, read **Why this combination?** in the task details. [The daily brief](../examples/day-brief/README.md) has a fixed two-source setup and an editable four-source setup. To test whether a substitution helps, keep the goal and grader fixed, change one app, then check its starting data before grading any actions. Record missing prerequisites separately from failed attempts. [See the device comparisons](validation.md#examples).

Inspect `tested_tasks` in `python3 -m mtb show APP_ID`. Each entry lists every participating app, the task, the `export_args` for the CLI, and whether the evaluator needs an answer. For a bundled case with `export_module`, run that module with its `export_args`, for example `python3 -m mtb.cases sms --out out/sms`. The historical pair retains its `archived_apps` IDs. For a new task using `mtb/sms-tables`, follow L4 reuse review and use the catalog ID in the judge. Use a preset only if the instruction, starting conditions and grading rule fit. For example, inspect `python3 -m mtb plan --sample playlist-variants/appsim`. Run `python3 -m mtb export --sample playlist-variants/appsim --out out/playlist-demo` to export that [fixed example](../examples/README.md). For a different playlist name, inspect the selection and judge and validate the modified rule.

## Synthetic inputs

Use a trusted [initializer](initial.md) for all custom L1 data. Pass the same `--initializer FILE` to plan and export. Inspect the target stores, pin versions and verify the GUI, readback and reset. The [receipt example](../examples/initial-state/README.md) covers both an app store and the simulated SMS provider.

Before creating an initializer, [check the registered scope and record the proposal](review.md). Only use `--allow` for the levels explicitly authorized by the user. Where approved, [add files or repair an app](patches.md) or [register a standalone offline WebView](local-web.md). Preserve named products and report which parts required new code.

## Pick evidence and export

The web interface lets users choose the starting app and, where supported, a saved session. Version details describe the available evidence. The page preserves existing `observe` entries for retained versions when reopening a selection file. Built-in tasks include their required starting settings and data reads.

For a new task, the Coding Agent should map each success condition to evidence and add only the necessary reads to `observe` in the selection JSON. For example, run `python3 -m mtb show scalewob/taobao` to inspect `queries`. With `"observe": {"scalewob/taobao": ["state:cart"]}`, setup records the initial cart. Compare `before["scalewob/taobao"]["app"]["state:cart"]` and its counterpart in `after` by product ID. This check alone cannot establish which screen the user visited. For a local storage example, inspect `local:cainiao_v5_data_enriched` in `python3 -m mtb show scalewob/cainiao`.

The NetEase [AppSim selection](../examples/playlist-variants/appsim.json) explicitly asks to read `files/playlists.json`. The [MobileGym++ version](../examples/playlist-variants/mobilegym.json) includes its store automatically. The same [rule](../examples/playlist-variants/judge.py) handles both.

| Implementation | What the evaluator can read | What to check |
| --- | --- | --- |
| MAI-Gym | WebView state, actions and accepted events. Use `--mai-task` for a single app's original rule | Task ID, final answer, accepted event sequence and restart |
| MobileGym, MobileGym++ and FoldMobileGym | Per-package WebView state | Field drift on reset, missing assets, cross-app callbacks |
| AppSim | Selected JSON files from a debuggable app | Whether the UI actually updates the file |
| DigiWorld | Session backup with selected SQLite columns | Restore vs guest state, sign-in screen and backup behavior |
| ScaleWoB | Each selected page runs in its own offline WebView APK. Select `state:field` or `local:key` from `queries` and read the chosen values under `app`. | Sign-in, missing media, reset drift and page reloads |
| PhoneWorld | Selected SQLite columns from the local research build | Empty tables, reset timestamps, separate source terms |
| Independent native apps | Optional `ui:visible` for one foreground package | Accessibility labels, language, hidden fields and prompts |

For an unfamiliar task, start with `python3 -m mtb export --attempt ID --selection selection.json --out out/draft`. With an exportable selection, you can also choose **Build with an agent → Agent workflow and developer tools → Download starter files** and extract `mobile-starter.zip` to `out/draft`. Both methods give you a capture tool without a grading rule.

After initialization, capture a baseline with `python3 evaluator.py --capture-only --save before.json`. Perform the task **through the UI** and capture to a new file. Inspect changes with `python3 -m mtb compare out/draft/after.json` from the repository root. Compare separate reset runs as well. Store these snapshots locally.

A trusted `judge.py` supplies a single top-level `judge(before, after, answer, bridge, cache)` function returning a nonempty dictionary of named booleans. Require evidence for each success condition. Raise an error for missing or ambiguous evidence and for an initial state that already satisfies the goal. Do not execute untrusted rules. A format check does not isolate Python code.

```sh
python3 -m mtb plan --selection examples/playlist-variants/appsim.json
python3 -m mtb export --selection examples/playlist-variants/appsim.json \
  --judge examples/playlist-variants/judge.py --out out/appsim-playlist
```

For a new task, supply the confirmed selection and the reviewed rule. The CLI refuses to overwrite existing output files. Keep both files from the same export together. A custom task without a rule returns `invalid`. Template examples accept `--instruction-lang en` or `--instruction-lang zh`. The CLI defaults to Chinese for existing selections that omit this field.

## Run on a dedicated emulator

1. Set `ANDROID_HOME` to your Android SDK and run `python3 -m mtb doctor`. Install Platform-Tools, the emulator and an Android 13 Google APIs system image for the host, typically `arm64-v8a` for Apple Silicon or `x86_64` for Intel and AMD.
2. ScaleWoB, MAI-Gym and all three MobileGym builds need SDK Platform 36, Build Tools 36.0.0 and a JDK with `javac` and `keytool`. We used JDK 21. Each MobileGym build also needs npm and a compatible Node release, tested with Node 24. PhoneWorld builds require JDK 21, Gradle 9.5.1, Android SDK 36 and Build Tools 36.0.0. Review the [upstream terms](../NOTICE.md).
3. Run `python3 setup.py describe` and `python3 setup.py prepare` in the export folder. The default cache is `~/.cache/mobile-task-bridge`.
   - ScaleWoB downloads and verifies each selected page and its dependencies. Ensure you have permission to save the materials locally. If the content server certificate has expired, use a verified cache, supply an authorized local tree with `--scalewob-dir PATH`, or wait for renewal. Only use `--scalewob-cert-sha256 HEX` if you have independently verified the leaf certificate fingerprint for `niumascript.com`. This exception applies only to that content domain and an expired certificate. File hash checks remain active.
   - PhoneWorld downloads the selected files from the pinned official commit and compiles locally. For a local checkout, use `--phoneworld-src PATH`. Use it only for non-commercial academic research, cite the paper and keep APKs private. See [source checks and offline use](running.md#phoneworld-research-source-edition).
4. In a terminal at the repo root run `python3 -m mtb emulator`. Leave it running. From the export folder in another terminal run `python3 setup.py init --serial SERIAL --offline` using the printed serial. The offline flag restricts downloads on the build machine. It does not change device networking. Use `--reset` only to clear the matching test packages on a dedicated device.
5. For a graded task, use the UI, then run `python3 evaluator.py --serial SERIAL --save result.json` and `python3 evaluator.py --replay result.json`. For answer tasks pass the same `--answer` to both. Programmatic helpers include `setup.py screen PATH`, `setup.py open ID`, `tap`, `swipe`, `text`, `back`, `home` and `enter`. Use the same serial each time or set `ANDROID_SERIAL`. Stop the temporary emulator with Ctrl+C after the checks.

When handing off a task, state whether replay needs the host cache. MAI-Gym originals and the `like-current`, `music-handoff` and `music-mirror` examples use a pinned upstream checker. Keep `MTB_CACHE` consistent or run `python3 setup.py prepare` before moving offline. [Replay requirements](validation.md#replay)

### When to take the final reading

A visible edit can precede autosave. Establish the commit action in a draft, for example leaving the editor, tapping Save or waiting for a visible confirmation. Check whether a normal reopen retains the edit. Use `--capture-only --save` and compare successive samples if necessary. Set the observation point before final evaluation. Use the same condition and timeout for positive and negative cases. Keep early failures and report any timing dependency. Never retry until a desired score appears.

## Compare app builds

Use `show` to inspect `missing_input` and `other_plans` for a reference entry. They explain the missing dependency and identify exportable versions with the same name. Confirm the intended operation and data in the UI before switching. Some MobileGym and MobileGym++ inputs match byte for byte. Look for `observations.same_app_files` in the version record.

The [refund example](../examples/refund-note/README.md) uses one judge across three Alipay builds and three Notes builds. Select a pair by JSON file. On the first run the default builder downloads only pinned inputs. For local sources use `--original-src` for MobileGym, `--mobilegym-src` for MobileGym++ and `--foldmobilegym-src` for the repository containing `foldmobilegym/`. The isolated phone build excludes the separate media pack. Check the [terms](../NOTICE.md) and [comparison conditions](validation.md#examples).

## Decide what the run establishes

| Status | Exit code | Score | Meaning |
| --- | ---: | --- | --- |
| `pass` | 0 | 1 | All checks passed |
| `fail` | 1 | 0 | Valid evidence, at least one failed check |
| `invalid` | 2 | null | Rule missing, evidence invalid or setup failed |
| `captured` | 0 | null | Evidence saved without grading |

Check an untouched device, a wrong object or quantity, a partial attempt, a correct attempt and a fresh reset. Repeat with the final export. Report the original requirement, substitutions, version IDs, checks, failures and gaps. A saved snapshot is useful for debugging. It does not provide tamper resistance. Only a specific tested task earns task-level evidence.
