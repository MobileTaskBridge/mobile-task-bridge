# GMA on Android · 在 Android 上运行 GMA 应用

Pick one or more apps in a selection. The exported `setup.py` builds a WebView APK for each one and manages a separate Docker backend on your computer. Each example below has its own `selection.json` and `judge.py`. A green check in one app says nothing about another app or the rest of the upstream benchmark.

选好应用后，`setup.py` 会把对应的 WebView 应用装进 Android 测试设备，在电脑上分别启动它们需要的服务。每个示例只验证表中的操作。应用共用一台测试设备，账号和数据库彼此独立。

| Example · 示例 | Device TCP | Task and evidence · 任务与判分依据 |
| --- | ---: | --- |
| [XiaoShiLiu · 小石榴](../examples/gma-xiaoshiliu/selection.json) | 8030 | Like the packing list XSL130 and keep all other likes unchanged. 只给新生行李清单点赞，核对当前账号的笔记 ID 列表。 |
| [Mall · 商城](../examples/gma-mall/selection.json) | 8040 | Search for `phone`, open iPhone 17 Pro, tap Add to Cart twice. 核对买家购物车里的商品、规格、数量，确认未下单。 |
| [Meituan · 美团](meituan.md) | 8050 | Add one French fries trio from McDonald’s. 核对餐厅、商品、数量与订单数，详见美团的购物车同步说明。 |
| [Travel · 旅行](../examples/gma-travel/selection.json) | 8060 | Edit the name in Personal Information. 改名为 Avery Chen，保留原账号、用户名和邮箱。 |
| [Heima Dianping · 黑马点评](../examples/gma-hmdp/selection.json) | 8070 | Save only Ruby Slipper at 200 Magazine St in New Orleans. 根据店铺 ID、城市和地址核对唯一收藏。 |

## Try Mall · 试跑商城

Start a local Linux Docker engine with amd64 support. Use a disposable Android test emulator, Python 3.10+, a JDK and the [Android SDK](running.md). We tested on Apple silicon with JDK 21 and an Android 13 ARM64 AVD. Use an isolated machine you trust to run upstream images. A remote Docker daemon is unsupported.

在项目根目录执行。把序列号替换为自己的测试模拟器。首次准备需要联网，后续用同一份缓存和 Docker 环境可离线初始化。只在专用测试设备上使用 `--reset`，它会清空所选测试应用的状态。

```sh
export ANDROID_SERIAL=emulator-5592
D=examples/gma-mall
python3 -m mtb export --selection "$D/selection.json" --judge "$D/judge.py" --out out/gma-shop
cd out/gma-shop
python3 setup.py prepare
python3 setup.py init --offline
# Perform the task on the emulator.
python3 evaluator.py --save result.json
python3 setup.py init --offline --reset
python3 setup.py stop
python3 evaluator.py --replay result.json
```

To assemble your own selection, use the IDs above with a slash, e.g. `"apps": ["gma/xiaoshiliu", "gma/meituan"]`. Write a [judge](authoring.md) that checks each account. Use `python3 setup.py open gma/meituan` to switch apps. A combined selection does not synchronize records between services. For a second instance of the same app, use another device and state directory.

## Lifecycle · 运行与清理

- **Prepare** fetches verified byte ranges of a pinned [GMA](https://github.com/Tongyi-Zhiwen/GMA) deployment layer plus the selected seeds, images and Android templates. A proxy that drops range requests or a registry limit can block a cold build. The four deployment archives excluding Meituan total 3.11 GB. Image layers, asset caches, temporary extraction, the emulator and live databases require additional space. Start with one app on smaller disks.
- **Init** loads private image tags, restores the selected demo data and waits for readiness. On ARM64 Docker hosts, Travel uses a pinned native MongoDB 7.0.32 image and Mall uses RabbitMQ 3.9.29 for CPU compatibility. Other images require amd64 support. Allow several minutes for a cold restore. The front end uses a dynamic host loopback port. ADB reverse uses the fixed device ports above. The scripts refuse conflicting forwards.
- **Evaluate** while Docker and the device are available. Keep evidence private. A missing backend or mismatched session invalidates live scoring. Saved captures can be replayed after shutdown.
- **Stop** in a `finally` block after any initialization attempt. Keep the export, serial, Docker context and state directory until cleanup succeeds. The command can be repeated. It removes owned containers, anonymous volumes, networks and matching forwards. Cached downloads, images and installed test APKs stay available.

多应用任务可以直接在 `apps` 中列出多个 ID，判分器逐个核对状态。相同应用并行运行需要不同设备和状态目录。第一次运行要给压缩包、镜像展开、数据库和模拟器都留出空间。不要把约 3.11 GB 的四个部署包大小当成总空间预算。设备离线时也能通过 ADB 访问电脑上的服务。

即使初始化中途出错，也要在原导出目录、原 Docker 上下文中运行 `python3 setup.py stop`。如果初始化时设置了 `--serial` 或 `--state-dir`，停止时沿用原值。停止前保留运行目录。脚本按实例标记和资源 ID 核对归属，保留缓存、共享镜像和测试 APK。停止后只能用保存的证据复判。

## Limits · 已知边界

Mall runs the consumer storefront. Admin, object storage, checkout and fulfillment are outside this test. Some homepage banners, icons and countdowns may be missing or incomplete. Heima Dianping covers shop favorites, with no Kafka-dependent voucher test. Travel restores the bundled schedules and profile data. No live fares or bookings are tested. XiaoShiLiu reads account-level likes, collections and follows. Only likes have a GUI control here. See [adapter fields](adapters.md) and [resource terms](../NOTICE.md).

商城只验了买家端加购，部分首页横幅、图标和倒计时显示不完整。黑马点评只验了收藏店铺，未验依赖 Kafka 的抢券流程。旅行使用随包数据，未验证购票或实时价格。小石榴已读出点赞、收藏和关注列表，本次只实测了点赞。各示例都使用本地演示账号。
