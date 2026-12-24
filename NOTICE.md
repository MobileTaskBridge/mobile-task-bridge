# Data sources and licensing · 数据来源与分发边界

Copyright © 2026 Mobile Task Bridge contributors. The [MIT License](LICENSE) applies only to original Mobile Task Bridge code that the contributors have the right to license. Third-party code, apps, datasets, task content, images, screenshots, trademarks, upstream metadata and external research materials retain their respective terms. A catalog entry or successful download does not confer permission to redistribute it or use it for training. Review each source and any custom judges, patches or initial data before sharing generated files.

[MIT 许可](LICENSE)仅适用于贡献者有权授权的 Mobile Task Bridge 自有代码。第三方代码、应用、数据集、题目、图片、截图、商标、上游元数据和外部研究材料仍按各自条件使用。本许可不覆盖上游资源，亦不代替获取、修改、训练或再分发所需的授权。

[Sources · 来源与限制](docs/sources.md) · [Adapter guide · 接入与判分](docs/adapters.md) · [Catalog · 逐应用出处](mtb/data/catalog.json) · [Validation · 验证范围](docs/validation.md)

应用与项目名称用于标明对应实现。模拟界面和数据来自各上游项目。目录记录的演示链接、资源地址和固定版本只用于查找与复现，未声明与相关品牌存在合作或获得其认可。

## 初版包含什么

- 本地目录、适配代码、构建模板、示例规则与去除设备原始内容的验证摘要。公开源码另附测试和工具。
- [安装方案](mtb/data/drivers.json)记录上游下载地址、版本、校验值、包名与支持的查询。MAI-Gym 保存[题号和判分特征](mtb/data/mai-tasks.json)。MobileGym++ 保存[单应用清单](mtb/data/mobilegym-files.json)，支付宝另存[源码清单](mtb/data/alipay-files.json)和 [npm 依赖锁](mtb/templates/alipay/package-lock.json)。
- 导出的两个脚本包括选中方案的元数据、本地运行代码、必要的构建模板与判分规则。使用 `--judge` 时还会包含用户提供的函数。请在分享前检查任务、参数和函数中是否含有不应公开的内容。

## Published cases · 实测案例

