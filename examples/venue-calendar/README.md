# Plan a portfolio submission · 把投稿准备记进日历

> 今天我想准备社区快闪艺术展的投稿。帮我把 Liam 发来的征稿邮件标为已读，在今天的日历里加一条名为「Prepare portfolio」的全天日程，备注只写邮件主题里的展览场地名。别改动其他邮件的已读状态和原有日程。

Mark Liam’s call for artists as read. Add one all-day event for today called `Prepare portfolio`. Put only the venue from the email subject in the event notes. Preserve other messages and existing calendar events.

## Why this combination? · 为什么选择这个组合？

| Selection · 组合 | Inbox · 邮箱 | Calendar · 日历 | Initial condition · 初态 |
| --- | --- | --- | --- |
| [Task · 主任务](selection.json) | DigiWorld Email | MobileGym++ | The restored inbox includes Liam’s unread call for artists. 恢复预置会话后有指定未读来信。 |
| [Control · 同来源对照](plus-control.json) | MobileGym++ | MobileGym++ | The 45 default messages lack that invitation. 默认邮箱没有指定来信，判分返回 `invalid`。 |

The two selections use the same instruction, [judge](judge.py) and calendar. Only the inbox changes. This comparison applies to the pinned initial data. It does not rule out another email fixture or calendar.

这个对照固定日历、指令和判分器，只换邮箱。两组都有邮件和日历应用，差异来自指定邮件是否存在。详见[Validation · 验证范围](../../docs/validation.md#examples)。如果允许替换来信或自行写入数据，需要另做验证。

## Run · 运行

From the repository root, use a fresh [test emulator](../../docs/running.md) and its printed serial. 在仓库根目录执行，先用 `ANDROID_SERIAL` 指定专用模拟器。初始化后在收件箱中打开指定邮件，记下主题里的场地名。切到日历，点加号，打开「全天事件」并填写标题和备注，点击右上角的勾保存。

```sh
python3 -m mtb export --sample venue-calendar/selection --out out/portfolio
cd out/portfolio
python3 setup.py prepare
python3 setup.py init --offline
# Read the email in the app before switching to Calendar.
python3 setup.py open mobilegym-plusplus/calendar
# Save the event in Calendar before grading.
python3 evaluator.py --save result.json
python3 evaluator.py --replay result.json
```

For the control, export `plus-control.json` to a new folder and initialize it on a clean test emulator. The evaluator should return `invalid` with `Missing call for artists in default mailbox` before any actions. 对照使用同一判分函数，换用 `plus-control.json` 并指定新的输出目录。在干净测试设备上初始化后直接判分，初态不满足要求时退出码为 2。原始状态与邮件数据只保存在本地。

## Checks · 判分范围

- The pinned DigiWorld session identifies Liam’s message by ID. The evaluator derives the venue from the original subject and verifies the read flag. It checks message IDs, folders, subjects and read flags. The full body and the gesture used to open an email are outside its scope.
- 比较两次邮件快照，只有目标信由未读变成已读。用预置会话中核对过的 ID 和主题前缀识别来信，取原主题最后一个 ` at the ` 后面的场地名。未读取正文或验证具体点击路径。
- Today comes from the initial [Calendar state](https://github.com/OpenMobile2/MobileGym-plusplus/blob/2a5d792f64fecec9b6321f23265a1bddf324fec0/system/Calendar/state.ts). The event must start at the initial local midnight. [Calendar’s editor](https://github.com/OpenMobile2/MobileGym-plusplus/blob/2a5d792f64fecec9b6321f23265a1bddf324fec0/system/Calendar/pages/CalendarNewEventPage.tsx) saves event notes as `description`.
- “今天”以测试设备初始化时日历选中的本地零点为准。检查仅新增一条普通日程、全天开关、起止时间、标题、备注与旧日程完整性。支持全天长度为 23、24 或 25 小时的时区与日期。使用初态时间，离线复判不依赖电脑当前日期。

[Validation · 验证范围](../../docs/validation.md#examples) · [Portable tests · 单元测试](../../tests/test_venue_calendar.py) · [GUI helper · 界面回放](../../tools/venue_calendar.py) · [Authoring guide · 判分约定](../../docs/authoring.md)
