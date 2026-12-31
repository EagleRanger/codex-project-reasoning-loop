# 让一次修正经得住下次使用

从真实成果反查原要求。即使用户没有催促，也查反复返工、未交付项和多余操作。先找能区分两种解释的最小试验。未调用查入口，已调用仍错查方法和判据。换名称或增加条件时，旧经验只作线索。实际结果仍按本次全部要求核对。

保留原失败例、已通过的保护项和能推翻判断的反例。先试删减、合并或复用。交付质量不降，再比较干预、复发、步骤和资源。收益和代价同时出现，分开列。没有有效增益就撤下候选。保留回退，验证下一独立任务的实际调用和最终效果，失效时更新旧经验。跨项目先核条件与反例，未经授权不改规则或排程。

<a id="necessity"></a>
## 先试删，再验收

新开发、重构或有明确重复开销时，由原执行者做两次判断。一次性小事直接验结果，不增加表单、审批或复审对话。

1. 方案成形、写代码前，从现有最短路径倒推。去掉每个新增模块、接口、状态或规则，哪项结果、必要保护或效率会变坏？说不出具体损失就复用、合并或省去。
2. 交付前，从重复职责、读写、埋点、模型传话、重复检查或闲置分支里选最值得动的一处。用隔离副本删、合或替换，沿同一入口比对原成果、保护项、反例和成本。无损且有实际收益才采用，再验真实入口。删后旧错重现就保留必要部分。证据不足保留原法，等下一次自然任务。行数减少不算收益。

沿原回执即可。已有 `task.reuse` 或 `task.change` 为 `development / refactor / architecture / repeated_cost` 时，`review_cycle.py` 提示当前一步。轻量任务用原有 Light 模式。需要机器对照才在 `after.simplified` 点明试删对象，用原 `before/after`、`requirements`、`variations`、`used`、`metrics` 复核。程序不替人判断覆盖范围，也不自动删改。没有结构化回执直接用原项目测试。只写一行结论和原证据位置。周审用独立实绩查复发或成本转移，不重复一次试验来制造独立性。

## 可选的本地对照

简单任务直接核成果，无需另填表。已有结构化回执可在 Skill 目录运行 `python -B scripts/review_change.py`，从标准输入传以下合成示例。

~~~json
{"task":{"basis":{"object":"sample","revision":"R1","gate":"full"},"requirements":{"内容":"/correct","保护":"/kept"}},"before":{"basis":{"object":"sample","revision":"R1","gate":"full"},"correct":false,"kept":true,"metrics":{"steps":4}},"after":{"basis":{"object":"sample","revision":"R1","gate":"full"},"correct":true,"kept":true,"used":true,"metrics":{"steps":2}}}
~~~

`basis` 必须来自原验收，含足以区分工作对象、版本、工作量和条件的字段。脚本只核逐值一致，不能判断取样是否公平。`requirements` 指向原布尔验收字段。`before`、`after` 可各用同版片段数组，缺项保留未知，相反回执先核。`used` 只取真实调用证据。原始材料和账号数据均留本地。

同口径、越低越好的数值可用 `metrics` 的 `interventions`、`recurrences`、`steps`、`resources`、`elapsed_ms` 或重复指定 `--measure steps=/calls` 等。没有记录就留空。多份回执不累加成本。示例只证明修好一项，保护一项，步骤从四变二，结论为 `partial`。输出 `reject` 表示验收失败，`tradeoff` 表示有代价，`prefer_candidate` 仍需独立验证。退出码 0 表示得出判断，绝不自动结案、授予权限或推广。输入不可比或无效时退出 2。

<a id="cycle"></a>
## 项目日常自检和跨项目复盘

在 Skill 目录运行 `python -B scripts/review_cycle.py --input receipt.json`，可直接读取已有 UTF-8 回执。省略 `--input` 时沿用标准输入。退出码 0 只表示生成了报告。脚本不联网、不改任务。执行、授权和最终验收仍归原项目。

**还没动手。** 先查已有办法。输入 `{"task":{"reuse":{}}}` 会提示依次核对本地、官方和成熟项目。执行者先简报能用什么、差在哪、怎么选。已有 `source` 只代表查过，写明 `design` 才代表借用了设计。涉及外部代码时核实来源、许可和依赖，隔离验证。业务判断用自己的数据检验。

**第一次运行。** 下面的回执可直接存为 `receipt.json`。当前结果符合原要求，且调用的实现与所选 `id` 一致。没有 `before`，变化仍为 `unknown`。只传 `{"state":"in_flight"}` 就能保留在途任务。

~~~json
{
  "task":{"basis":{"revision":1},"requirements":{"读取":"/read","原件不变":"/preserved"},"reuse":{"source":"existing reader","design":"read only","id":"reader"}},
  "after":{"basis":{"revision":1},"read":true,"preserved":true,"reuse_id":"reader","used":true}
}
~~~

首次验证只用 `after`。同版对照再带 `before`。更换实际实现时核对 `reuse_id`，调用不符就回查入口。修复接回、试删指令和比较候选都要有原记录。当前成果失败先修实际问题，再比较提速方案。

