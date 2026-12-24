# Apply a full theme · 应用整套主题

> 我想把手机换成「冰山」整套主题，图标和壁纸也一起换。请在主题商店里帮我设置好。

Apply the entire Iceberg (冰山) theme in the simulated Theme Store, including its icons and wallpaper. This changes only that WebView's mock configuration. Android's launcher and other apps keep their own settings.

The same [judge](judge.py) works with [MobileGym](mobilegym.json), [MobileGym++](mobilegym-plusplus.json) and [FoldMobileGym](foldmobilegym.json). Each file selects exactly one version. The first two versions have identical app-directory inputs. The third has a different home layout.

## Run on a disposable emulator

Use the [device guide](../../docs/agent-workflow.md) to set up Android, Node.js, npm, the JDK and a dedicated test emulator. Set `ANDROID_SERIAL` to the serial printed by `python3 -m mtb emulator`. Review the [media terms](../../NOTICE.md) before preparing the project. The first build fetches about 54 MB of theme media plus application sources and build dependencies.

```sh
python3 -m mtb plan --selection examples/apply-theme/mobilegym-plusplus.json
python3 -m mtb export --selection examples/apply-theme/mobilegym-plusplus.json \
  --judge examples/apply-theme/judge.py --out out/iceberg
python3 out/iceberg/setup.py prepare
python3 out/iceberg/setup.py init --serial "$ANDROID_SERIAL" --offline
python3 out/iceberg/evaluator.py --serial "$ANDROID_SERIAL" --save out/iceberg/start.json
```

Before acting, expect `fail` (exit 1). Open 冰山. To check the negative control, tap 只应用壁纸 and 只应用图标. Even together they leave the full theme unchanged. Choose 应用整套主题 for the positive case.

```sh
python3 out/iceberg/evaluator.py --serial "$ANDROID_SERIAL" --save out/iceberg/done.json
python3 out/iceberg/evaluator.py --replay out/iceberg/done.json
```

The expected result is `pass` (exit 0) when the full theme, icon set, status bar, shade and saved wallpaper all agree with the target. Missing or ambiguous state, an already-active target at initialization, or a changed WebView process yields `invalid` (exit 2). Keep captures private. For a separate run choose a fresh destination.

## 中文说明

先用 [运行指南](../../docs/running.md) 启动专用测试模拟器，再按上面命令导出。替换选择文件即可测试另外两个来源，三个版本都用同一份判分代码。先在首页点击“冰山”，再点“应用整套主题”。只开详情、只换壁纸、只换图标、单独换完两者、选错主题都应失败。

取证读取的是主题服务和模拟桌面保存的壁纸路径。它无法证明每个图标已经在真实桌面渲染，也不验证用户具体点击过哪些步骤。主题商店只有主题预览和壁纸达到本题需要的覆盖，息屏图缺 7 张。参见[版本与运行条件](../../docs/adapters.md#三个版本的主题商店)。
