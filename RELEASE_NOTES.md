# Release notes

## v2.1.5 配套整合包 · 从排期到交付

新增 `project-schedule-loop` 1.0.0，随包附 `iterative-programming` 0.1.7、`codex-chat-handoff` 1.1.0 和 `project-reasoning-loop` 2.1.5。

排期和执行共用一份计划。优先级调整保留已验结果，输入或验收要求变化时重核受影响的下游。未确认的票据先核对，不重复提交。重复退修遇到相同版本的停点时，重启后仍保留问题。命令行提供只读排期与临时完整演示，项目可用 Python 回调接入真实执行及独验。

The optional suite includes dependency scheduling, an event-driven execution loop, iterative programming and local handoff records. Run the offline demo before connecting trusted executors. Host-side wake-ups and external messaging are not included.

## v2.1.5 · 从成功的任务里找改进，让下一次执行更可靠

例如，一份清单预览只显示前三项，第四项还在等审核。检查预览是否正确只能回答显示问题。项目还要核对完整清单，确认第四项仍能被找到，审核回来以后仍能接上。

- **把复盘提前。** 设计成形时先比较更短的路径。交付前选一处重复工作做对照，保留验收、故障反例和必要的恢复能力。一次成功只说明这次可用，跨项目复用还需要独立证据。
- **分开检查安装与实际使用。** 新增按需的环境探查和能力验收。分别核实安装、入口选择、本机适配、执行、实际效果与稳定性。证据不足的阶段保留未知，不转成执行许可。
- **保护原版证据。** 使用带文件指纹的回执时，复核正在读取的文件以及当前路径指向的内容。原路径下的等长改写也需要复查。核验只对检查时点有效。
- **恢复时对准原操作。** 回执缺号、来源冲突或结果未知时，先查原件。保留已经确认的成果，暂不把尚未结清的操作计为效率收益。
- **沿用现有项目记录。** 初始化模板和记录检查已同步更新。升级前保留项目的 `.project-reasoning/`。同名 Skill 的探查结果可能带有本机路径，分享前请脱敏。

本次合并了自 v2.1.3 以来的通用改进。安装包提供 Skill、文档、检查脚本和离线测试。自动唤醒、跨机通信、可视化工作台等功能依赖各自的宿主和项目实现，安装本包不会启动这些服务。

### English

Review successful runs for unnecessary work, test a simpler path against the same acceptance criteria, and verify which installed entry actually ran. The optional local checks distinguish discovery, permission, execution, outcome and stability. Recheck changed files and reconcile uncertain operations by their original identifiers before retrying. Existing project records stay in place. The package does not install a scheduler, desktop integration or cross-machine relay.

## v2.1.3 · 核对简化后的真实代价

步骤变少但用时变长，原方案和新方案就各有代价。现在可以直接比较同口径的耗时，保留原来没有计时的记录。验收和执行结果矛盾时先复查。

候选方案的比较结果列出同一输入下各项成本均不占优势的方案。并列时保留原方案。旧文件和命令均可继续使用，不要求补录计时。

Optional elapsed time now participates in comparisons. The reviewer distinguishes incomplete timing, trade-offs and conflicting execution evidence, and lists dominated alternatives. No production action is taken.

## v2.1.2 · 正文改了，附件和实际用的程序也对得上吗？

已有文件清单时，给 `review_cycle.py` 加 `--root`，可逐份核对这次要交的文件和实际调用的程序。漏交附件会提示补验，程序换版会提示重新核对。比较提速方案时，缺少这批文件证据的候选不能胜出。

单文件命令照旧可用。普通验收发现回执里的指纹与文件不符时，也会提示重新核对。修复前缺少必要的对照样本，先补验再接回原任务。检查只读本地文件，实际运行和业务验收仍由项目负责。

