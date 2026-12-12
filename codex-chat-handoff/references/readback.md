# 只读核收

先按既有授权确认宿主和对话绑定。新建时明确本机或云端，首条显式给出目标、版本、范围和返回点，回读确切首回合。换项目先在隔离环境验证双方原生身份与目标。发送受理、执行终态和业务验收分别留证。

- 回调只帮助找回原回合。一次显式通知返回 404，只能证明这次通知失败。不能由此推断平台完成事件必然缺失，也不能从一次成功推断全局监听或必达。缺回执沿原授权查原件，不增轮询。
- 取全原回合分页，核唯一来件、真实发件方及其后唯一完整终答。直派沿用户输入，委托沿发件身份及同号同版。后续核收号不能冒充原业务号。已交付不重发。接替角色先确认旧方停写并释放锁，区分已审版和接手版，核唯一接手方的首个实际结果。
- 需要私有文件中转时，指定协调方独立读取获准原件，核字节数和 SHA-256，再让原项目按同号同版确认。文件存在、收到通知或协调方口头表示均不足以证明业务交付。未获验收的部分沿原单接回。

## 本地证据比较

在 Skill 目录运行 `node scripts/readback.cjs`，标准输入传 JSON。下例是合成的直派回读，只测试程序，不是授权。实际工作中，由可信宿主从原单和已核实的绑定提供 `expected`，从完整原生回读另取 `origin`。不要从同一份来件复制两侧。`host` 和 `thread` 是地址对。使用原输入和终答未截断 UTF-8 字节的 SHA-256 小写十六进制值，原文保留在项目。

~~~json
{
  "expected": {
    "kind":"direct","producer":{"host":"cloud","thread":"sample"},"target":{"host":"cloud","thread":"sample"},
    "turn":"turn-a","inputId":"question","messageId":"answer",
    "inputSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "origin": {
    "kind":"direct","producer":{"host":"cloud","thread":"sample"},"target":{"host":"cloud","thread":"sample"},
    "turn":"turn-a","inputId":"question","messageId":"answer",
    "inputSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "answerSha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "status":"completed","pagesComplete":true,"inputCount":1,"finalCount":1,"finalAfterInput":true,
    "truncated":false,"inputType":"user","delegationCount":0
  }
}
~~~

`direct` 的 `producer` 是收到用户输入的原聊天。用户确有原号和版本时两侧同填 `work` 与 `version`。`delegated` 需要这些字段，`producer` 为真实发件方，`target` 为收件方，`inputType` 为 `delegation`，`delegationCount` 为 1。传入同一事项上次输出 `previous` 可区分重复与冲突。程序不保存历史。

独立核收仅用于有原号和版本的材料。`expected` 增加 `coordinator` 地址和 `artifact:{bytes,sha256}`。顶层 `coordinator` 与 `ack` 均需匹配 `work,version,turn,messageId,bytes,sha256,receiptId`。协调记录另含 `reader` 地址和 `independentRead:true`。原项目回执另含 `from` 协调方地址、`to` 原目标、`ackTurn` 回执回合和 `observed:true`。示例见 [隔离测试](../scripts/readback.test.cjs)。

`answer_observed` 和 `already_observed` 表示输入记录一致，`independent:true` 仅表示附加核收记录也一致。`unverified` 退出 2。比对器不获取原件，不能验证提供者身份，不发信、不改账、不启动业务。跨主机实际投递、重复消费控制、业务验收与审批由原宿主负责。
