# Project Reasoning Loop

**让 Codex 自己查错、修复，把这次踩过的坑变成下次能跑的测试。**

昨天修好的功能，今天一重构又坏了。换个对话，之前试过哪些办法、哪些功能不能动，还得再讲一遍。

Project Reasoning Loop 是给长期项目用的 Codex Skill。它让 Codex 对照你的要求检查实际结果，发现偏差就追查原因，在授权范围内修复，再按你平时的用法重试。有效的改法、适用条件和失败样例都留在项目里，换个对话也能接着做。

[下载 v2.0.0](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/download/v2.0.0/project-reasoning-loop-v2.0.0.zip) · [快速上手](#start) · [更新记录](RELEASE_NOTES.md) · [English](#english)

## 修好这一次，下次怎么办？

假设你让 Codex 写了一个整理资料的工具。先放 A 再放 B，两份都能找到。先放 B 再放 A，就漏了 A。

只测第一种顺序，程序每次都能通过。用这个 Skill 时，Codex 会先复现漏项，修正读取逻辑，再换几个条件检查。

| 怎么试 | 怎样才算改对了 |
| --- | --- |
| 按原顺序放入 A、B | 两份都能找到 |
| 改成 B、A，或给 B 多加一栏备注 | 两份仍然都能找到 |
| 让 B 过期，或换成暂时无法识别的类型 | 保留 A，单独列出 B 等待核对 |
| 把 B 恢复成有效资料 | 两份都能继续处理 |

把 **“先放 B 再放 A”写成回归测试**，这次的教训就留在了项目里。下次重构再跑一遍，如果又漏了 A，测试就会报错。

[查看修前修后的对照示例](project-reasoning-loop/references/improvement-review.md#variations)

## v2.0.0 改进了什么

- **动手前，先查会影响谁。** 对照修改前后的组件清单。即使某个模块已改名或删除，也能从旧记录找回依赖它的功能。[查看方法](project-reasoning-loop/references/improvement-review.md#impact)
- **修完后，换个条件再试。** 在上面的例子里，换顺序不该漏项，资料过期却必须改变处理方式。[查看变化测试](project-reasoning-loop/scripts/review_variations.py)
- **判断改法值不值得留。** 先看原问题有没有解决、旧功能有没有受损。在质量不变或更好的前提下，再看返工少了几次、你少介入几次、节省了多少步骤和资源。[查看对照工具](project-reasoning-loop/scripts/review_change.py)

<a id="start"></a>
## 快速上手

1. 下载[项目管理安装包](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/latest)，解压到空目录。把里面的 `project-reasoning-loop` 文件夹放进 Codex 的 Skills 目录。升级前请备份旧版，保留原项目记录。
2. 新开一个 Codex 对话，选中你的项目，发送下面这段话。

```text
用 $project-reasoning-loop 检查这个项目。
先找出最近反复返工的一个问题，复现它，查清原因，再做最小修复。
用原来失败的例子、已经通过的例子和一种新情况复测。
告诉我还有什么没验证，把有效的改法和测试留在项目里。
```

也可以先试用自带的例子。在仓库或解压目录运行以下命令，需要 Python 3.10 及以上版本。

```bash
python -B project-reasoning-loop/scripts/review_variations.py --demo
```

看到 `"pass": 6`，表示原顺序、调换顺序、增加备注、资料过期、未知类型和恢复有效这六项检查全部通过。演示使用合成数据，不会改你的文件。要验证自己的项目，可以[接入已有测试或运行结果](project-reasoning-loop/references/improvement-review.md#variations)。

<details>
<summary>检查下载包与运行完整测试</summary>

在发行包解压目录运行以下命令。第一条核对文件完整性，第二条运行自带测试。已有 v1.5 项目可继续使用原记录。

```bash
python -B verify_distribution.py
python -B -m unittest discover -s project-reasoning-loop/scripts
```

</details>

## 经验留在哪里？

同一个项目的多个对话共用一份 `.project-reasoning/` 目录。新对话先看当前目标和进度，遇到相似问题再查当时的决定、测试结果和反例。

| 想知道什么 | 看哪个文件 |
| --- | --- |
| 项目要做到什么程度，哪些功能必须保留 | [PROJECT_LOOP.md](project-reasoning-loop/references/project-loop-contract.md) |
| 上次做到哪一步，还有什么没做完 | `STATE.md` |
| 为什么改成现在这样 | `DECISIONS.md` |
| 哪个办法有效，换什么条件会失效 | `LESSONS.md` |

**改进会积累在项目的代码、测试和工作方法里。** 这个 Skill 不训练模型，不在后台自行启动任务，也不改变 Codex 的操作权限。

如果需要在多个对话之间交接任务，可另装 [codex-chat-handoff](codex-chat-handoff/SKILL.md)。在[版本列表](https://github.com/EagleRanger/codex-project-reasoning-loop/releases)中选择 `handoff-` 开头的版本。[查看两者如何配合](project-reasoning-loop/references/loop-handoff-example.md)

<a id="中文要点"></a>
## 什么时候最有用

- [日常开发与纠错](project-reasoning-loop/references/improvement-review.md)　小改动直接验结果。重构时顺着依赖查影响，优先保住原来做对的部分。
- [中途改要求](project-reasoning-loop/references/task-lane-handoff.md)　先核实已经发生的操作，只重排受影响的步骤。回答完临时问题后接回未完成的任务。
- [长对话接续](project-reasoning-loop/references/context-lifecycle.md)　把目标、未完项和恢复位置写清楚，再用精简记录试着接手一次。归档和删除另行确认。
- [跨项目复用](project-reasoning-loop/references/promotion-policy.md)　先在原项目里验证。换个项目也成立，再去掉私有信息，交由维护者决定是否推广。

<!-- project-support:start -->
> 如果本项目对你或你的 AI 开发有帮助，下载使用或借鉴后，欢迎点个 [Star](https://github.com/EagleRanger/codex-project-reasoning-loop) 支持，也让更多有同类需求的人找到它。
<!-- project-support:end -->

<a id="english"></a>
## 项目介绍 / Overview

<a id="why-this-exists"></a>

Project Reasoning Loop helps Codex catch mistakes, fix them and check that the fix holds when the inputs change. A useful fix leaves behind a test that would have caught the original bug. Future sessions can pick up the project's goals, decisions and verified examples without replaying every conversation.

Try `python -B project-reasoning-loop/scripts/review_variations.py --demo` from the repository root. Six synthetic cases cover ordering, extra fields, stale data, unknown types and recovery. The [review guide](project-reasoning-loop/references/improvement-review.md) shows how to compare results from your own workflow. The Skill runs within existing permissions and does not train a model or install a background service.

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

The audit checks structure, declared files, size triggers, and accidental raw-transcript material. It does not prove semantic recovery or authorize compaction, archive, or deletion. See [context lifecycle](project-reasoning-loop/references/context-lifecycle.md) for the two-pass compaction receipt and eight-question recovery gate.

<details>
<summary>项目结构与工作原理 / Architecture and core ideas</summary>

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

</details>

<details>
<summary>文件目录 / Repository layout</summary>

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

</details>

<details>
<summary>项目示例与操作边界 / Example and safeguards</summary>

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

See [the project record schemas](project-reasoning-loop/references/artifact-schema.md).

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

</details>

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