**做对后找改进。** 下例中原来五步，`after` 三步，`short` 两步却需要人多确认一次。程序建议用另一个独立样本试三步方案。`selected` 为空就保留原法。只比较已实际使用、原质量全部保留、四项成本齐全且没有新增代价的方案。并列或各有优劣时不强选。修复旧错与节省成本分开核。

~~~json
{
  "task":{"basis":{"revision":2},"requirements":["/correct","/kept"]},
  "before":{"basis":{"revision":2},"correct":true,"kept":true,"used":true,"metrics":{"steps":5,"resources":8,"interventions":0,"recurrences":0}},
  "after":{"basis":{"revision":2},"correct":true,"kept":true,"used":true,"metrics":{"steps":3,"resources":7,"interventions":0,"recurrences":0}},
  "candidates":{"short":{"basis":{"revision":2},"correct":true,"kept":true,"used":true,"metrics":{"steps":2,"resources":6,"interventions":1,"recurrences":0}}}
}
~~~

- `candidates` 加上 `after` 最多试四个完整结果。单条删减用 `without_rule` 指定原指令，各回执给出 `instructions` 全文和 `used:true`。同一 `basis` 中需有 `model`、`effort`、`input_sha256`。只允许指定行消失。回执由项目提供，脚本不执行其中内容。
- 保留本期目标，阶段交接只补原卡没有的差距、证据和下一步。
- 在途、待回、暂停或已取消时，`state` 填 `in_flight`、`pending`、`paused` 或 `cancelled`，保留原项。`needs_owner:true` 只提示联系原负责人，不发送消息。

**清单全过，成果仍错。** 给上例加 `"issue":true`，应返回 `repair_check`。修正检查后用同一判据重放旧件和新件。下例在 `--root` 指定的受信任测试目录核对 `sample.txt`，文件内容为三个字节 `abc`，无换行。原错例从失败变为通过，正常例保持通过，且回执与当前文件一致，才提示接回原任务。自己使用时替换为实际回执与文件指纹。指纹只能确认版本，内容正确性仍须由原测试验证。

