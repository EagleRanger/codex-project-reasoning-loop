---
name: codex-chat-handoff
description: Coordinate bounded cross-chat work in one project, including dispatch, receipt, first-action evidence, rework, and verified return with a deduplicating local ledger. Use when handing an explicitly authorized task to an existing chat, not for ordinary follow-up or unattended messaging.
---

# 跨对话交接

用项目现有的管理、执行和校审角色。管理方决定对象、版本与验收标准；执行方只做获准动作；校审方报告验收或正式退修。角色名、消息、账本和 Skill 都不会授予额外权限。项目方法另见同仓库的 `project-reasoning-loop`，本 Skill 单独可运行。

1. **准备**：从本轮用户和实际项目读回授权、现有目标对话、对象版本、允许动作、验收和停步条件。给原事项一个稳定编号；先 `add` 登记，再由获准的发送方使用宿主原生工具发送同号。登记不等于送达。
2. **确认**：从目标实际收件回合核对来源、目标、任务号和正文指纹，登记 `receive`。工具超时或只有发端确认时保留原单待核，不重发、不另起对话。
3. **执行**：收件方先处理或保护现有动作；仅在原工作交付或空闲时 `take`。只有返回 `task` 才开工。第一次实际动作后 `started`；中断用 `resume` 接同一编号、先核副作用。仅运行排序助手不会插单或开工。
4. **交还**：`done` 记录真实结果和证据，发方用 `status` 读回。校审确认需返修时以 `rework` 结算旧单，再用新稳定编号及 `previous` 引用它，明确新输入版本；不改旧单正文，也不重复领取。

读 [接入与试跑](references/adapter.md) 获取命令、示例数据和宿主边界。脚本只写接收方选定的本地项目账本，无网络、无自动唤醒、无 CAD 或其他应用的操作接口。

若新要求影响后续工序，按现有清单确定最早受影响步骤，先保留可复用成果。等待、复工或角色变化时先[按原回合核收](references/readback.md)。可选 `scripts/readback.cjs` 仅比较证据。两个组件可按[同号示例](references/loop-handoff-example.md)独立使用。
