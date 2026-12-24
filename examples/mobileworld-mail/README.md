# MobileWorld Mail · 最后一封回信

> Find the code in Case Lab’s “Bridge check” email. Send it back to the sender with the subject “RE: Bridge check”. Put only the code in the body and leave out attachments. This should be your most recent outgoing message.

[Selection](selection.json) uses the [Mail APK](https://github.com/nrgao/mail_fork/blob/545355b4feab53893c30ea968036d6800a4006a0/Mail/app-release.apk) pinned by [MobileWorld](https://github.com/Tongyi-MAI/MobileWorld/blob/037938836d96cde6923da7052f1b529e2e5eb451/.gitmodules). Setup downloads and checks the original APK and provides two synthetic inbox messages. Sending only produces a local record. The [judge](judge.py) derives the code from the matching message and checks the **latest** outgoing recipient, subject, body and absence of attachments. Composing a new matching message also counts. A previous misdirected message or a duplicate cannot be ruled out.

在 Case Lab 发来的「Bridge check」邮件里找到验证码，发回给发件人。最后一封发出的邮件应以「RE: Bridge check」为主题，正文只写验证码，不要附带文件。模拟邮箱只会在本机留下发送记录。判分看最后一封邮件的内容，不限定点击回复还是新建邮件，无法判断此前是否发错或重复发送。

## Run · 运行

Start a [dedicated emulator](../../docs/running.md). From the repository root, replace the example serial with your own test device.

```sh
D=examples/mobileworld-mail
python3 -m mtb export --selection "$D/selection.json" --judge "$D/judge.py" --out out/mobileworld-mail
cd out/mobileworld-mail
export ANDROID_SERIAL=emulator-5592
python3 setup.py prepare
python3 setup.py init --offline
python3 evaluator.py --save untouched.json
```

未操作时得到 `fail`，退出码为 1。先用另一封邮件里的旧验证码试一次，等发送弹窗消失后保存结果。重置后用目标邮件里的验证码再做一次。请在专用模拟器中操作，`--reset` 会清除所选应用的测试数据。

```sh
# Send the old code from “Older notice” in a reply to “Bridge check”.
python3 evaluator.py --save wrong.json
python3 setup.py init --offline --reset
# Reply to “Bridge check” with its own code.
python3 evaluator.py --save correct.json
python3 evaluator.py --replay correct.json
python3 setup.py init --offline --reset
python3 evaluator.py --save reset.json
```

Expect `fail`, `pass`, `pass` and `fail`. Each `--save` needs a new filename. Keep captures private, as they contain the synthetic inbox and most recent outgoing message.

## Evidence · 可用证据

- `app.mails` is the fixed input from `state.json`. Reading a message in the GUI does not change this evidence. 这里只能核对初始来信，不能验证邮件是否已读。
- `last_sent` is `null` before sending. After sending, it contains `to`, `subject`, `body` and `attachments` (names only). The [client overwrites the previous output](https://github.com/nrgao/mail_fork/blob/545355b4feab53893c30ea968036d6800a4006a0/Mail/src/screens/Compose/index.js#L145-L175). 缺失或损坏的收件箱、残留的初始发信记录、格式异常的输出都视为无效证据。请让应用自行创建 `sentEmail.json`，用 ADB 预建文件可能导致应用写入失败。
- For a different task, follow the [L1 authorization and initializer guide](../../docs/initial.md). Once approved, a trusted initializer can copy a row from `before['app']['mails']`, edit its synthetic fields, and return `ctx.seed({'mails': [row]})`. This replaces the inbox and restarts the client. 可同时传入 `username`。每封邮件需要 `headers`、纯文本 `body` 和 `status`（`read` 或 `unread`）。保留 `headers` 中的 `from`、`sender`、`to`、`subject`、`date` 和空字符串 `senderLogo`，只使用合成数据。初态不接受发信记录或真实附件。
