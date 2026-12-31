# Project Reasoning Loop

**Project Reasoning Loop 是面向长期项目的半自动化管理框架，以 Codex Skill 交付。** 各项目在执行中积累经验，总管理从中提炼可复用的方法，再用后续任务的实际成效推动工作流自我迭代。

[下载四件套](https://raw.githubusercontent.com/EagleRanger/codex-project-reasoning-loop/main/downloads/project-loop-suite-v2.1.5.zip) · [发行记录](https://github.com/EagleRanger/codex-project-reasoning-loop/releases) · [安装与验证](#start) · [Skill 定义](project-reasoning-loop/SKILL.md) · [更新记录](RELEASE_NOTES.md) · [English](#english)

## 选择安装包

| 你要做什么 | 下载 |
| --- | --- |
| 从目标排期，执行后验收，失败时退修再接回 | [四个 Skill 整合包 v2.1.5](https://raw.githubusercontent.com/EagleRanger/codex-project-reasoning-loop/main/downloads/project-loop-suite-v2.1.5.zip) |
| 已有自己的执行器，只需要项目管理与复盘 | [管理 Loop 单独版 v2.1.5](https://raw.githubusercontent.com/EagleRanger/codex-project-reasoning-loop/main/downloads/project-reasoning-loop-v2.1.5.zip) |

### 四个 Skill 如何配合

| 环节 | Skill 与版本 | 负责的事 |
| --- | --- | --- |
| 明确目标和验收 | [project-reasoning-loop](project-reasoning-loop/SKILL.md) 2.1.5 | 区分用户要的成果与过程记录，用实际项目检验改进 |
| 排期和连续执行 | [project-schedule-loop](project-schedule-loop/SKILL.md) 1.0.0 | 按前置和优先级选下一步，按回执接续，保护在途操作，支持退修 |
| 开发和优化 | [iterative-programming](iterative-programming/SKILL.md) 0.1.7 | 先用代表性输入打通最短路径，再用反例验证能否简化 |
| 跨对话交接 | [codex-chat-handoff](codex-chat-handoff/SKILL.md) 1.1.0 | 记录原号、收件、领取、首个动作和验收结果，区分通知与实际交付 |

**先跑一遍完整示例。** 在整合包解压根目录运行以下命令。只用 Python 标准库和临时文件，不会访问你的项目。

```bash
python -B project-schedule-loop/scripts/schedule_loop.py --demo
```

示例把第四条记录漏掉，验收发现遗漏后只退回检查步骤。你会看到 `load → check → check → deliver`，最后返回 `complete`。真实项目可用 [计划示例](project-schedule-loop/references/plan.json) 和 [接入说明](project-schedule-loop/references/integration.md) 绑定已有的执行、核验和回件入口。

**运行边界。** 排期按依赖和优先级决定先后，不生成日历定时任务。宿主调用执行循环后，已获授权的步骤可以连续推进。收到新指令时先处理在途结果，按最新版本重排。程序重启后可从同一账本查原票。对话离场后的自动唤醒仍需宿主支持。整合包没有绑定任何个人工作台、账号或服务。

## 运行逻辑

<picture>
  <source media="(max-width: 640px)" srcset="docs/loop-flow-mobile.svg">
  <img src="docs/loop-flow.svg" width="100%" alt="分项目执行任务、验收改进、总结经验，供同类任务复用。可推广的经验脱敏后交给总管理，跨项目对照并独立验证，经用户批准后更新全局规则，再由后续任务复验。">
</picture>

<details>
<summary>分项目与总管理如何分工</summary>

- **分项目 Loop** 跟踪目标、进度和决策，定位问题并验证修复，也从成功任务中找出冗余步骤。将有效做法、适用条件和反例留在项目内，供下次复用。
- **总管理 Loop** 对照多个项目的成功与失败记录，区分个案和共性问题，改进共享工具与验收方法，让各项目能自主处理同类问题。
- **全局复用** 通用方法经独立验证、用户批准后写入全局规则。后续任务检验实际效果，失效的规则及时修订或淘汰。

</details>

<a id="中文要点"></a>

## 本次更新 · v2.1.5

**一个任务做成了，下次能不能少走几步？** 这一版把成功任务也纳入复盘。项目可以从一次顺利交付中找出重复的读取、转交或检查，拿同一份输入试着省掉一步，再核对结果有没有退步。

- **动手前先简化。** 先问去掉某个模块会损失什么。交付前用隔离副本试删，复验正常结果和曾经出过错的情况。一次性小任务直接验成果。
- **核对真正用上的版本。** 同名工具可能装在多个地方。先看实际选了哪一份，再看执行、成果和后续运行的证据。文件在原路径被换掉时，旧证据需要重新核对。
- **接续时少做重复操作。** 上一步没有明确回执，先查原操作。保留已验证的部分，从第一处未完成的步骤继续。遇到暂停或缺少授权，保留原停点。

[能力验收](project-reasoning-loop/references/capability-readiness.md) · [试删与对照](project-reasoning-loop/references/improvement-review.md#necessity)

## 核心能力

| 能力 | 工作方式 | 直接收益 |
| :--- | :--- | :--- |
| [跨会话接续](project-reasoning-loop/references/context-lifecycle.md) | 优先读取当前目标、未完成项和下一检查点 | 按需加载上下文，避免重复执行 |
| [组件复用](project-reasoning-loop/references/component-registry.md) | 检查已验收组件的适用范围、依赖和指纹，核对实际调用版本 | 减少重复开发，发现版本不符或调用错误 |
| [变更影响分析](project-reasoning-loop/references/improvement-review.md#impact) | 对比新旧组件清单，追踪上游依赖和下游调用方 | 缩小复测范围，避免遗漏已删除组件的调用方 |
| [回归验证](project-reasoning-loop/references/improvement-review.md#variations) | 重放历史失败用例与正常用例，再改变输入顺序、字段或有效期 | 核实缺陷修复，检测原有功能退化 |
| [流程优化](project-reasoning-loop/references/improvement-review.md#cycle) | 质量达标后，比较人工介入次数、问题复发次数、执行步数和资源消耗 | 量化收益，识别新增成本 |

**首次运行可验收，提效判断需要可比基线。** 缺少基线时，变化记为 `unknown`。新方案须保留原有功能，并在独立任务中复验后再纳入项目流程。

## 任务中断时怎样接回

保留原目标、当前版本、最后一次验过的成果和第一个未完成的步骤。回合结束后，先区分正常等待、明确暂停和真正的故障。重新执行可能产生重复效果时，先查原回执。原负责人确认可以安全继续后，再从未完成处接回。

自动唤醒和跨对话投递依赖宿主的事件接口。这个安装包提供项目方法与本地检查脚本，不会启动后台调度器、接管桌面或修改权限。环境探查结果可能包含本机路径，分享前请脱敏。

## 项目记录

同一项目的开发、执行和复核会话共用 `.project-reasoning/`。Codex 负责实时任务状态、工具调用和审批。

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

The suite adds a local scheduler, a bounded rework loop, programming guidance and optional cross-chat handoffs. Run `python -B project-schedule-loop/scripts/schedule_loop.py --demo` for a self-contained example. The handoff scripts use Node.js 24.

**New in v2.1.5** — Review successful deliveries as well as failures. Test whether a simpler workflow preserves the result. Verify which tool was selected, which version ran and whether the user’s goal was met. When a run stops, reconcile the original operation before retrying. Automatic wake-ups and message delivery require a host integration.

**Project Reasoning Loop** is a semi-automated framework for managing long-running projects, delivered as a Codex Skill. It turns verified project experience into reusable methods and tests those methods in subsequent work.

- **Project loops** track goals, progress and decisions. They verify fixes, look for redundant work even in successful runs and record when a method applies.
- **The global loop** compares outcomes, costs and counterexamples across projects to improve shared execution and acceptance methods. Each project retains responsibility for its own work.
- **Global rules** require independent validation and user approval. Results from subsequent tasks inform decisions to retain, revise or retire each rule.

<details>
<summary>Installation and integration</summary>

Download the [four-skill suite](https://raw.githubusercontent.com/EagleRanger/codex-project-reasoning-loop/main/downloads/project-loop-suite-v2.1.5.zip) or [core only](https://raw.githubusercontent.com/EagleRanger/codex-project-reasoning-loop/main/downloads/project-reasoning-loop-v2.1.5.zip) and extract it into an empty directory. Run the [verification commands](#start) with Python 3.10+ and install each selected inner Skill folder in your Codex skills directory. Invoke `$project-reasoning-loop` in a new session. Back up the previous Skill directory before an upgrade. Keep the project's `.project-reasoning/` records in place.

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