~~~json
{
  "project":"alpha",
  "task":{"basis":{"revision":3},"requirements":{"missing":"/complete","normal":"/kept"}},
  "before":{"basis":{"revision":3},"complete":false,"kept":true},
  "after":{"basis":{"revision":3},"complete":true,"kept":true,"used":true,"artifact_sha256":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"},
  "repair":{"signal":"acceptance_gap","failed":"missing","control":"normal"},
  "artifact":{"path":"sample.txt","sha256":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"}
}
~~~

<a id="files"></a>
### 多份成果和实际调用的文件

正文、附件和程序都可能换版。已有清单时，运行 `python -B scripts/review_cycle.py --input receipt.json --root DIR`。只指定受信任的本地目录。上面的单文件格式仍然可用。

- 在 `task.artifacts` 写本次应交文件，在 `task.entries` 写应使用的入口文件。两组可以分别选用。每组是非空的“相对路径 → 小写 SHA-256”映射，路径用 `/` 分隔。沿用单文件 `artifact` 时可加 `task.entries`，不要同时写 `task.artifacts`。
- 从实际回执取 `after.artifacts` 和 `after.entries`。例如，`sample.txt` 内容仍为 `abc` 时，成果映射为 `{"sample.txt":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"}`。还有附件就另加一项。每份当前回执和候选都要覆盖所选组里的全部文件。入口另需真实的 `used:true`。只删一条指令做对照时，旧回执也要符合相同文件条件。
- 缺项看 `verify_result`，版本冲突、文件缺失或未指定可信目录看 `recheck_version`，调用未证实看 `check_entry`。只有入口证据不能接回修复。原来要求的变化样本缺失或相互矛盾，也要先补验。单文件普通验收提供了 `after.artifact_sha256` 时，若与 `artifact` 冲突会提示重查。
- 同号复发或阶段变化时，把这次复验的批次或阶段放进共同的 `basis`，用本次判据重测旧错例。以原任务确认范围和暂停状态。脚本无法识别未声明的文件、伪造的回执或未标出的新阶段，也不会执行入口程序。多份成果的摘要只按不同内容的指纹集合计算，路径和入口留在本地。

**English.** Optionally provide nonempty `task.artifacts` and/or `task.entries` maps from relative paths to lowercase SHA-256 digests. Use forward slashes under a trusted `--root`. Keep the existing single `artifact` or use `task.artifacts`. Each current receipt and candidate must independently report matching maps under `artifacts` and `entries`, with `used:true` for entries. A single-rule comparison also checks the baseline maps. Include a new stage or attempt in the common `basis` when replaying a defect. File checks establish version agreement only. The project supplies reliable run evidence and the required scope.

**定期复盘。** 从项目复验结果只取 `summary`，将这些对象放进 `{"summaries":[...]}` 传给同一命令。用项目代号，文件指纹也仅在已授权的范围内传递。不同项目、不同证据才提示查共因。上次的 `signals` 可作为 `previous` 传入，避免重复提示。`acceptance_gap` 表示验收漏错，`repair_entry` 表示漏调方法，`reopen_method` 表示调用后仍错，`lost_protection` 表示原有功能退化。来源和因果关系由项目核查，摘要不能证明不同团队独立验证过同一方法。

**English.** Run `python -B scripts/review_cycle.py --input receipt.json` or pipe JSON on stdin. The first example checks a single run without inferring improvement. The second compares alternatives and suggests `after` for a fresh trial. For recovery, add `--root .` in a trusted sample directory containing `sample.txt` with exactly the bytes `abc`. Change the file to see `recheck_version`. A verified recovery suggests resuming the original task. Only the optional `summary` belongs in an authorized periodic review. Send a `summaries` array and optionally the last `signals` map as `previous`. The output is advisory.

<a id="impact"></a>
## 先定位影响范围

有组件清单时，用 `python -B scripts/review_impact.py before.json after.json --changed core`。两份文件沿用 [COMPONENTS.json](component-registry.md) 的 `components` 数组。程序对照每项的 `id`、`dependencies` 和其余登记内容。仅源码改变时用 `--changed` 指明组件，可重复指定。已删除的组件仍查旧调用方，循环引用只走一次。输出的 `missing_after` 是当前未解析的依赖。

登记关系只能提示检查范围。动态调用、实际装载版本和业务结果要从项目入口核实。缺少登记时直接沿受影响的调用方复验，无需先补整套清单。

<a id="variations"></a>
## 验证同类变化

从一个已经成立的结果出发，挑最可能出错的假设。改变顺序、名称或附加字段时，核原有结果能否保留。改变身份、期限或前置条件时，核原本允许的动作能否正确停下。未识别的对象先留原因和恢复条件。独立结果可以保留。若整批必须一起成立，任何影响共同前提的缺口都要留待核实。

### 从现有入口运行

在 Skill 目录执行 `python -B scripts/review_variations.py --demo`。项目已有离线提取函数时，也可从 `scripts` 目录使用下面的方式。只向可信、可重复的本地函数传入合成输入。不要为了比较重做已有外部操作。

~~~python
from review_variations import run_cases

def ready(items):
    return sorted(r["id"] for r in items if r.get("current") is True)

a = {"id": "A", "current": True}
b = {"id": "B", "current": True}
cases = {
    "original": {"input": [a, b], "expected": ["A", "B"]},
    "reordered": {"input": [b, a], "expected": ["A", "B"]},
    "expired": {"input": [a, dict(b, current=False)], "expected": ["A"]},
}
assert run_cases(cases, ready)["status"] == "pass"
~~~

### 从修前修后回执运行

沿用 `review_change.py`。在 `task.variations` 中预先写每一项的预期观察值。`before.variations` 和 `after.variations` 记录实际观察值。数字、布尔值和字符串分开核对。对象忽略键顺序，列表保留顺序。用 `null` 或缺项表示未验证。只有事先明确的探索项才用 `explore: true`，不得把必须保留的条件降成探索项。

~~~json
{
  "task": {
    "basis": {"object":"batch","revision":"R1","gate":"test-set-1"},
    "requirements":{"preserve":"/kept"},
    "variations":{"order":{"expected":["A","B"]},"expired":{"expected":["A"]}}
  },
  "before":{"basis":{"object":"batch","revision":"R1","gate":"test-set-1"},"kept":true,"variations":{"order":["B"],"expired":["A"]}},
  "after":{"basis":{"object":"batch","revision":"R1","gate":"test-set-1"},"kept":true,"used":true,"variations":{"order":["A","B"],"expired":["A"]}}
}
~~~

示例中 `order` 恢复，`expired` 保持。两项观察值都符合预期。没有成本记录，不能断言节省了资源。`failed` 指实际结果不符合保护要求，`review` 指探索结果需项目判断，`conflict` 和 `unverified` 分别表示回执冲突及证据不足。只有旧失败有新通过证据时才计入 `recovered`。脚本退出码 0 表示成功生成报告，调用方仍应查看报告中的结论。

### 后续迭代

保存原例、最能暴露错误的一种变化、适用范围及证据位置。回到原项目测试或现有自动流程复用。记录已经独立验证的结果和待恢复的部分，改变输入版本时重核必要项。复盘重点是下一份同类任务能否沿用现有接口，遇到相同问题时优先修实际入口。

## 后台工作与定期复盘

已送达、能正式回报且能保留返回点时，先办其余工作。结果、故障或需判断的取舍到达后，从原步骤接回。无回执先核目标、进度及在途动作。普通工具取结果、必要授权和新增范围不计作空等或催办。没有可靠回报路径，就明确说明未完项和恢复条件。

沿项目已有复盘接续未结项，拿实际新任务验证修正。相似现象不证明同因。不要为补指标开业务、收集聊天或另建监控。

### Compare like with like

Use `metrics.elapsed_ms` for comparable end-to-end time. If only one side is timed, time is unknown. If neither was timed, the existing four measures still apply. A shorter procedure that takes longer is a trade-off. Explicit execution failures invalidate an apparent win. Compare each alternative against the same control, preserve alternatives when costs conflict, and test a winning change on another real input. Rewording a receipt or repeating the same sample is not evidence of transfer.
