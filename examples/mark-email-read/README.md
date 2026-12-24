# 编写一个自定义判分器

> 把收件箱里 Liam 发来的那封征集社区快闪艺术展参展人的邮件标成已读，别改动其他邮件的已读状态。

这里展示 Coding Agent 要写的两份**源文件**。用户最终拿到的仍然是可独立运行的 `setup.py` 和 `evaluator.py`。

1. [selection.json](selection.json) 选择 `digiworld/email`，要求恢复固定默认会话。只从 `emails` 读取 ID、主题、已读标记和文件夹，邮件正文不进入判分输入。
2. [judge.py](judge.py) 使用经验证的邮件 ID 和标题前缀核对初态。先确认该信在收件箱且未读，再检查目标的读标记发生翻转，其他邮件的 ID、标题、文件夹和读标记保持。对非目标邮件的约束包含不移动、不删除和不新增。已读标记冲突或初态已满足时返回无效。
3. 只验证标记与所列字段。打开邮件和使用标为已读的菜单都可以满足要求。若用户要求实际阅读内容，还需要可观察的阅读事件或答案。

从仓库根目录导出并在专用模拟器执行。以下示例假设已经启动 [Android 测试环境](../../docs/running.md)，且序列号与示例一致。

```sh
python3 -m mtb export --selection examples/mark-email-read/selection.json --judge examples/mark-email-read/judge.py --out out/mail
cd out/mail
export ANDROID_SERIAL=emulator-5592
python3 setup.py init
python3 evaluator.py --save untouched.json
```

初次判分应为 `fail`。打开主题以 “Call for artists” 开头的那封来信。应用更新读标记后再运行下列命令。

```sh
python3 evaluator.py --save read.json
python3 evaluator.py --replay read.json
```

两次都应为 `pass`。回到项目根目录后可用 `python3 -m mtb compare out/mail/read.json` 查看本轮前后哪些字段改变。若在同一模拟器重跑，使用 `--reset` 明确同意清除该测试包的数据，另选新的保存文件名。

[应用状态摘要](../../mtb/data/verified.json) · [判分示例](judge.py) · [编写约定](../../docs/authoring.md)
