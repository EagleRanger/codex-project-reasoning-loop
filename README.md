# Project Reasoning Loop

**Project Reasoning Loop 是面向长期项目的半自动管理与自我迭代框架。** 四个 Codex Skill 串联排期、执行、验收、退修与跨会话接续。分项目积累可复验的经验，总管理从多个项目的成败记录中提炼共性方法，再用后续任务检验交付质量、返工次数和人工介入成本。

[下载四件套 v2.1.5](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/download/v2.1.5/project-loop-suite-v2.1.5.zip) · [仅下载管理核心](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/download/v2.1.5/project-reasoning-loop-v2.1.5.zip) · [发行说明](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/tag/v2.1.5) · [安装与验证](#start) · [English](#english)

## 运行逻辑

<picture>
  <source media="(max-width: 640px)" srcset="docs/loop-flow-mobile.svg">
  <img src="docs/loop-flow.svg" width="100%" alt="分项目执行任务、验收改进、总结经验，供同类任务复用。可推广的经验脱敏后交给总管理，跨项目对照并独立验证，经用户批准后更新全局规则，再由后续任务复验。">
</picture>

| 层级 | 决策与执行 | 可复用的结果 |
| --- | --- | --- |
| **执行任务** | 按授权范围处理具体输入，由验收方核对实际交付物。失败时带着反例退回对应步骤 | 成果、版本、验收证据与失败用例 |
| **分项目 Loop** | 从交付目标倒推依赖和验收条件，按优先级推进。需求变更时只重算受影响的步骤，接续时先核对在途操作 | 项目状态、决策依据、适用条件及反例 |
| **总管理 Loop** | 对照各项目脱敏后的经验，提炼共性方法并独立复验。经用户批准后更新全局规则，后续证据不再支持时修订或淘汰 | 经验证的验收方法、恢复策略与决策规则 |

**同一验收方法可以跨项目复用。** 例如，“从接收端复核交付”用于报表时核对行数和汇总值，用于软件发布时逐字节比对公开下载包和冻结包。各项目保留自己的数据、脚本和权限。

<a id="中文要点"></a>

## 本次更新 · v2.1.5

- **成功任务也复盘。** 在隔离副本中试删重复步骤，用同一输入比较新旧结果，再重放历史失败用例。质量达标后，再比较步骤数、成本和人工介入次数。缺少可比基线时，收益记为 `unknown`。
- **验收追溯到实际运行版本。** 核对选中的组件、加载版本、执行证据和最终成果。文件被替换时，重新评估旧证据的有效性。

<a id="任务中断时怎样接回"></a>

**中断后按原任务接续。** 保留已验成果，从第一个未完成步骤继续。操作结果不明时先查原回执，避免重复提交。反复退修仍未通过时，保留现场并交由负责人判断。

[变更记录](RELEASE_NOTES.md) · [能力验收](project-reasoning-loop/references/capability-readiness.md) · [试删与对照](project-reasoning-loop/references/improvement-review.md#necessity) · [跨项目推广条件](project-reasoning-loop/references/promotion-policy.md)

## 选择安装包

[四件套](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/download/v2.1.5/project-loop-suite-v2.1.5.zip)包含下列四个 Skill。已有排期、执行和交接机制的项目可单独安装[管理核心](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/download/v2.1.5/project-reasoning-loop-v2.1.5.zip)。

### 四个 Skill 如何配合

| Skill | 版本 | 职责 |
| --- | --- | --- |
| [project-reasoning-loop](project-reasoning-loop/SKILL.md) | 2.1.5 | 管理目标、决策和项目经验，评估改进效果，筛选可跨项目复验的方法 |
| [project-schedule-loop](project-schedule-loop/SKILL.md) | 1.0.0 | 按依赖和优先级选择下一步，核对回执，处理变更、退修和中断 |
| [iterative-programming](iterative-programming/SKILL.md) | 0.1.7 | 用代表性输入验证开发路径，借助反例和行为对照精简实现 |
| [codex-chat-handoff](codex-chat-handoff/SKILL.md) | 1.1.0 | 按任务编号跟踪跨对话送达、领取、首次执行和验收，避免重复派发 |

**自动化边界。** 宿主提供授权、执行和验收接口。调用排期循环后，分项目可以在已授权范围内连续执行、退修和接续。跨项目资源协调、跨对话投递、定时触发和离场唤醒由宿主实现。安装包不启动常驻服务，不修改权限。

<details>
<summary>可运行示例 · 验收发现漏项后，只重做检查步骤</summary>

在四件套解压根目录运行以下命令。示例使用 Python 标准库和临时文件。

```bash
python -B project-schedule-loop/scripts/schedule_loop.py --demo
```

输入为 `[1, 2, 3, 4]`。首次检查遗漏第四项，验收退回 `check`，保留已通过的 `load`。实际顺序应为 `load → check → check → deliver`，最终汇总值为 `10`，状态为 `complete`。

[计划示例](project-schedule-loop/references/plan.json) · [执行与验收接口](project-schedule-loop/references/integration.md)

</details>

## 核心能力

| 能力 | 工作方式 | 直接收益 |
| :--- | :--- | :--- |
| [跨会话接续](project-reasoning-loop/references/context-lifecycle.md) | 优先读取当前目标、未完成项和下一检查点 | 按需加载上下文，避免重复执行 |
| [组件复用](project-reasoning-loop/references/component-registry.md) | 检查已验收组件的适用范围、依赖和指纹，核对实际调用版本 | 减少重复开发，发现版本不符或调用错误 |
| [变更影响分析](project-reasoning-loop/references/improvement-review.md#impact) | 对比新旧组件清单，追踪上游依赖和下游调用方 | 缩小复测范围，避免遗漏已删除组件的调用方 |
| [回归验证](project-reasoning-loop/references/improvement-review.md#variations) | 重放历史失败用例与正常用例，再改变输入顺序、字段或有效期 | 核实缺陷修复，检测原有功能退化 |
| [流程优化](project-reasoning-loop/references/improvement-review.md#cycle) | 质量达标后，比较人工介入次数、问题复发次数、执行步数和资源消耗 | 量化收益，识别新增成本 |

## 项目记录

同一项目的开发、执行和复核会话共用 `.project-reasoning/`。Codex 负责实时任务状态、工具调用和审批。环境检查结果可能包含本机路径，分享前请脱敏。

| 文件 | 内容 |
| --- | --- |
| [`PROJECT_LOOP.md`](project-reasoning-loop/references/project-loop-contract.md) | 项目目标、职责边界、验收标准 |
| `STATE.md` | 当前进度、阻塞项、下一检查点 |
| `DECISIONS.md` · `LESSONS.md` | 决策依据、验证结果、反例和失效条件 |
| `GLOBAL_CANDIDATES.md` | 脱敏后待评审的[跨项目复用方案](project-reasoning-loop/references/promotion-policy.md) |
| `COMPONENTS.json`（可选） | 组件版本、依赖关系、文件指纹与验收范围 |

<a id="start"></a>

## 安装与验证

管理核心与排期示例使用 Python 3.10+，不需要常驻服务。排期账本使用 Python 自带的 SQLite。交接脚本另需支持内置 `node:sqlite` 的 Node.js，已测 Node 24。

将选定的安装包解压至空目录，在解压根目录执行完整性检查和测试。

```bash
python -B verify_distribution.py
python -B -m unittest discover -s project-reasoning-loop/scripts
```

使用四件套时，可再运行以下检查。

```bash
python -B -m unittest discover -s project-schedule-loop/scripts
node --test codex-chat-handoff/scripts/handoff.test.cjs codex-chat-handoff/scripts/readback.test.cjs
```

验证通过后，将需要的 Skill 文件夹分别放进同一宿主的 Skills 目录，确保每个文件夹里直接包含 `SKILL.md`。四件套请复制上表四个目录，在新会话中按需调用 `$project-reasoning-loop` 或 `$project-schedule-loop`。编程 Skill 的可选比较脚本从 `CODEX_HOME/skills` 或用户目录下的 `.codex/skills` 读取同套管理核心。项目专用读取器可选，缺少时依照仓库现有指南和测试工作。升级前备份并移出旧版，保留项目记录。回滚时恢复原 Skill 目录。

<details>
<summary>命令行接口与输入格式</summary>

以下命令在 `project-reasoning-loop/` 内执行。`init_project.py` 只创建缺失的记录。将 `/path/to/project` 替换为目标项目路径。

```bash
python -B scripts/init_project.py --root /path/to/project
python -B scripts/validate_records.py --root /path/to/project --require-project-loop
```

| 用途 | 命令 |
| --- | --- |
| [校验组件清单](project-reasoning-loop/references/component-registry.md) | `python -B scripts/validate_component_registry.py --root /path/to/project` |
| [按需查找本机工具和 Skill](project-reasoning-loop/references/capability-readiness.md) | `python -B scripts/review_environment.py --input discovery.json` |
| [分析依赖变化](project-reasoning-loop/references/improvement-review.md#impact) | `python -B scripts/review_impact.py before.json after.json` |
| [验收与方案对比](project-reasoning-loop/references/improvement-review.md#cycle) | `python -B scripts/review_cycle.py --input receipt.json` |
| [运行六组变化测试](project-reasoning-loop/references/improvement-review.md#variations) | `python -B scripts/review_variations.py --demo` |
| [审计上下文配置](project-reasoning-loop/references/context-lifecycle.md) | `python -B scripts/audit_context_lifecycle.py --config context-projects.json` |

依赖分析只覆盖已登记的关系。实际加载版本、动态调用与交付结果需在项目中验证。`review_cycle.py` 的退出码 0 表示报告生成成功，验收结论见报告字段。

</details>

[项目记录格式](project-reasoning-loop/references/artifact-schema.md) · [任务交接](project-reasoning-loop/references/task-lane-handoff.md) · [复用与验证](project-reasoning-loop/references/improvement-review.md) · [独立发布的 Codex Chat Handoff](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/tag/handoff-v1.1.0)

<a id="english"></a>
<a id="why-this-exists"></a>

## English

Project Reasoning Loop is a semi-automated framework for long-running Codex projects. Each project schedules and verifies its own work. Cross-project review turns validated lessons into reusable methods, then checks their effect on future deliveries.

The suite includes dependency scheduling, bounded rework, programming guidance and optional cross-chat handoffs. Run `python -B project-schedule-loop/scripts/schedule_loop.py --demo` for a self-contained example. The handoff scripts use Node.js 24.

**New in v2.1.5** — Review successful deliveries as well as failures. Test whether a simpler workflow preserves the result. Verify which tool was selected, which version ran and whether the user’s goal was met. When a run stops, reconcile the original operation before retrying. Automatic wake-ups and message delivery require a host integration.

- **Project loops** track goals, progress and decisions. They verify fixes, look for redundant work even in successful runs and record when a method applies.
- **The global loop** compares outcomes, costs and counterexamples across projects to improve shared execution and acceptance methods. Each project retains responsibility for its own work.
- **Global rules** require independent validation and user approval. Results from subsequent tasks inform decisions to retain, revise or retire each rule.

<details>
<summary>Installation and integration</summary>

Download the [four-skill suite](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/download/v2.1.5/project-loop-suite-v2.1.5.zip) or [core only](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/download/v2.1.5/project-reasoning-loop-v2.1.5.zip) and extract it into an empty directory. Run the [verification commands](#start) with Python 3.10+ and install each selected inner Skill folder in your Codex skills directory. Invoke `$project-reasoning-loop` in a new session. Back up the previous Skill directory before an upgrade. Keep the project's `.project-reasoning/` records in place.

Codex owns live task state and approvals. The Skill uses local files and requires no background service. See the [project contract](project-reasoning-loop/references/project-loop-contract.md), [component registry](project-reasoning-loop/references/component-registry.md) and [context lifecycle](project-reasoning-loop/references/context-lifecycle.md).

</details>

## License & credits

[MIT](LICENSE) · Maintained and released by [EagleRanger](https://github.com/EagleRanger) with development, testing and documentation support from OpenAI Codex.

<!-- windows-app-automation-collection:start -->
[全部项目索引](https://github.com/EagleRanger/windows-app-automation-skills)
<!-- windows-app-automation-collection:end -->

<!-- project-support:start -->
[Star 支持本项目](https://github.com/EagleRanger/codex-project-reasoning-loop)
<!-- project-support:end -->
