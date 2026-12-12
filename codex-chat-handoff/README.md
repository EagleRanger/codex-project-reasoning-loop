# codex-chat-handoff

## handoff-v1.1.0 · 按依赖交接与只读核收

原 SQLite 账本和领取接口保持不变。排序器增加后续依赖定位，`upcoming` 可选。指定后续工序时，调用方需识别 `before_step`。修改当前步骤产物也要核对版本。新增只读证据比对，区分用户直派、委托和协调方独立核收。两个 Skill 可以单独安装。

仅处理本地显式提供的证据，不提供云端监听、网络发送、身份认证、跨机账本同步或业务验收。

### English

Find the earliest affected step and reconcile normalized return evidence offline. Existing ledger commands remain available. Integrators using `upcoming` should handle `before_step`. Verification does not send, consume or approve work.

解压后保留 `codex-chat-handoff` 整个目录。账本需带 `node:sqlite` 的 Node.js，已测 Node 24。进入目录后可用 `python -B verify_distribution.py` 校验发行文件，再用 `node --test scripts/handoff.test.cjs scripts/readback.test.cjs` 隔离复测。升级前备份原版和项目私有账本，勿复制生产数据到源码目录。

[使用入口](SKILL.md) · [交接示例](references/loop-handoff-example.md) · [回读与独立核收](references/readback.md)