[用法和边界](project-reasoning-loop/references/improvement-review.md#files) · 升级前备份旧版，解压到空目录并运行 `python -B verify_distribution.py`。只替换内层 Skill，保留项目记录。

### English

With an existing file list, `review_cycle.py --root DIR` can check each output and entry point against both the run receipt and the files on disk. Missing evidence keeps an alternative out of the shortlist. Single-file commands still work. Ordinary reviews now flag contradictory output hashes, and recovery waits for missing control observations. The reviewer reads files locally. Projects still verify execution and decide acceptance.

## v2.1.1 · 第一次开发就能用

新做一个模块，先查有哪些办法可以沿用，说明差距和选择。第一次交付就能核对实际调用和结果。等有了可比记录，再判断是否省工、是否解决了旧问题。

- 在途、暂停和取消只需原状态，避免重复开工。
- 有成果、没有历史时，按本次要求逐项核验。缺少旧例就保留未知，不把首次通过算成修复或提速。
- 所选实现与回执不一致时，先查调用入口。可直接使用 `python -B scripts/review_cycle.py --input receipt.json`，原标准输入方式继续支持。

升级前备份旧版。解压至空目录，运行 `python -B verify_distribution.py`。只替换内层 `project-reasoning-loop` 文件夹，保留项目记录。无需新建数据库或后台服务。

### English

Start with an existing design, one run or only an in-flight status. Check the actual implementation and current outcome without inventing a baseline. Recovery and savings still need comparable evidence. The optional `--input` flag accepts a UTF-8 JSON file. Existing stdin commands remain supported.

## v2.1.0 · 任务做对了，还能省哪一步？

改一个标题，为什么还要把整份报告重算一遍？这次更新让项目能拿现成结果比较几种做法。少算两次却多让你确认三遍，原做法就值得保留。

- **主动找改进。** 新开发先查成熟做法。用同一批输入和验收标准比较最多四个候选，也能单独试删一条指令。优胜方案留给下一个独立样本复验。
- **检查也会漏错。** 清单全过、成果仍错，先修检查。确认旧错能被抓住、修后通过、正常例没受影响，再接回原任务。
- **经验留在项目。** 定期复盘只汇总必要线索。不同项目出现同类问题才提示核对共因，重复回执只算一次。相似现象仍需核实成因和反例。

沿用 v2.0.0 的项目文件和命令。新增 `review_cycle.py` 读取本地回执。解压到空目录，运行 `python -B verify_distribution.py` 和 `python -B -m unittest discover -s project-reasoning-loop/scripts`。备份旧版后仅替换内层 Skill。这个工具不接管对话，不自动改全局规则，也不安装后台服务。

### English

Compare up to four alternatives against the same working baseline. Test whether one instruction can be removed. When a defect slips through a passing checklist, replay the failure and an unaffected control before returning to the original task. Periodic review surfaces shared patterns without copying case details or promoting rules automatically. Existing v2.0 commands still work. The new offline reviewer does not manage live sessions or schedules.

## v2.0.0 · 变更影响与同类输入验证

同一项修改可以先核上下游，再核实际结果。换顺序或增加说明字段时，原来能处理的对象应当保留。改变期次或加入未知类型时，先判断哪些结果仍然有效，哪些动作需要等待。

- `review_impact.py` 比较新旧组件登记，列出直接改动、移除项、上游、下游和未解析依赖。
- `review_variations.py --demo` 运行六组离线样本。`run_cases` 可复用项目已有的纯函数。单个观察失败时保留其他样本的结果。
- `review_change.py` 可按原要求核对变化样本。已确认的退化优先于成本下降。探索性差异单列复核。
- 经验记录校验支持多种标题写法，识别空段、重复编号和旧记录缺口。

**升级**　沿用 v1.5 的项目文件与对照命令。先解压到空目录，运行 `python -B verify_distribution.py`，再运行 `python -B -m unittest discover -s project-reasoning-loop/scripts`。备份原安装后，仅替换内层 Skill 目录。无需安装守护进程。项目的实时监听、业务适配和实际交付验收仍由使用方负责。

### English

Version 2.0.0 adds old/new registry impact analysis, a callable offline variation runner and optional variation evidence in the existing comparison command. Validation now separates incomplete legacy records. Existing v1.5 projects need no data migration. The ZIP includes local verification and synthetic examples. Platform integrations, background watchers and live business operations remain outside this distribution.

## v1.5.0 · 项目修复与复用验证

原项目可继续使用现有记录。新增可选只读对照工具，区分同版缺项、冲突、修复、退化和方法漏用。跨主机返回按原回合核验，角色交替确认唯一写入权。新项目模板提示保留恢复点和失效条件。发行包附独立自检和合成交接示例。

不含私有运行环境、常驻服务、审批变更或发布权限。验证对象为本地工具与合成回执，实际业务效果须由使用项目复验。

### English

Compare scoped evidence and costs with an optional read-only CLI. Resume from the original turn, preserve protected outcomes and separate delivery from acceptance. Existing records remain usable. No scheduler, private integrations, automatic promotion or live delivery guarantee.

## v1.4.0 - 2026-10-25

### 中文更新说明

本版保留“总方法 ↔ 分项目改进”以及具体项目内部“项目＋执行”的分层结构，重点把已有原则接到方法选择、实际调用、验收和恢复入口，不另建任务系统或内部管理岗位。

- **适用方法召回：** 按实际对象、操作、已验范围与失效条件选择方法；区分未找到、误匹配、读到未采用、调用失败和获准例外。发现结果不等于运行许可。
- **验收依据校准：** 对分类、摘要和代理指标，先核原始证据与区分性反例，再信任测试结果；实现通过、实际效果和用户认可分开记录。
- **超长上下文减负：** 主入口改为按需引用；保留旧引用地址，增加精简读取视图的来源、遗漏和回退边界。文件体量、实际读取量和自然效果分别说明。
- **交接结算与行动续接：** 发送、接收和压缩恢复均核对最新结案、撤回及替代；旧批注不重派，结果不明先对账。说明进度、结束阶段或完成子任务不自动等于总目标完成。
- **按完整交付评价优化：** 同等验收下比较总耗时、等待、协调与返工，不能用更少调用或 token 单独证明提速。
- **兼容性：** Skill 名称、项目记录格式及既有验证器保持兼容；不要求安装新服务，不绑定特定模型或本机项目注册表。

本次包含结构与既有验证器回归，以及隔离的合成情境检查。它们不能证明所有模型都会正确采用方法，也不构成自然业务提速、零返工或零误调用的保证。具体结果与边界见本版 Release。

### English summary

- Preserves the global/project feedback cycle and each project's strategy/run separation.
- Connects applicable-method discovery to real entrypoints, current authority and observable adoption stages.
- Calibrates classifier, summary and proxy-based acceptance against source evidence and a discriminating counterexample.
- Adds closure-aware handoffs, reliable continuation and compact read-view boundaries for very long histories.
- Uses progressive disclosure while retaining existing reference paths and record/validator compatibility.
- Evaluates delivery optimizations by comparable elapsed time, waiting, rework and quality, not token count alone.

No live installation, business workflow, account configuration, scheduler or external project is changed by downloading this release.

## v1.3.0 - 2026-09-06

- Adds a generative main-contradiction method: identify the relation that most enables or suppresses the desired possibility, preserve effective parts, rewrite the blocking mechanism, and revise from positive and negative feedback.
- Connects exploration, testing, evidence admission, retrieval, reuse, and revision through existing project authorities instead of creating another memory database.
- Makes task continuation explicit: questions, corrections, compatible additions, and local pauses steer an active outcome rather than silently cancelling it; phases and partial outputs are not completion.
- Gives current authority and the latest applicable correction priority while retaining older failures and counterexamples as relevance-triggered evidence.
- Clarifies bounded model and agent routing: host policy chooses the worker, while permissions, acceptance evidence, and completion criteria remain unchanged.
- Adds `continuity-and-learning.md` and updates context compaction, task handoffs, contracts, agent metadata, and public documentation.

## v1.2.0 - 2026-08-31

- Makes the two-level architecture explicitly bidirectional: global methods are localized by each project, and validated project lessons return only as redacted candidates for global review.
- Makes the internal Project/strategy and Execution/run split explicit for each concrete project: both lanes share one project Loop, while execution remains bounded and returns evidence to the project lane.
- Optimizes long-running, very large projects and long context histories through hot/warm/cold context layers, lane-specific compact recovery packets, semantic recovery gates, and receipt invalidation after material change.
- Separates structural validity, observed real effect, and user acceptance into independent claim dimensions; one passing dimension no longer implies the others.
- Requires mutable authority and workflow pointers to resolve against their current owner at validation time; historical identifiers remain frozen fixtures only when declared as such.
- Invalidates recovery and compaction receipts when objective, authority, active workflow, permissions, or acceptance semantics materially change.
- Requires execution feedback to pass through project-local admission before it can become a project lesson or cross-project candidate.
- Strengthens the public privacy boundary: concrete project names, paths, task IDs, account data, private URLs, logs, hashes, and implementation incidents remain outside the reusable Skill.
- Updates the project contract, artifact schemas, promotion policy, handoffs, context lifecycle, and public documentation to reflect the current total-to-project-to-total improvement cycle.

## v1.1.0 - 2026-08-22

- Adds an Explore-Crystallize-Execute-Reflect cycle without creating a second task or conversation store.
- Adds compact reasoning-source, settled-decision, open-design-space, assumption, and reopen fields to task handoffs.
- Requires admission gates before the first governed mutation and recognizes evidence-backed no-action or zero-change outcomes.
- Adds bounded evidence settlement for asynchronous terminal signals and a two-pass baseline/exception convergence method.
- Separates knowledge type from evidence maturity so project facts, thinking operators, Skills, and raw history do not promote by category confusion.
- Adds a record admission test that rejects duplicate, cheaply derivable, transient, or weakly evidenced project records.
- Requires scheduled reviews to propose evidence-backed improvements without manufacturing lessons or automatically rewriting global rules.
- Separates `【项目】` strategy/validation tasks from `【执行】` production/run tasks while keeping one project loop.
- Adds compact project-to-execution and execution-to-project handoff contracts, single-writer governance, and bounded multi-agent rules.
- Adds hot/warm/cold context lifecycle governance for long-running projects.
- Adds recall-first and precision-first compaction, compaction receipts, and an eight-question hot-only recovery gate.
- Separates reversible task archive from dependency-checked, restore-tested, explicitly authorized physical deletion.
- Adds a read-only context-bundle audit script; size and file-count thresholds remain review triggers rather than mutation authority.
- Credits OpenAI Codex for AI-assisted architecture synthesis, drafting, implementation support, validation design, and documentation organization.

## v1.0.0 - 2026-08-09

Initial public release.

- Adds the global-to-project reasoning-loop architecture.
- Defines the boundary between native Codex task state and durable project state.
- Adds Light, Standard, and Full governance modes.
- Adds project initialization and structured-record validation scripts.
- Adds workflow-replacement, recovery, and real-run guardrails.
- Adds local-first review, review-key caching, and model-review budgets.
- Adds evidence-gated cross-project lesson promotion.
- Includes bilingual public documentation and explicit risk boundaries.