The [34 case reports](examples/README.md#cases) summarize checks without publishing raw device captures. We provide script pairs for 27 cases. The other 7 depend on inputs excluded from this release, including private patches or audio. The [case inputs](examples/cases) include short excerpts used to locate changes in MobileGym++ and MAI-Gym files. Those excerpts retain their upstream terms. Contributors wrote [SMS Tables](examples/cases/sms/registry/local/sms-tables/site) for the `sms` case. This offline mock app uses synthetic messages. The catalog entry `mtb/sms-tables` and the `sms` case use the same source files.

[34 个实测案例](examples/README.md#cases)均提供脱敏后的验证摘要，不公开原始设备快照。其中 27 个可以下载脚本，另外 7 个用到了未随项目发布的补丁、音频等材料，只提供报告。[案例构建输入](examples/cases)中用于定位补丁的 MobileGym++ 和 MAI-Gym 原文片段仍按各自上游条款使用。[行信](examples/cases/sms/registry/local/sms-tables/site)是项目贡献者为 `sms` 案例编写的本地模拟应用，使用合成短信离线运行。目录中的 `mtb/sms-tables` 和 `sms` 案例共用仓库内的源码，无需另备应用。

## 在使用者的主机获取什么

| 来源 | 运行时输入 |
| --- | --- |
| [MobileWorld Mail](https://github.com/nrgao/mail_fork/tree/545355b4feab53893c30ea968036d6800a4006a0/Mail) | 按摘要从子模块下载原 APK。固定提交没有单独的许可文件，另见后续[许可说明](https://github.com/nrgao/mail_fork/blob/2bc17b0d8e89c47ad16a0efbc0517550be8d3c51/Mail/LICENSE.txt)。本项目不分发 APK。 |
| [MobileWorld 淘店](https://github.com/qykong/mall_fork/tree/a2f25aaf3907946ebc8a093bfab1f4c974675eff) | 本机下载并调整 H5 的宿主配置与购物车初始化，保留构建锁。使用前查看[上游用途说明](https://github.com/qykong/mall_fork/blob/a2f25aaf3907946ebc8a093bfab1f4c974675eff/README.md#L9)与[许可文件](https://github.com/qykong/mall_fork/blob/a2f25aaf3907946ebc8a093bfab1f4c974675eff/LICENSE)。 |
| [GMA](https://github.com/Tongyi-Zhiwen/GMA/tree/a590450a2c0cecac7fd8fa90b2dc7f05842f42db) | [美团、商城、旅行、黑马点评和小石榴](docs/gma.md)按需从固定的上游镜像和代码仓库获取部署包、WebView 模板、初始数据与相关素材。第三方资源各自适用其上游条件。本项目不分发这些部署包、镜像、数据、素材或生成的 APK。 |
| [MongoDB](https://hub.docker.com/_/mongo) · [RabbitMQ](https://hub.docker.com/_/rabbitmq) | 在 ARM64 Docker 主机上，Travel 的 MongoDB 7.0.32 和 Mall 的 RabbitMQ 3.9.29 使用同版本的官方 ARM64 镜像，按摘要锁定并在使用者本机获取。 |
| [MAI-Gym](https://github.com/Tongyi-MAI/MAI-Gym/tree/cd7b34ee452c1812075ed19bb746f165a22ad0c9) | 固定版本的页面、题库、轨迹脚本和 Python 判分器。准备后会在 WebView 或主机执行相应代码 |
| [AndroidWorld](https://github.com/google-research/android_world/blob/55ddaf5edc6f6c25673aed343907d5b9dca66f84/android_world/env/setup_device/apps.py) | 上游公开 APK，按各自项目许可和发行条件使用。这里不分发安装包。另见 [AnyAppBench 项目引用](https://github.com/AnyAppBench/AnyAppBench-Code/blob/b4b62f25c6636cb5bfcd9938d3766b1d27850efa/benchmark/app_generalization_profiles.py) |
| [MobileGym++](https://github.com/OpenMobile2/MobileGym-plusplus/tree/2a5d792f64fecec9b6321f23265a1bddf324fec0) | 目标应用与共享 OS 等源码、锁定的 npm 依赖，可同时使用本地源码目录 |
| [AppSim](https://acrab-agentic-labs.github.io/AppSim/) | 各模拟应用独立发布的 APK |
| [DigiWorld](https://github.com/facebookresearch/digiworld) | 发布的 APK、按需获取的默认会话资源 |
| [ScaleWoB](https://scalewob.github.io/#/environments) | 官方移动网页按需下载、核对、冻结并独立打包。请确认可本地保存所选网页和素材。 |

应用安装包、完整上游工程、网页资源包、依赖缓存、测试签名密钥和原始设备快照均不随初版分发。运行时文件保存在本机，见[缓存和设备说明](docs/running.md)。哈希用于检查版本一致性，仍需审阅来源、运行环境以及各上游的适用条款。

导出脚本还可能包含 `--initializer` 指定的主机代码与初始数据、已选本地补丁、`--local-app` 的全部指定资源和自定义判分代码。打包、分享或用于训练前，请分别核对所选来源的条件并检查导出内容。

## Code, data and screenshots

The reviewed PNGs under `docs/images` show this project's own prompt dialog. The videos and covers in `site/demo` illustrate the `prices@1` workflow. The Android run is a scripted reconstruction and the pull request and merge are simulated. The English version includes synthetic narration. No upstream screenshots, APKs, full app sources, caches, signing keys or raw device observations are included in the public distribution. Upstream views open on their providers’ sites. Prepare and run tasks only with the required permissions. Task outputs can contain your original request, custom Python, patches, synthetic records and local web files.

- [MAI-Gym](https://github.com/Tongyi-MAI/MAI-Gym/blob/cd7b34ee452c1812075ed19bb746f165a22ad0c9/LICENSE), [MobileGym++](https://github.com/OpenMobile2/MobileGym-plusplus/blob/2a5d792f64fecec9b6321f23265a1bddf324fec0/LICENSE) and [DigiWorld](https://github.com/facebookresearch/digiworld/blob/2c1e0d5e63307c34ed3615106320a6fc107b3e0b/LICENSE) have upstream code licenses. Check the terms for any separately hosted apps, releases, content and datasets.
- For [AppSim](https://github.com/Acrab-Agentic-Labs/AppSim), follow the provider link for each specific app release. The catalog points to the upstream assets. Check access, permitted use and redistribution individually.
- For local edits and new apps, keep the applicable upstream terms, attribution and any modification notices with your work. Review the contents before sharing scripts or training data.

## Independently installed Android clients

[App records](mtb/data/catalog.json) and [install plans](mtb/data/drivers.json) identify package versions, licenses, source repositories and upstream screenshot links from the [F-Droid repository](https://f-droid.org/en/). The package-specific terms apply. The local script checks the pinned file digest for the official endpoint and its mirror. No binary is bundled. [PhoneBench](https://arxiv.org/html/2611.41383v1) motivates six client roles. Service implementations, test accounts and benchmark tasks are separate.

## PhoneWorld Research Source Edition

The local builder retrieves verified files for the selected app or reads a local [source checkout](https://github.com/EthanLeo-LYX/PhoneWorld/tree/7d3868adf4163aebb9a3f51babc124a81994d729/apps_source). The [PhoneWorld Research License](https://github.com/EthanLeo-LYX/PhoneWorld/blob/7d3868adf4163aebb9a3f51babc124a81994d729/LICENSE) limits use to non-commercial academic research and restricts redistribution of APKs and associated binaries. Cite the [PhoneWorld paper](https://arxiv.org/abs/2605.29486) when using these environments. Our [download checks](docs/running.md#phoneworld-research-source-edition) cover retrieval and reuse. The [build notes](docs/adapters.md#phoneworld-研究源码版) identify the compatibility edits and initialization changes. Results from local builds do not constitute official PhoneWorld benchmark scores.

## MobileGym and FoldMobileGym

[MobileGym notice](https://github.com/Purewhiter/mobilegym/blob/5fbd3f34be0e9780ae4b1e9d5089963ddbd05d38/NOTICE) and [FoldMobileGym notice](https://github.com/NaiboWang/FoldMobileGym/blob/4cdd31e69cadbea019159c918104810f07650691/NOTICE) describe Apache-2.0 software and separate data terms. Consult each project's [MobileGym data license](https://github.com/Purewhiter/mobilegym/blob/5fbd3f34be0e9780ae4b1e9d5089963ddbd05d38/LICENSE-DATA) and [FoldMobileGym data license](https://github.com/NaiboWang/FoldMobileGym/blob/4cdd31e69cadbea019159c918104810f07650691/foldmobilegym/LICENSE-DATA) before use. Covered data carries CC BY-NC 4.0 terms. Other third-party materials retain their own terms. Public inputs describe how the builder obtains files. This label grants no rights to commercial use, redistribution or training.

本仓库保存[原版](mtb/data/mobilegym-extra.json)和 [Fold 版](mtb/data/foldmobilegym-extra.json)的路径与校验值。构建时下载指定源文件或读取自备源码。独立包使用本地入口和观察脚本，部分 Fold 模块在临时构建副本中单独启用。请分别核对代码、数据与第三方资源条款。

The three optional Theme Store builds use a [pinned subset](mtb/data/theme-files.json) of the [MobileGym data release](https://github.com/Purewhiter/mobilegym/releases/tag/data-v0.1.0) served from [MobileGym’s CDN](https://cdn.mobilegym.dev/themes/manifest.json). Only URLs, sizes and hashes are stored here. The setup script downloads the unmodified manifest, available preview images and wallpapers for isolated local use. See the [data license](https://github.com/Purewhiter/mobilegym/blob/5fbd3f34be0e9780ae4b1e9d5089963ddbd05d38/LICENSE-DATA), [disclaimer](https://github.com/Purewhiter/mobilegym/blob/5fbd3f34be0e9780ae4b1e9d5089963ddbd05d38/DISCLAIMER.md) and the [scope of the audit](docs/adapters.md#三个版本的主题商店).

三个主题商店仅在选中时才下载 MobileGym 的素材。项目保留文件清单及校验值，未分发素材。使用前请核对非商业数据条款和第三方权利，勿将本地生成的含素材安装包当作可自由分发的项目资产。

## Community contributions · 社区投稿

Each contribution records its author, license and dependencies. Review the manifest, source files and upstream terms before reuse. A registration or testing label does not grant rights to third-party code, data, artwork, app packages or screenshots. Keep upstream downloads separate. See [the contribution guide](docs/community.md).

每份投稿单独记录署名、许可和依赖。收录和验证标签不代表第三方代码、数据、图像、安装包或截图已获授权。请按上游要求自行获取相应资源。

## Developer releases

[App records](mtb/data/catalog.json) link to developer releases. The [install plans](mtb/data/drivers.json) pin APK hashes. The package, signer, terms and distribution channel all matter when updating them. Proton Calendar uses a rolling official URL with a fixed digest. A provider can change its download without changing the URL. Review the replacement independently before updating any pin.

开发者发布包和 F-Droid 归档包分开核对。即便包名与版本号相同，签名和内容也可能不同。请按逐项许可和服务条款使用。

## ScaleWoB official pages

The [official directory](https://scalewob.github.io/#/environments) identifies the environments. The builder fetches the selected app from the official content service, verifies [page hashes](mtb/data/scale-pages.json) and [presentation libraries](mtb/data/scale-libraries.json), and caches a private WebView build. Optional images have separate [digests](mtb/data/scale-media.json). You can also point the builder at a matching authorized local directory. Check that you may store and use these materials. Public access alone does not establish permission to redistribute pages, third-party scripts, fonts, media or generated APKs.

本仓库不提供 ScaleWoB 的独立网页、任务正文、图片或成品安装包。使用前请核实来源、品牌及第三方资源的使用范围。保留本地缓存与导出证据时也请注意隐私。见[下载、证书与复现说明](docs/adapters.md#scalewob-独立网页)。
