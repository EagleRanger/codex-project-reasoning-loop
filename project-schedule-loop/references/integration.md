# 接入已有项目

使用 Python 3.10 或更高版本。示例脚本只依赖标准库，可单独运行。由项目负责人维护原计划，用本地可写的 SQLite 文件记录票据；不要把含有私人项目数据的文件提交到仓库。

## 最小接法

下面的代码从本 Skill 的 `scripts/` 目录运行。将 authorize、`execute` 和 `review` 换成自己已有的、可信的函数。计划中的文字只作为数据，勿把任务描述拼成命令执行。

```python
from schedule_loop import Grant, Schedule


def run_project(plan, previous, authorize, execute, review):
    db = Schedule("progress.sqlite", plan["project"])
    try:
        revision = db.set_plan(plan, previous=previous)
        # authorize checks the actual scope and returns approved IDs.
        steps = authorize(plan, revision)
        grant = Grant(plan["project"], revision, frozenset(steps))
        return db.drive(grant, execute, review)
    finally:
        db.close()
```

- `grant.steps` 为调用方核实授权后提供的步骤 ID 集合。先展示或读取计划时只用 `view()`。计划修订要提供上一次的计划版本，传入旧版会被拒绝。不要让不可信的计划提供自己的授权或回调函数。
- `execute(job)` 执行一次，使用 `job["ticket"]` 作为稳定操作号。交给可重复提交的外部系统时，核实其幂等语义。证据用本地回执位置或实物摘要。交接的发出或对话结束都不等于交付。
- `review(job, result)` 独立打开结果，返回 `("accepted", evidence)` 或 `("rework", reason)`。有独立审核岗位的项目仍由原岗位决定。首次明确退修后，同次运行允许一次修正，修正依据在 `job["previous"]`。重复失败会返回 `review_failure`，先处理首个偏差，修订对应步骤的输入或方法版本并重新核实授权。重启和单纯调整优先级不会解除同一输入的停点。外部写入结果不明不能当作退修。
- 同一项目一次只允许一张在途票。优先级大的合格步骤先执行，同级沿用计划顺序。一旦领取即按在途处理，暂停在安全点生效，不清除在途记录。输入、验收标准或依赖变动会影响下游。新一轮执行应使用新版本号，不要重复使用已经表示过其他输入的版次。

## 等回件和处理意外中断

异步宿主先执行 `job = db.claim(grant)`。只在 `job["action"] == "execute"` 时提交一次。收到结果后核原执行者、原单、版本和实物，执行 `db.record(job, "accepted", evidence)`。回件触发时重新读计划，核最新授权后再执行 `drive` 或 `claim`。没有可用事件源时，在下次进入原项目时执行这一步。

若进程在提交后退出，`db.pending()` 会返回原票身份。在原系统按票查实际效果，不能通过再次调用执行函数探测。核实过的同版结果可用该票登记，重复回执不产生第二次效果。同票不同结论会被拒绝。输入已被替代时，仅在原操作的实际影响已经核清后，按旧票登记 `superseded` 和依据，再核新版计划。

本地账本不能证明外部操作安全，也不提供分布式锁、自动分配账号或修改审批。多机项目应保留现有的唯一写入方。用不同项目 ID 或独立文件隔离不同项目。

## 与管理 Loop 配合

`complete` 表示所有声明的步骤均已有通过记录。要验证任务本身是否满足人的要求，请把实际交付、遗漏检查和用户指定的审核写进最后一步。比较两次执行的效果时，让管理 Loop 读取同一验收口径的前后证据。未观察到的成本保留未知。
