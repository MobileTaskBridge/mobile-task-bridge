# One playlist request, two implementations

[AppSim](appsim.json) and [MobileGym++](mobilegym.json) use the same Chinese task and the same [judge](judge.py). Create one empty playlist named `MTBTrial` in NetEase Cloud Music. Preserve the existing playlists. Pick **one** implementation per run.

## Export from the repository root

```sh
python3 -m mtb export --selection examples/playlist-variants/appsim.json --judge examples/playlist-variants/judge.py --out out/sim-music
python3 -m mtb export --selection examples/playlist-variants/mobilegym.json --judge examples/playlist-variants/judge.py --out out/gym-music
```

Follow [device setup](../../docs/running.md) on an isolated test emulator. From one of the exported folders run `python3 setup.py init --serial SERIAL`. On the My tab, find the playlist creation control. Enter `MTBTrial` and save. Run `python3 evaluator.py --serial SERIAL --save result.json`, then `python3 evaluator.py --replay result.json`. Keep the snapshot local.

| Implementation | Initial data | Observable condition |
| --- | --- | --- |
| AppSim | 14 playlists in `files/playlists.json` | One new ID, matching name, zero song count and empty song IDs. The file lacks an owner field. |
| MobileGym++ | 15 playlists in `app.playlists` | One new ID, matching title, empty song IDs, `mine` true and creator equal to the current user. |

The judge also compares every prior record. Changed fixtures, missing evidence and duplicate IDs invalidate the run. A draft or a misspelled title fails the task. The goal stops at creating an empty playlist. A song available in one dataset might be absent from the other.

## Reproduce the checks

On the [offline test AVD](../../docs/running.md), 1080 × 2400 at 480 dpi, run from the repository root. Add `--offline` with a warm build cache. The runner only drives the selected test packages and resets them between cases. Use a fresh output directory.

```sh
python3 tools/check_playlist_android.py --serial SERIAL --output out/playlist-run
python3 tools/check_playlist_counterfactuals.py out/playlist-run
```

[Device and replay coverage](../../docs/validation.md#examples) cover the same request. The package IDs, controls and observable fields differ.

## 中文

在两种网易云音乐实现中分别完成同一需求。只创建一个名为 MTBTrial 的空歌单，保留全部旧歌单。上面的两条导出命令各自生成一对脚本，分别初始化和判分。在“我的”页找到新建歌单入口，输入名称并保存。AppSim 文件缺少归属字段，MobileGym++ 可以额外核对当前账号。这个例子没有验证跨库歌曲是否一致。
