# One recording in two apps · 两个平台的同一首歌

Find the paused Spotify track and favorite the same recording in NetEase Cloud Music. Keep the original artist. Creating a playlist or liking a cover does not count. The [initializer](initializer.py) puts fictional tracks into two separate MobileGym++ stores with different IDs. The [judge](judge.py) reads the paused track from the baseline and checks the destination library. Read the code before running it.

[原题和版本](selection.json)锁定两个 MobileGym++ 应用。新增合成歌曲、翻唱和现场版，不预置收藏结果。核对歌名、歌手与时长，再验证目标收藏变化。终态不能证明实际听过音频。需要专用 Android 测试机和[构建依赖](../../docs/agent-workflow.md)。

```sh
D=examples/custom-initializer
python3 -m mtb plan --selection "$D/selection.json" --initializer "$D/initializer.py"
python3 -m mtb export --allow L1 --selection "$D/selection.json" --initializer "$D/initializer.py" \
  --judge "$D/judge.py" --out out/recording
python3 out/recording/setup.py describe
python3 out/recording/setup.py prepare
# Set ANDROID_SERIAL to your disposable test emulator.
cd out/recording
python3 setup.py init --offline
python3 evaluator.py
```

Read the paused title and artist, then use `python3 setup.py open mobilegym-plusplus/wangyiyun`. Try the same-title cover first. An untouched or incorrect state should score zero (exit 1). An invalid run (exit 2) needs investigation. Reset, repeat with the matching recording, and check the saved result.

```sh
python3 setup.py init --reset --offline
python3 setup.py open mobilegym-plusplus/wangyiyun
# Find and like the original track through the GUI.
python3 evaluator.py --save result.json
python3 evaluator.py --replay result.json
python3 setup.py init --reset --offline
python3 evaluator.py
```

The last check should again score zero. Keep snapshots private. For the same export in batch mode, run `python3 -m mtb batch examples/custom-initializer/batch.json --allow L1 --out out/music-batch` at the repository root. See [custom initializers](../../docs/initial.md#custom-initializers).
