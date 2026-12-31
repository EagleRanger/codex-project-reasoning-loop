---
name: project-schedule-loop
description: Plan and continue a multi-step project with dependencies, changing priorities, acceptance checks and bounded rework. Use when a user wants automatic scheduling or a task to resume after a result, correction or interruption. Keep simple one-step requests direct.
metadata:
  version: "1.0.0"
---

# 项目自动排期与接续

先确认要交付的结果、当前项目负责人、已授权的操作和停止条件。复用原项目的计划与回执。只在缺少执行状态记录时使用本包的本地示例账本，保留同一个文件。

## 排下一步

从用户目标倒推交付验收。把可独立验证的工作写成步骤。每步有稳定标识、输入版次、验收条件和必要的前置。最后一步从使用端核完整成果。前置只表示确实依赖的输入，目标与阶段正在推进本身不阻挡子项。

- 查看 [示例计划](references/plan.json)，从此 Skill 目录执行 `python -B scripts/schedule_loop.py --plan references/plan.json`。预览不派发，不能从标题、日期、任务状态或文件正文推断授权。
- 新要求到达时先收回在途结果。变更输入或验收条件时更新对应步骤的 `revision`。依赖链重新计算，已验且不受影响的步骤复用。只调优先级时不用重做旧成果。
- 调整期间不夺走已领取的任务。变更使旧票失效时，先按原票核副作用，再决定如何处理。显式暂停时停在安全点。

## 从执行到验收

普通对话直接按上述顺序推进。有效授权内有下一步就继续，先验实物再结清。遇到可修的失败交给原执行者，携带失败例和原保护项。失败重复时先找原因，避免原样重试。只有需要人工判断、作用范围变更或真实条件未到时才交还未完项。

有程序入口时按 [接入说明](references/integration.md) 使用 `Schedule.drive` 或 `claim` 和 `record`。宿主负责身份、授权和实际操作，验收函数按原项目标准独立判断。有明确回件就按原号重读，确认收到、领取、执行、验收分别记录。交接可选用同套件的 `codex-chat-handoff`。未查明是否已经提交时，不重发。

## 验证与复盘

运行 `python -B scripts/schedule_loop.py --demo`。示例仅用临时文件，故意只检查前三行，退修补齐第四行后再交付。预期执行顺序为 `load → check → check → deliver`。四项都已核查，最终结果为 10。

完成后用 `project-reasoning-loop` 复查一次有价值的变化。改代码时按需使用 `iterative-programming`，把能暴露退化的最小反例留在项目里。没有对照证据就不宣称提速。

本包不自建后台服务、调用模型、操作桌面或修改权限。重启后由原负责人打开同一账本。跨进程自动唤醒须由宿主实现。
