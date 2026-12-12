# Task lanes and handoff

Use two native task labels inside one project-specific loop when research, strategy, validation, and real execution otherwise interfere with each other.

## Lane contract

### Project/strategy lane (`【项目】`)

Own:

- project framing, research, assumptions, and strategy;
- isolated idea tests and candidate workflow validation;
- root-cause analysis of execution feedback;
- active workflow selection and replacement approval;
- canonical `PROJECT_LOOP.md`, `STATE.md`, decisions, lessons, and global candidates.

Do not use this lane as the routine scheduled operator. A project-lane experiment remains `validation_only` until a separate real-run handoff names the accepted workflow and authority.

### Execution/run lane (`【执行】`)

Own:

- one scheduled or concrete production objective;
- current run authority, target, inputs, and stop conditions;
- verified active workflow execution;
- direct evidence, terminal status, cleanup, containment, and feedback.

Do not choose a new strategy, widen permissions, change risk or resource limits, activate a candidate workflow, revive a blocked route, or modify global rules. Use only pre-approved recovery actions. Return any required production-logic change to the project lane.

## Project-to-execution packet

Provide the minimum sufficient packet:

```markdown
**Project loop:** stable-loop-id
**Handoff ID:** HO-YYYYMMDD-NNN
**Reasoning source:** native task or artifact pointer
**Active workflow:** immutable identity or version
**Objective:** one bounded outcome
**Authority:** current instruction, contract, or automation binding
**Settled decisions:** choices the run must not reopen
**Open design space:** bounded executor discretion
**Assumptions to test:** falsifiable unknowns
**Inputs and target:** exact scope
**Permitted actions:** explicit boundary
**Acceptance evidence:** observable pass criteria
**Stop conditions:** failure, uncertainty, deadline, or budget
**Rollback or containment:** required safe response
**Report destination:** native task and optional run-record path
**Invalid or reopen when:** authority, input, workflow, target, evidence contract, or stated premise changes
```

Do not copy full project history. Link the current contract and only the relevant decision or lesson.

## Execution-to-project packet

Return:

```markdown
**Run ID:** stable unique run identity
**Handoff ID:** originating handoff
**Workflow identity:** actually resolved version
**Terminal status:** succeeded | failed | interrupted | unknown
**Outcome:** changed | no_action | blocked_before_mutation | effect_unknown
**Observed facts:** direct observations only
**Evidence:** compact pointers, hashes, checks, screenshots, or external-state references
**Evidence settled:** yes | no, plus any pending asynchronous source
**Structural validity:** passed | failed | not_applicable, with evidence limit
**Observed effect:** passed | failed | unverified | not_applicable
**User acceptance:** accepted | rejected | pending | not_applicable
**Deviations:** difference from the packet or `None`
**Containment and cleanup:** completed actions and remaining exposure
**Unresolved questions:** facts the execution lane could not establish
**Proposed follow-up:** optional hypothesis, clearly not an approved strategy
```

The project lane applies the record admission test, diagnoses causes, and decides whether to repair, validate a new candidate, change strategy, or leave the result as a transient run event.

Execution output may nominate a follow-up, but only the project lane may admit it as a project lesson or create a redacted cross-project candidate. The global maintenance task receives candidates, never raw execution packets.

## Multi-agent rules

- Give each agent one bounded responsibility and non-overlapping write scope.
- Let the parent or project lane synthesize; do not require peer-to-peer shared state.
- Use stable task, handoff, run, workflow, and evidence identities.
- Prefer append-only per-run output for concurrent evidence collection and one canonical writer for governance files.
- Bound concurrency, elapsed time, review rounds, and model cost. Stop repeated or decision-irrelevant work.
- Serialize GUI, account, and production resources unless concurrency safety is directly proven.
- Follow the host project's current model-routing policy. A model change never expands authority or lowers acceptance. Prefer a compact evidence packet, reuse the original worker for bounded repair when it retains decisive context, and request independent review only for a named risk.

## Message continuity

- Deliver authority changes, corrections, and execution blockers promptly.
- Delay non-urgent summaries when immediate delivery would interrupt a monitored external action.
- On receipt, classify the message as a question, correction, addition, local pause, or whole-task replacement. Do not treat every new message as cancellation.
- Before handing off an old task, point to the original relevant span through the latest correction; do not rely on the task title or a stale summary.
- Apply [handoff settlement](continuity-and-learning.md#deliver-messages-at-the-right-time) before dispatch and on receipt: reconcile latest closure, withdrawal, replacement and unknown delivery before repeating an action. An old forwarded request is not fresh human authority.

## Recover a cross-host result

- Bind the host and chat together. Confirm the actual sender, authorized target, source turn, request, revision and terminal answer. On a new host, send the minimum authorized context explicitly and read back the first turn. Reuse the original request after timeouts.
- Separate transport acceptance, completion of the original turn and business acceptance. A failed explicit notification says nothing conclusive about a separate platform completion event. Use an observed event only to locate the original reply. Verify all pages, the original input and one complete final answer. Distinguish direct user input from a forwarded task. Never invent a work number from a later receipt.
- For a private artifact, the designated coordinator independently reads the permitted object, checks byte count and SHA-256, and gets a matching acknowledgement from the original project. Reconcile duplicate evidence once. Avoid repeat delivery or polling. No callback, access right or background monitoring is implied.
- For a role change, record the assignment, verify the former writer actually stopped and released its lock, then let the sole successor take over. Separate the last reviewed version from the accepted transfer baseline. Confirm the successor's first effect or blocker. Keep the original permissions and outstanding acceptance checks.
