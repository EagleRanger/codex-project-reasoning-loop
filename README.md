# Codex 长期项目管理与推理循环

主线 [项目 Loop](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/latest) 和配套 [跨对话交接](codex-chat-handoff/SKILL.md) 单独安装。交接包请在[版本列表](https://github.com/EagleRanger/codex-project-reasoning-loop/releases)中选择 `handoff-` 标签下的 `codex-chat-handoff` 附件。两个版本线各自保留记录。

**Codex Project Reasoning Loop · v2.0.0**

总 Loop 管可复用方法，分项目 Loop 管本项目长期事实；每个具体项目再按需要划分“项目＋执行”两层。项目经验经过验证、去标识化和审查后返回总方法，形成双向改进循环；原生任务继续负责对话、实时状态与权限。

## v2.0.0 更新

修改模块时，先找受影响的调用方，再换一种输入检验原能力。已通过的部分保留，证据不足的部分单独列出。

- [检查变更影响](project-reasoning-loop/references/improvement-review.md#impact)。合并新旧组件关系，能找回删除或改名之前的调用方。
- [运行变化测试](project-reasoning-loop/references/improvement-review.md#variations)。用重排、附加字段、资料过期、未知类型和恢复等样例，检查同类变化是否被正确处理。
- [比较修前修后](project-reasoning-loop/references/improvement-review.md)。区分已恢复、明确退化、需要判断、证据冲突和未验证。现有 v1.5 格式仍可用。
- [校验经验记录](project-reasoning-loop/scripts/validate_records.py)。识别不同标题分隔符和旧记录边界，单列未覆盖内容，避免相邻记录互相补齐缺项。

先在仓库或解压目录运行 `python -B project-reasoning-loop/scripts/review_variations.py --demo`。示例只处理合成数据。项目自己的流程调用 `run_cases` 或传入已有回执即可，不要求新增服务。

**English** · Trace affected modules across two registry revisions, then test whether behavior survives a change in representation and responds correctly to a change in conditions. Try the six offline cases with `python -B project-reasoning-loop/scripts/review_variations.py --demo`. Existing evidence files remain usable.

将内层 `project-reasoning-loop` 放入自己的 Skills 目录。现有项目继续用原记录。可选验证器需 Python 3.10 或更高版本。发行包在解压根目录运行 `python -B verify_distribution.py`，再进入内层目录运行 `python -B -m unittest discover -s scripts`。请先备份本机定制，在空目录验包。校验只核本地内容，不证明发布、实际提速或异机运行。详见[版本说明](RELEASE_NOTES.md)。

## 项目介绍 / Overview

这是一个面向 Codex 长周期项目的公开 Skill。它把“跨项目通用推理方法”和“单个项目的可执行事实”分成两层，同时复用 Codex 原生项目、任务、审批和自动化状态，避免建立第二套重复任务系统。

<!-- project-support:start -->
> 如果本项目对你或你的 AI 开发有帮助，下载使用或借鉴后，欢迎点个 [Star](https://github.com/EagleRanger/codex-project-reasoning-loop) 支持，也让更多有同类需求的人找到它。
<!-- project-support:end -->

A public Codex Skill for durable, evidence-driven iteration across long-running projects and multiple task chats.

## Why this exists

Long-running agent projects usually fail in predictable ways:

- a new task chat cannot tell which workflow is currently authoritative;
- historical discussion is mistaken for current executable truth;
- rejected approaches silently return after context loss;
- one project's technical workaround is promoted into a global rule;
- the same unchanged context is repeatedly sent through expensive model review;
- task transcripts, project state, and approval state are duplicated across files.

This Skill addresses those failures with a two-level reasoning architecture and an explicit boundary with native Codex state.

Its defining separation is: **the global Loop manages only cross-project methods; each project-specific Loop performs the actual project iteration and extracts feedback candidates; native Codex manages live task state.**

## Architecture

```text
Native Codex project and task layer
  owns transcripts, live task state, approvals, tools, and schedules;
  uses 【项目】 strategy tasks and 【执行】 run tasks as separate work surfaces
                         |
                         | reference, do not duplicate
                         v
Project-specific loop
  coordinates the task lanes and performs project iteration; owns objective,
  authority map, phase, active workflow, blocked routes, recovery state,
  acceptance evidence, decisions, and validated lessons
                         |
                         | submit evidence-backed candidates
                         v
Global project-reasoning-loop Skill
  owns only reusable cross-project methods for framing, evidence,
  validation, recovery, review budgeting, and experience promotion;
  never owns or updates a concrete project's actual state
```

The central rule is **one fact, one owner**. Native Codex remains the source of truth for live task execution. The project loop stores only durable project semantics that must survive across task chats.

## Bidirectional improvement cycle

The architecture is a closed improvement loop rather than a one-way hierarchy:

```text
Global reusable methods
  -> Project/strategy lane localizes them for one actual project
  -> Execution/run lane performs one bounded approved workflow
  -> Project lane admits or rejects the returned evidence
  -> Redacted candidate carries only reusable causality and boundaries
  -> Global review may update the reusable method
```

1. The global Loop supplies reusable framing, validation, recovery, and promotion methods.
2. Each concrete project's Project/strategy lane owns its durable truth and adapts those methods to local authorities, risks, and acceptance criteria.
3. Its Execution/run lane receives a compact contract for one run and returns facts, evidence, deviations, cleanup, and unresolved questions.
4. The project lane decides whether the return changes project state, becomes a local lesson, or is rejected.
5. Only de-identified, evidence-backed, independently applicable lessons may become cross-project candidates.
6. The global Loop reviews those candidates; raw project state and private implementation details never move upward.

This internal Project + Execution split applies inside each concrete project. The two lanes share one project-loop ID but keep different responsibilities and default context bundles.

For very long-running projects with huge histories, resume from compact hot truth, retrieve warm decisions and evidence only when relevant, and preserve cold raw history for audit instead of loading the entire past into every task.

## Core ideas

1. **One actual project, one project loop.** Development, review, investigation, and scheduled runs reuse the same loop when they share an objective, authority chain, production workflow, and recovery state.
2. **Global methods, project execution.** The global Loop manages only cross-project methods. Each project-specific Loop applies those methods to actual iteration, validation, recovery, and project-level feedback extraction.
3. **Read referenced context before reconstructing it.** When a user points to another task or conversation, read the original relevant turns and then the project's current authority files.
4. **Use the lightest safe governance mode.** Light, Standard, and Full modes prevent both under-governance and unnecessary ceremony.
5. **Validate locally before spending model attention.** Deterministic gates run first; model review receives only material deltas and unresolved risks.
6. **Promotion requires evidence and review.** A repeated observation is not a global rule. Require verified causality, independent contexts, applicability, a counterexample, an invalidation signal, and explicit approval.
7. **Records must earn persistence.** Keep cheaply derivable facts with their authoritative source; persist only durable decisions, caveats, recovery truth, validated lessons, and evidence-backed candidates.
8. **Tool success is not outcome evidence.** External or user-visible acceptance must be verified directly.
9. **Separate strategy from operation.** `【项目】` researches, validates, diagnoses, and maintains canonical strategy; `【执行】` runs one approved workflow and returns evidence. Both use the same project loop.
10. **Bound multi-agent work.** Parallelize only independent or disjoint work, keep one canonical writer, serialize shared resources, and use compact handoff packets.
11. **Freeze accepted capabilities and compose them.** When a capability is independently accepted, give it a stable component ID, protected fingerprint, dependencies, evidence, reuse scope, and invalidation rule. Improve it through a new candidate ID and atomic recipe switch instead of silently editing it or rebuilding a parallel route.
12. **Crystallize reasoning before execution.** Explore freely in the project lane, then pass only verified facts, settled decisions, open design space, assumptions, boundaries, acceptance evidence, and reopen conditions to the execution lane.
13. **Gate before mutation and accept evidence-backed no-action.** Reject stale authority or evidence before the first durable effect; a bounded no-op or negative result is valid when scope and non-mutation are proved.
14. **Converge with a baseline pass and an exception pass.** Freeze items that pass, repair only the observed failure subset once, and reopen the baseline only when failures are systemic.
15. **Keep context hot, warm, and cold.** Resume from a minimal current-truth bundle, retrieve decisions and evidence by relevance, and preserve raw history for audit without loading it by default.
16. **Prove recovery before archive or deletion.** Compact recall-first and precision-second, preserve the prior state and hash, then pass an eight-question hot-only recovery gate. Structural success is not semantic recovery.
17. **Invalidate stale recovery receipts.** Material changes to objective, authority, workflow, permissions, dependencies, or acceptance semantics require semantic recovery retesting under the [context-lifecycle policy](project-reasoning-loop/references/context-lifecycle.md#invalidate-stale-recovery-receipts) before old receipts can be trusted.
18. **Separate claim dimensions.** Structural validity, directly observed real effect, and user acceptance are independent claims with independent evidence.
19. **Resolve mutable authority at validation time.** A pointer to a current owner must resolve against that owner's current declaration; historical identifiers may be used only as explicitly frozen fixtures.
20. **Admit feedback before promotion.** Execution returns first enter project-local review. Only admitted, de-identified candidates may enter cross-project review.
21. **Find the main contradiction before adding controls.** Identify the relationship that most enables or suppresses the desired possibility, preserve what already works, and rewrite the blocking mechanism first.
22. **Keep the active outcome through steering messages.** Questions, corrections, compatible additions, and local pauses do not automatically cancel the unfinished authorized task.
23. **Prefer current applicable experience.** Retrieve by goal, object, failure class, scope, and invalidation; verify old source material through the latest correction before acting.

## Repository layout

```text
project-reasoning-loop/
  SKILL.md
  agents/openai.yaml
  references/
    artifact-schema.md
    native-codex-coordination.md
    project-loop-contract.md
    reasoning-execution-cycle.md
    component-registry.md
    context-lifecycle.md
    promotion-policy.md
    task-lane-handoff.md
    improvement-review.md
    loop-handoff-example.md
    validation-review-policy.md
    continuity-and-learning.md
  scripts/
    init_project.py
    review_change.py
    review_impact.py
    review_variations.py
    test_variations.py
    test_validate_records.py
    test_review_change.py
    validate_records.py
    validate_component_registry.py
    test_validate_component_registry.py
    audit_context_lifecycle.py
```

## Installation

Download the project-reasoning-loop ZIP from the [main release](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/latest). Extract it into an empty directory. From the extracted root, run `python -B verify_distribution.py` and check that `verified` is true. Copy only the inner `project-reasoning-loop` folder into your Codex skills directory. Stop if the destination already exists.

For an upgrade, test the new version in a separate directory. Preserve your project records. Move the old Skill outside the search path and keep a verified backup. To roll back, move the new copy aside and restore the previous directory. Start a new Codex task to refresh the Skill list.

## Quick start

Ask Codex to use the Skill:

```text
Use $project-reasoning-loop to establish a durable loop for this project.
Keep native Codex task state authoritative and use Standard mode unless risk requires otherwise.
```

Or initialize the default project records directly:

```powershell
python project-reasoning-loop/scripts/init_project.py `
  --root <project-root> `
  --loop-id <stable-project-loop-id>
```

This creates missing files only:

- `.project-reasoning/PROJECT_LOOP.md`
- `.project-reasoning/STATE.md`
- `.project-reasoning/DECISIONS.md`
- `.project-reasoning/LESSONS.md`
- `.project-reasoning/GLOBAL_CANDIDATES.md`

Validate the records with:

```powershell
python project-reasoning-loop/scripts/validate_records.py `
  --root <project-root> `
  --require-project-loop
```

Projects that reuse independently accepted capabilities may also keep `.project-reasoning/COMPONENTS.json` and validate it before development or execution:

```powershell
python project-reasoning-loop/scripts/validate_component_registry.py `
  --root <project-root>
```

Only `verified + frozen` components may enter a verified production recipe. A fingerprint mismatch, unavailable dependency, or validation-only component in a verified recipe blocks reuse.

Long-running projects may also declare hot and retrieval-only context bundles and run a read-only audit:

```powershell
python project-reasoning-loop/scripts/audit_context_lifecycle.py `
  --config <context-projects.json>
```

The audit checks structure, declared files, size triggers, and accidental raw-transcript material. It does not prove semantic recovery or authorize compaction, archive, or deletion. See `references/context-lifecycle.md` for the two-pass compaction receipt and eight-question recovery gate.

## Example project boundary

```markdown
# Project Loop Contract

**Loop ID:** example-product-project-loop
**Status:** active
**Global loop:** project-reasoning-loop
**Updated:** 2026-08-09

## Identity and scope

- Objective: deliver the named product milestone.
- Acceptance evidence: direct tests and user-visible verification.
- Related task lanes: development, review, and scheduled execution.

## Authority map

- Current user instruction.
- Active project contract and workflow pointer.
- Current evidence, decisions, lessons, and recovery state.
```

See `references/artifact-schema.md` for complete schemas.

## Governance modes

- **Light:** localized, reversible, well-specified work.
- **Standard:** normal feature, bug, or multi-file iteration.
- **Full:** architecture change, high uncertainty, destructive or external effects, workflow replacement, or milestone acceptance.

Use the lightest mode that controls the real risk.

## Review and token discipline

This Skill separates two different mechanisms:

- **Project quality review:** local deterministic gates, targeted model review, and deep model review.
- **Codex Auto-review:** native sandbox-boundary approval. Project review receipts must never bypass it.

An unchanged review key with no open finding should not trigger another quality-model review. However, lower token use alone is not success; compare escaped defects and unresolved risk as well.

## Risk boundaries

- The Skill does not grant permissions or authorize external side effects.
- Historical approval does not authorize a new real-world run.
- Local checks do not prove an external or user-visible result unless their coverage actually observes it.
- Project records must not copy secrets, full transcripts, personal data, or unnecessary raw logs.
- Public packages omit concrete project names, local paths, task IDs, account data, private URLs, raw logs, unique hashes, and internal implementation incidents.
- Repository scanning or the absence of recent failures cannot by itself create a validated lesson.
- Cross-project candidates never promote themselves into global rules.
- The full loop is intentionally skipped for trivial one-step tasks.
- A stale or over-detailed project state can create more cost than it saves; keep `STATE.md` compact and retrieve lessons by relevance.

## 中文要点

- 一个真实项目只建立一个项目循环；开发、检查和定时执行只是不同任务通道。
- `【项目】`负责研究、策略、隔离测试、根因分析和项目权威更新；`【执行】`负责按已批准版本完成具体运行、留证、清理和问题反馈。
- 两个标签是任务职责而不是新项目；它们必须共享同一个下位 Loop，并通过精简交接包传递目标和证据。
- Codex 原生任务负责对话、实时状态、审批和工具活动；项目循环不重复保存这些内容。
- 总 Loop 只管理跨项目方法，不保存或推进任何具体项目的实际状态。
- 下位项目 Loop 负责实际项目迭代优化、验证、恢复和反馈提炼，并保存长期目标、权威链、当前阶段、活动工作流、禁止路线与验收证据。
- 总项目方法与具体项目不是单向下发：下位项目把经过验证、去标识化且具有独立适用性的经验作为候选返回，总 Loop 再审查是否升级通用方法。
- 每个具体项目内部继续分为“项目+执行”两层：项目通道掌握策略和长期真值，执行通道只完成一次获批运行并回传事实与证据。
- 这种双层分工专门面向长期运行、超大项目和超长上下文：项目端维持热层真值，执行端只接收本次所需的精简交接包，避免运行细节淹没战略上下文。
- 目标、权威、活动工作流、权限、依赖或验收语义发生实质变化后，旧压缩回执与恢复证明自动失效，必须重新做语义恢复测试。
- 结构正确、真实效果和用户验收是三种独立结论，任何一种通过都不能代替另外两种。
- 已独立验收的能力应登记为稳定组件并冻结，通过配方组合复用；改变行为时建立新ID/版本并独立验收，禁止静默改写旧组件或为同一能力另造平行入口。
- 开放式探索先在项目通道形成认知，再经过结晶门转成精简执行契约；执行端不重放整段历史，也不把旧答案当默认结论。
- 拒绝性门禁必须位于第一笔持久写入或真实副作用之前；有证据的无动作与零变更负结果也是正式终态。
- 同类大范围任务优先首轮统一基线、冻结通过项，次轮只修失败子集；局部缺陷不得自动触发全量重做。
- 长期项目把上下文分为热、温、冷三层：热层只保留恢复真值，温层按目标和证据指针补读，冷层保全原始对话、日志和旧状态但默认不加载。
- 上下文压缩先召回后精炼，保存旧状态和哈希，并通过只给热层的八问恢复测试；文件存在和脚本通过不能代替语义恢复。
- 归档与物理删除是不同动作。删除必须核对准确任务身份、入向依赖、冷备份和恢复演练，并取得针对准确对象的新授权。
- 项目技术经验先留在项目内；只有经过因果验证和独立场景比较的推理方法，才可提交为跨项目候选。
- 先做本地确定性验证，再把实质变化和未解决风险交给模型审查。
- 任何公开发布、删除、部署或真实外部操作仍需当前明确授权。
- 复杂问题先找决定新可能能否成立的主矛盾：保留已有有效部分，优先改写阻塞关系，再用正负反馈修正判断。
- 插话、追问、批注和局部暂停不自动取消未完成目标；回答或吸收修正后，应从最近有效检查点继续。
- 当前权威与最新纠正优先，旧经验按目标和失效条件召回；交接时核对原始相关片段直至最新修正。

## Contributors and attribution

- **Project direction, acceptance decisions, and release ownership:** EagleRanger
- **AI collaboration:** OpenAI Codex — architecture synthesis, Skill drafting, implementation assistance, validation design, and documentation organization

The repository remains reviewable human-owned work: Codex assistance does not replace the project owner's decisions, authorization, or responsibility for public release.

## License

MIT License. See `LICENSE`.


<!-- windows-app-automation-collection:start -->
## 独立项目与总索引

本仓库是独立项目，源码、使用说明和发布下载均在本仓库维护。

[查看全部项目索引](https://github.com/EagleRanger/windows-app-automation-skills) · [下载本项目](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/latest)。索引不代替本项目，也不是安装依赖。
<!-- windows-app-automation-collection:end -->
