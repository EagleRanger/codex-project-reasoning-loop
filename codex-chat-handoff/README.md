# Codex 与 Dot 跨对话交接 · 1.2.0

把任务正文交给指定的已有对话，保留原来的工作断点，再按原号找回结果。支持 Codex 本机对话互传、Codex 发给 Dot、Dot 发回本机。沿用各自的模型和权限。

[下载独立 ZIP](../downloads/codex-chat-handoff-v1.2.0.zip) · [校验值](../downloads/codex-chat-handoff-v1.2.0.zip.sha256) · [原生对接](references/native.md) · [Skill 入口](SKILL.md)

如果这份工具有帮助，欢迎给[项目](https://github.com/EagleRanger/codex-project-reasoning-loop)点 Star。

## 使用

1. 解压后将整个 `codex-chat-handoff` 目录放到宿主的 Skills 目录，例如 `~/.codex/skills/`。升级前备份旧目录，保留项目私有账本。让宿主重新发现 Skill。Dot 端按其支持的方式加载，不会因本机安装而自动同步。
2. 在具备原生对话工具和相应权限的对话里说“把这份 R1 差异清单发给 Dot 里的项目校审，核对后把意见带回来”。也可以说“发给本机执行对话，先确认文件可读，不修改”。收件方即使未安装也能按正文回应。
3. 核对接收回合与实质答复。已受理、已收到、已开工和已验收是不同状态。没有原生发送入口时，安装本包不会新增接口或解除审批。

## 独立校验

在干净的技能目录中执行以下命令。校验清单需要 Python 3，脚本和离线测试使用 Node.js 24，无需 npm 安装。

~~~sh
python -B verify_distribution.py
node --test scripts/handoff.test.cjs scripts/readback.test.cjs scripts/native.test.cjs
~~~

1.2.0 新增原生发送参数、收件回合核对、同一任务防重、混合来件识别和失败处理。旧 SQLite 账本、按依赖排序、退修与只读核收接口保留。无需安装整个项目管理框架。无常驻进程、云端监听、跨机数据库同步或无人值守唤醒保证。收发依赖宿主原生工具，离线测试不调用真实对话。

## English

Use existing Codex and Dot conversations to delegate a scoped task and check the exact reply. The host supplies transport and authorization. Local scripts prepare a single request, compare native evidence and retain private deduplication records. The optional project ledger works separately.
