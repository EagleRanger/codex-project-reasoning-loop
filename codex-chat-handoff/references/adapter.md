# 接入与试跑

## 安装

解压后把 `codex-chat-handoff/` 文件夹放入支持 `SKILL.md` 的宿主 Skill 目录，开新对话调用它。需要带 `node:sqlite` 的 Node.js（已用 Node 24 验证）。运行 `node --test scripts/handoff.test.cjs` 可用合成数据复测，不会启动应用或发送消息。

同项目各角色应指向同一个**项目私有本地 SQLite 文件**。路径绝不能指向生产旧账本、源代码仓库、同步盘或网络共享卷。先在项目合同中把逻辑角色（如 `planner`、`worker`）绑定到实际已授权的对话。角色通过命令传入，只供防误操作，不是身份认证；有账本写权的本机进程可改数据。保留原生授权、宿主 ACL 和独立校审。内容和证据可能含项目资料，不上传数据库或其 WAL。

## CLI

从 Skill 目录运行 `node scripts/handoff.cjs <命令> <项目账本绝对路径> <本人角色> [输入JSON文件]`。未给文件时从 stdin 读 UTF-8 JSON；每次返回 JSON，拒绝会非零退出。以下为输入示例（换成真实证据，不能把示例当验收）：

| 命令 | 调用角色 | 输入 |
|---|---|---|
| `add` | 项目派单角色 | `{"target":"worker","key":"review-01","title":"核对A图","task":"对象 A 图 / R1；只核对，返回标注清单；输入变更即停止"}` |
| `status` | 双方 | `{"id":"原单返回的 id"}` |
| `receive` | 目标角色 | `{"id":"原单 id","digest":"目标回合核对的完整 digest","evidence":"目标原生收件记录位置"}` |
| `take` | 目标角色 | `{"id":"原单 id","evidence":"原工作已交付或空闲的依据"}` |
| `resume` | 目标角色 | `{"id":"原单 id","runId":"领取时生成的执行号","evidence":"原执行已停与已核副作用的依据"}` |
| `started` | 目标角色 | `{"id":"原单 id","runId":"执行号","evidence":"首次已完成动作的文件或工具证据"}` |
| `done` | 目标角色 | `{"id":"原单 id","runId":"执行号","outcome":"accepted","evidence":"同版验收和结果位置"}` |
| `cancel` | 交接双方 | `{"id":"原单 id","evidence":"用户撤回未领事项的依据"}` |

`done` 的结果为 `accepted`、`rework` 或 `blocked`。遇到暂时等待、仍可继续时保留原单，不填 `done`。正式退修由实际校审结果驱动，旧单 `outcome=rework` 后新增一个同方向、带 `previous:旧单ID` 的新编号。已结算的同号只读回回执，第一份收件/开工/完成证据保留。身份、版本或目标不是同一个就不能沿旧单覆盖。

### 传输与依赖

发件方跟随宿主当前提供的原生聊天发送能力。若有 Codex 桌面 `send_message_to_thread`，仅在用户授权该目标时调用；发送正文包含原 ID、digest、对象版本、许可范围和验收位置，不把参数中的路径当权限。无法使用原生发送时，可由用户把同一封包交给目标对话；并不需要重写账本脚本。两端不是同一个可访问的本地账本时，本版本不提供同步。原生自动唤醒、其他应用发件适配、宿主日志采集和角色权限验证不随包发布。

需要判断能否处理同版更正时，运行 `node scripts/handoff_order.cjs`，通过 stdin 给 `{context,items}`。其中 `context` 需要 `work,step,resume,scope,version,reads,produces,safe`，可带 `waitingFor,inFlight,paused`；每项是 `{id,relation:{scope,version,changes,requires,replyTo}}`。输出 `before`、`before_step`、`after`、`verify`、`wait` 或 `next_safe_point`。这只决定下一动作候选，并不改账本、强行抢占或解锁。目标方先真实保存/释放原动作，保留返回点和原输入版，核新版再续接；普通 FIFO 领取不跳过在办事项。

按需在 `context.upcoming` 传后续工序数组，每项为 `{step,reads,produces}`。同版修改只影响后续工序时，`before_step` 指向首个受影响的 `beforeStep`。先完成当前有效动作，重新核依赖和版次，再从返回点接回。修改当前产物也需核对，遇到暂停、在途或版本冲突先保留现场。排序器只提供建议，不能解除写入锁或替换项目授权。
