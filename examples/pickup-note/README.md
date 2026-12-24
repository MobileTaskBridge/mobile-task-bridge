# Copy pickup codes into Notes · 取件码记笔记

Copy the first two pending pickup codes from Cainiao, in the order shown on its home screen. Create one note titled `Pickup` with just the codes separated by a single space. Leave existing notes and parcels unchanged.

The same instruction and [judge](judge.py) work as a test of environment selection. The MobileGym++ source starts with one eligible parcel. The pinned ScaleWoB page starts with twelve. Both feed the same MobileGym++ Notes package. The two-code task has a valid starting point on the mixed setup. The single-code cases deliberately change the request.

| Selection | Source | Requested | Expected outcome after correct GUI actions |
| --- | --- | ---: | --- |
| [scale-two](scale-two.json) | ScaleWoB | 2 | Pass |
| [plus-two](plus-two.json) | MobileGym++ | 2 | Insufficient initial data. Stop before the agent acts. |
| [scale-one](scale-one.json) | ScaleWoB | 1 | Pass |
| [plus-one](plus-one.json) | MobileGym++ | 1 | Pass |

## Try the mixed setup

Use [the device guide](../../docs/agent-workflow.md) and a fresh, dedicated emulator. MobileGym++ requires Node and npm in addition to the Android SDK and JDK. For the one-code MobileGym++ control use `plus-one.json` in place of `scale-two.json`.

`prepare` downloads the selected ScaleWoB page and its dependencies over HTTPS, verifies their hashes and builds a separate Cainiao APK. If the content certificate has expired, use a verified cache, supply an authorized matching tree with `--scalewob-dir PATH` or wait for renewal. See [certificate and local input options](../../docs/adapters.md#scalewob-独立网页). A local page alone does not provide the CDN or MobileGym++ dependencies. Use the same cache for `prepare` and `init --offline`.

```sh
python3 -m mtb plan --selection examples/pickup-note/scale-two.json
python3 -m mtb export --selection examples/pickup-note/scale-two.json \
  --judge examples/pickup-note/judge.py --out out/pickup
python3 out/pickup/setup.py prepare
python3 out/pickup/setup.py init --serial "$ANDROID_SERIAL" --offline
python3 out/pickup/evaluator.py --serial "$ANDROID_SERIAL" --save out/pickup/before.json
```

Before any actions, expect `fail` (exit 1) for an eligible task. For `plus-two`, the judge reports `invalid` (exit 2) because the initial count is insufficient. For an eligible case, read the codes on the screen, open Notes and create the note. Keep the two files together. Save each capture under a fresh name.

```sh
python3 out/pickup/setup.py open mobilegym-plusplus/notes --serial "$ANDROID_SERIAL"
python3 out/pickup/evaluator.py --serial "$ANDROID_SERIAL" --save out/pickup/done.json
python3 out/pickup/evaluator.py --replay out/pickup/done.json
```

## 验证两件与一件的差别

两组原题只改菜鸟版本。`plus-two` 是故意保留的初态不足对照。初始化成功并不保证题目能执行，所以先用判分器做一次未操作检查，再决定是否交给代理。判分器按初态计算答案，区分少写一个、顺序错误、额外文字、改动原记录及无效证据。规则绑定到四个选择文件中的两条原始任务说明。修改任务时另行审阅规则。

在项目根目录运行下列命令，可在全新断网专用模拟器上回放四组试验。主机默认按需获取资源并执行标准 TLS 验证，加 `--offline` 后只使用缓存或提供的本地输入。建议先准备好两种菜鸟和笔记的全部依赖。若内容站证书过期，见[证书和本地输入说明](../../docs/adapters.md#scalewob-独立网页)。输出包括私人界面与记录，请勿提交或公开。

```sh
python3 tools/check_pickup_android.py --serial "$ANDROID_SERIAL" --output out/pickup-trial
python3 tools/check_pickup_replay.py out/pickup-trial
```

[验证范围与局限](../../docs/validation.md#examples) · [当前独立页面来源与限制](../../docs/adapters.md#scalewob-独立网页)
