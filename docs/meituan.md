# GMA Meituan on Android · 单独运行 GMA 美团

Use the Android client with a local Docker backend. This adapter covers one demo account and a cart. It does not start a GMA virtual machine. It automatically installs the app, restores the menu and creates a fresh shopping session. The [example](../examples/gma-meituan/selection.json) asks for one French fries trio from McDonald's. The [judge](../examples/gma-meituan/judge.py) checks that no other items or orders appeared.

美团客户端与其他应用可以装在同一台测试设备上。服务端在电脑上运行。示例要求从麦当劳加一份薯条组合到购物车，不要添加其他商品，也不要下单。题目和判分器可以单独修改。

## Requirements · 环境要求

- Python 3.10+, JDK and Android SDK. Tested with JDK 21, Platform 36, Build Tools 36.0.0 and a disposable Android 13 ARM64 emulator.
- A **local** Docker engine running Linux containers. The pinned images use Linux amd64. Apple silicon needs amd64 emulation. Use a dedicated test host or VM you trust for upstream Docker images. No privileged mode, KVM, shared host volumes or remote daemon is required.
- An internet connection for the first `prepare`. It reads about 265 MB of a fixed Docker Hub layer, pinned app and seed files from GitHub, a source archive for pictures, and fixed icons and a font. Allow several GB for cache, temporary unpacking and Docker storage. A proxy that strips byte ranges, a rate limit or an unavailable upstream can block a cold build.
- Use a dedicated test AVD with no other reverse forwarding on device TCP 8050. The phone can stay offline. Only the front end is published to a dynamically allocated loopback port. The database and application server use a private container network.

首次准备需要联网。请在本地启动支持 Linux 容器的 Docker，确认能运行 amd64 镜像。请勿连接生产 Docker 主机。首次运行保留几 GB 空间。缓存齐全后可离线重建服务。设备端 8050 端口如已被其他应用转发，脚本会停止，不会覆盖已有转发。

## Run and release · 运行与清理

Use a fresh output directory and the serial reported by `python3 -m mtb emulator --compact --headless` in another terminal. Start in the project root.

```sh
D=examples/gma-meituan
python3 -m mtb export --selection "$D/selection.json" --judge "$D/judge.py" --out out/fries
cd out/fries
export ANDROID_SERIAL=emulator-5592  # replace with your test serial
python3 setup.py prepare
python3 setup.py init --offline
# Open McDonald's and tap + next to French fries trio once.
python3 evaluator.py --save after.json
python3 evaluator.py --replay after.json
# Optional reset for a new episode. This clears all selected test apps.
python3 setup.py init --offline --reset
python3 setup.py stop
```

`prepare` caches inputs and builds the client without starting services. `init` installs the APK, creates the MongoDB, Node and Nginx containers, checks login and renderer readiness, and records an instance ID. `--reset` starts with the pinned data again. A concurrent second Meituan run needs a different emulator. Other apps can share the device within one selection.

**Run `stop` before discarding the output directory.** Use the same `--serial` and `--state-dir` used for initialization. It removes only this instance's forwarding rule, containers, anonymous volumes and networks. Shared images and the build cache remain. It can be repeated. If the test device is already gone, the host stack can still be released. Saved evidence can be graded offline even after shutdown. Live scoring requires the paired backend.

在原导出目录用相同设备编号、相同状态目录执行 `python3 setup.py stop`，再关闭模拟器。它只释放该实例的后端、数据卷、网络和对应的 ADB 转发，不会卸载应用，也不会清空 Docker 里的其他项目。每次 `init --reset` 都会重置整组所选测试应用，并替换本轮的美团后端。请在重置前保存需要复判的证据。

## Grading limits · 判分边界

- `before['gma/meituan']` and `after['gma/meituan']` contain `user_id`, `restaurants`, `categories`, `foods`, `orders`, `cart` and the backend's `epoch`. Each cart line identifies the owner, restaurant, SKU, name, quantity (`num`) and price. Compare the full cart and check for additional orders. No custom `observe` field is required.
- [GMA's pinned seeds](https://github.com/Tongyi-Zhiwen/GMA/tree/a590450a2c0cecac7fd8fa90b2dc7f05842f42db/src/gma/apps/seed_data/mall_meituan) provide 70 restaurants, 104 categories and 229 food entries. The adapter uses these records in place of the nine-restaurant database bundled with the deployment. It also caches the pictures locally and uses fixed fallback routing estimates.
- The upstream GUI saves the cart in Web Storage. The adapter synchronizes changes to one MongoDB document, validates restaurant and SKU IDs and restores the cart on page load. The evaluator reads the database without logging in or changing the cart. A missing backend, mismatched run or disconnected ADB mapping invalidates the live evidence.
- This is a local adaptation of [GMA's web client](https://github.com/Tongyi-Zhiwen/GMA/blob/a590450a2c0cecac7fd8fa90b2dc7f05842f42db/src/gma/tasks/base.py#L684-L987) and [service setup](https://github.com/Tongyi-Zhiwen/GMA/blob/a590450a2c0cecac7fd8fa90b2dc7f05842f42db/src/gma/apps/offline_webapps.py#L3265-L3356). The cart tests do not establish real travel times, checkout, payment, all GMA tasks or parity with the whole VM.

购物车是本项目补充的同步能力。网页操作仍通过原有购物车控件完成，判分直接读实例自己的 MongoDB。已验证的范围是指定商家、商品规格、数量以及订单数没有增加。配送距离和时间使用离线回退值，不能据此设计真实路线题。未验证支付、真实下单或完整 GMA 任务集。
