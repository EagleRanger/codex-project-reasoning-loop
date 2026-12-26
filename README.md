# Project Reasoning Loop

**Project Reasoning Loop 是面向长期项目的半自动化管理框架，以 Codex Skill 交付。** 各项目在执行中积累经验，总管理从中提炼可复用的方法，再用后续任务的实际成效推动工作流自我迭代。

[下载最新正式版](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/latest) · [安装与验证](#start) · [Skill 定义](project-reasoning-loop/SKILL.md) · [更新记录](RELEASE_NOTES.md) · [English](#english)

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

## 本次更新

步骤变少但用时变长，原方案和新方案就各有代价。现在可以直接比较同口径的耗时，保留原来没有计时的记录。验收和执行结果矛盾时先复查。

修复后，先确认实际调用的入口和交付文件都对应当前版本。多文件任务可按需标明要保留的结果。旧证据、漏项或错版会触发复核。首次交付沿用原检查，单文件无需增加清单。

## 核心能力

| 能力 | 工作方式 | 直接收益 |
| :--- | :--- | :--- |
| [跨会话接续](project-reasoning-loop/references/context-lifecycle.md) | 优先读取当前目标、未完成项和下一检查点 | 按需加载上下文，避免重复执行 |
| [组件复用](project-reasoning-loop/references/component-registry.md) | 检查已验收组件的适用范围、依赖和指纹，核对实际调用版本 | 减少重复开发，发现版本不符或调用错误 |
| [变更影响分析](project-reasoning-loop/references/improvement-review.md#impact) | 对比新旧组件清单，追踪上游依赖和下游调用方 | 缩小复测范围，避免遗漏已删除组件的调用方 |
| [回归验证](project-reasoning-loop/references/improvement-review.md#variations) | 重放历史失败用例与正常用例，再改变输入顺序、字段或有效期 | 核实缺陷修复，检测原有功能退化 |
| [流程优化](project-reasoning-loop/references/improvement-review.md#cycle) | 质量达标后，比较人工介入次数、问题复发次数、执行步数和资源消耗 | 量化收益，识别新增成本 |

**首次运行可验收，提效判断需要可比基线。** 缺少基线时，变化记为 `unknown`。新方案须保留原有功能，并在独立任务中复验后再纳入项目流程。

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

运行环境为 Codex 和 Python 3.10+。无需数据库或常驻服务，沿用 Codex 现有权限。

解压 [Release 安装包](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/latest) 至空目录，在解压根目录执行完整性检查和测试。

```bash
python -B verify_distribution.py
python -B -m unittest discover -s project-reasoning-loop/scripts
```

验证通过后，将内层 `project-reasoning-loop/` 放入 Codex 的 Skills 目录，在新会话中调用 `$project-reasoning-loop`。升级前备份并移出旧版，保留项目记录。回滚时恢复原 Skill 目录。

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

**Project Reasoning Loop** is a semi-automated framework for managing long-running projects, delivered as a Codex Skill. It turns verified project experience into reusable methods and tests those methods in subsequent work.

- **Project loops** track goals, progress and decisions. They verify fixes, look for redundant work even in successful runs and record when a method applies.
- **The global loop** compares outcomes, costs and counterexamples across projects to improve shared execution and acceptance methods. Each project retains responsibility for its own work.
- **Global rules** require independent validation and user approval. Results from subsequent tasks inform decisions to retain, revise or retire each rule.

<details>
<summary>Installation and integration</summary>

Download the [latest release](https://github.com/EagleRanger/codex-project-reasoning-loop/releases/latest) and extract it into an empty directory. Run the [verification commands](#start) with Python 3.10+ and install the inner `project-reasoning-loop/` folder in your Codex skills directory. Invoke `$project-reasoning-loop` in a new session. Back up the previous Skill directory before an upgrade. Keep the project's `.project-reasoning/` records in place.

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
