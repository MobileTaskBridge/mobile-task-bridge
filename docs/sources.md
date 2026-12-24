# Sources and version coverage · 来源与版本覆盖

[Home](../README.md) · [中文首页](../README.zh-CN.md) · [Adapters](adapters.md) · [Examples by source](source-examples.md) · [Usage terms](../NOTICE.md)

The catalog groups implementations by app name. Select an exact `source/id` when the build matters. The counts below are versions, including benchmark-specific builds of other projects. `used_by` describes reuse. `distribution` identifies where the installable package comes from. In the local UI, click a source logo to open the corresponding paper, repository and resource links.

同一应用可能有多个实现。下面按目录条目的来源统计版本。开源应用的原项目、复用它的环境和安装包渠道分开记录。系统组件和开源客户端是否可用取决于具体版本。某项仅收录时，可用 `python3 -m mtb show 实现ID` 查看缺失条件和其他同名实现。

| Catalog source · 来源 | Versions | Setup | Project resources · 链接 | Integration and limits · 接入与限制 |
| --- | ---: | ---: | --- | --- |
| ScaleWoB | 93 | 93 | [Paper](https://arxiv.org/abs/2605.25160) · [Code](https://github.com/ScaleWoB/ScaleWoB) · [Home](https://scalewob.github.io/) | Official mobile pages frozen locally. 93 mobile entries from 101 total. Three desktop and five vehicle interfaces are excluded. Check permitted use and CDN access. |
| MobileGym++ | 63 | 63 | [Paper](https://arxiv.org/abs/2610.14157) · [Code](https://github.com/OpenMobile2/MobileGym-plusplus) · [Home](https://os-copilot.github.io/OpenMobile2-Home/) · [Data](https://huggingface.co/datasets/OpenMobile-2/OpenMobile-Data-v2) | Single-app WebView with shared OS code. Check app state and OS providers, especially for SMS. |
| MobileGym | 27 | 27 | [Paper](https://arxiv.org/abs/2605.26114) · [Code](https://github.com/Purewhiter/mobilegym) · [Home](https://mobilegym.dev/) · [Data](https://github.com/Purewhiter/mobilegym/releases/tag/data-v0.1.0) | WebView from a pinned checkout. Initial records and supported actions can differ across versions. |
| FoldMobileGym | 37 | 37 | [Code](https://github.com/NaiboWang/FoldMobileGym) · [Home](https://naibowang.github.io/FoldMobileGym/) · [Data](https://github.com/NaiboWang/FoldMobileGym/tree/main/tasks) | Local build. Some app modules require explicit registration in the temporary build. |
| Trace2World | 50 | 0 | [Paper](https://arxiv.org/abs/2610.30792) · [Code](https://github.com/Tongyi-MAI/trace2app) · [Home](https://tongyi-mai.github.io/trace2app/) · [Data](https://huggingface.co/datasets/LEONW24/Trace2World) | Manual approval required. The [pinned release index](https://huggingface.co/datasets/LEONW24/Trace2World/tree/cc6576bc705e4c46ea862b4c4705a7bec2f24bdb/environments) lists 20 of the 50 showcased apps. Each task runs in an isolated browser session. |
| MAI-Gym | 49 | 42 | [Paper](https://arxiv.org/abs/2610.20939) · [Code](https://github.com/Tongyi-MAI/MAI-Gym) · [Home](https://tongyi-mai.github.io/MAI-Gym/) · [Data](https://github.com/Tongyi-MAI/MAI-Gym/tree/main/resources/novel-apps) | 42 WebViews with state or event evidence. Seven showcase entries lack a setup plan. |
| AppSim | 17 | 17 | [Paper](https://arxiv.org/abs/2609.07712) · [Code](https://github.com/Acrab-Agentic-Labs/AppSim) · [Home](https://acrab-agentic-labs.github.io/AppSim/) · [Data](https://github.com/Acrab-Agentic-Labs/AppSim/tree/main/src/appsim/tasks) | Developer APKs. Inspect the selected app’s readable JSON before writing a judge. |
| PhoneWorld | 34 | 34 | [Paper](https://arxiv.org/abs/2605.29486) · [Code](https://github.com/EthanLeo-LYX/PhoneWorld) · [Data](https://huggingface.co/datasets/EthanLeoLYX/PhoneWorld-APKs) | Build the research source locally. Non-commercial academic research conditions apply. |
| DigiWorld | 15 | 15 | [Code](https://github.com/facebookresearch/digiworld) · [Data](https://github.com/facebookresearch/digiworld/tree/main/digiworld/digiworld/scenarios) | APK with optional preset sessions. Read only supported database fields. |
| GMA | 21 | 5 | [Paper](https://arxiv.org/abs/2608.27477) · [Code](https://github.com/Tongyi-Zhiwen/GMA) · [Data](https://modelscope.cn/datasets/StephenZhu0218/GMA) | [Meituan, Mall, Travel, Heima Dianping and XiaoShiLiu](gma.md) each run in an Android WebView with a dedicated local Docker backend. The other 16 GMA versions are listed for reference. |
| MobileWorld | 15 | 2 | [Paper](https://arxiv.org/abs/2512.19432) · [Code](https://github.com/Tongyi-MAI/MobileWorld) · [Home](https://tongyi-mai.github.io/MobileWorld/) · [Data](https://huggingface.co/datasets/Tongyi-MAI/MobileWorld) | [Mail](../examples/mobileworld-mail/README.md) uses the pinned APK. [Taodian](taodian.md) builds a WebView from source. No full image required. |
| F-Droid | 63 | 63 | [Code](https://gitlab.com/fdroid/fdroiddata) · [Home](https://f-droid.org/en/) · [Data](https://f-droid.org/en/packages/) | Open-source clients with pinned APKs. Check first-launch prompts, device ABI and external service needs. |
| Upstream | 16 | 14 | [By app](../mtb/data/catalog.json) | Independent clients and upstream releases. Two references lack a supported APK. |
| Android system | 1 | 0 | [Home](https://www.android.com/) | Environment-dependent system app. Availability on a stock image does not imply a reproducible task. |
| Mobile Task Bridge | 1 | 1 | [SMS Tables · 行信](../examples/cases/sms/registry/local/sms-tables/site) | Built for this project. Preview locally or build an offline Android WebView with synthetic messages. [Reuse instructions](local-web.md#sms-tables--行信) |

## Interpreting the numbers · 如何理解数量

- 502 versions cover 305 grouped names. 352 entries are mock apps, 88 open-source app implementations and 62 system components. These categories describe provenance and include variants within environments.
- 413 Android setup plans include 280 direct retrieval or build plans, five local Docker deployments, 93 official web snapshots, 34 research source builds and one app bundled with Mobile Task Bridge. A plan can still require dependencies, permission or upstream availability.
- 89 entries have no standalone plan. These include 50 access-dependent environments, 29 image-based implementations, seven showcase items, two missing APKs and one system component.
- For 31 versions, at least one task has passed a positive test and failed negative controls on Android. This only covers the tested behavior. See the [examples by source](source-examples.md) for the evidence each adapter reads.
- 15 个来源共提供 502 个版本，按应用名归为 305 组。其中 352 个是模拟应用版本，88 个是开源应用版本，62 个是系统组件。413 个版本有初始化方案，包括项目自带的行信和需要本地 Docker 的 5 个 GMA 版本。另有 89 个版本仅收录。
- 31 个版本至少有一道任务在 Android 上通过了正反例检查。这个数字按应用版本统计，和案例数量分开计算。新任务仍需核实所需功能、判分条件和重置结果。详见[来源适配指南](adapters.md)。

## Link checks · 链接检查

On 23 December 2026, 57 distinct source links and 233 distinct preview URLs returned a response after retries. A response can be an index, project page or screenshot. It does not establish an interactive preview or an installation. Of 58 historical image digests, 57 matched. [Grit’s upstream screenshot changed](../mtb/data/preview-changes.json). Its default preview now opens the project entry and the alternate image is labeled as updated. The pinned APK was left unchanged.

2026 年 12 月 23 日复查时，57 个不同的来源链接均可访问。233 个预览地址中有 26 个首次未成功，重试后均返回 HTTP 200。Grit 的预览图与历史摘要不一致，默认打开项目资料页。页面有响应无法证明界面功能完整或安装包可下载。来源条款和内容可能随时变化。

Inspect [source metadata](../mtb/data/sources.json), [app provenance](../mtb/data/catalog.json), [installation locks](../mtb/data/drivers.json) and [recorded observations](../mtb/data/verified.json). From a full checkout, `python3 tools/check_previews.py` requests the public preview URLs and reports image digest differences. It does not run in offline CI.
