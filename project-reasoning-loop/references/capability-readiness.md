# 能力验收

换机、换项目、改入口或权限、发生故障时，先核最可能失效的一步。普通任务复用同版证据。原任务决定范围和授权，程序只读证据，不能发件、改权限或代签。

## 找入口

`python -B scripts/review_environment.py --input discovery.json` 只查点名的根、指定路径、PATH 及 Windows 应用登记。输入可含 `skill`、`skill_roots: [{scope, path}]`（project/user/plugin/other，绝对路径），或 `software: [{id, executables, paths, display_terms}]`。文件存在只算候选。没找到先核非默认安装位置。遇同名，查原生任务实际选中的文件和摘要。迁移只合并共用变化，保留本地适配，不复制权限。

## 核结果

`python -B scripts/review_cycle.py --input receipt.json --root 可信项目目录`。在原 `task.capability_review` 声明要求，在 `after.capability_observations` 附已有事实。也可单独传 `{"capability_review": {...}}`。默认简报，`detail: true` 查证据。任务暂停、在途或取消时保留原状态。按下表只验目标所需的最高阶段及其前置。

| 阶段 | 来源 | 必须区分 |
|---|---|---|
| installed | file_manifest | 当前机器、能力、版本及入口摘要 |
| identified | native_discovery | 项目实际选中，不能用清单代替 |
| adapted | local_probe | 本机依赖、路径和权限 |
| invoked | native_invocation | 本次真实调用，设置保存不算 |
| achieved | effect_observation / business_result | 实际成果，不能只凭接口成功 |
| stable | lifecycle_observation | 对应场景独立运行，短期可用不能证明常驻 |

- 合同给出 `owner`、`mode`（observed、historical、synthetic）、`required` 数组及 `target`。目标含 `host, project, capability, version, entry_sha256, discovery_revision, environment_revision, run`。版本或宿主不明就先查证，不拼造身份。
- `observations` 每项用 `stage, source, passed, mode, id, ref, scope`。scope 沿该条实际发生时的目标。现场选中须带 `selected_entry_sha256`。本地实物可加 `pin: {path, sha256}` 核根内相对路径。调用方负责核来源。历史与合成结论不得作为现场验收。
- 要求稳定才指定 `stability_cases`。每个 case 用独立于当前 run 的记录。只在相关任务指定 `quality`，如 `{"visible_windows":{"max":0,"min_seconds":20}}`。取同次运行的 `stage=quality, source=runtime_measurement, metric, value, duration_seconds`。零容忍项一旦出现即失败，短时平静不能证明通过。
- 直接依赖放 `dependencies`，每项含 id、owner 和独立合同。沿原 impact 或组件登记核上下游，不抄整张依赖图。原负责人修，原任务复验。
- 同一动作的 `routes` 给 id、owner、condition、authorization=confirmed、authorization_ref，及布尔 supported、target_matches、within_scope、preserves_owner。只列正式可用且已获准的候选，原界面也可入选。实际执行前核当前授权。`attempts` 用 route、condition、result、ref 和已有 event_id。unknown 先按原号 native_readback，只有 resolved_not_written 可重新考虑。已执行只验成果，不换路再写。确有障碍用 `boundary` 绑定 kind（authorization、external_dependency、unsupported、unsafe）、verified、owner、ref、scope，只停相关动作。

## 只重验变化部分

单独传 `capability_trigger` 或把 `trigger` 放进合同。用 previous、current（嵌入时取 target）、events。new_host、entry_changed 重核入口，new_project 重核选中，permission_changed、dependency_changed 从适配开始，lifecycle_changed 核稳定性。变更应同步相应修订。切换 run 时核调用与效果，并用 stability_runs 排除与当前重合的旧证明。quality_anomaly、repeated_failure、receipt_conflict 定向查副作用、首个失败点、冲突原件。normal_result 无变化不重扫。

同次调用的简报依赖调用方持有原合同；独立跨对话传递须附项目/原任务与事件号、对象版本及证据指针，必要时取已有 detail: true。未知操作的原 event_id 缺失时先核原生回执，不能靠空号或另一事件解锁重试；同号同结论原生对账回放不重复处理，成功之后的不同未知事件仍须对账。

同一路径可能有多笔尝试。已成功的旧件迟到，仍保留其成功事实。另一笔结果未知，只核该笔原号；确认该笔未写入不能撤销已知成功。缺号时留待对账，不补造编号。待审批、在途、已提交或结果不明的回执，不作为提速收益。
