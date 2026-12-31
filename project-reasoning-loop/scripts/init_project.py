#!/usr/bin/env python3
"""Create missing project-reasoning artifacts without overwriting user files."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path


TEMPLATES = {
    "STATE.md": """# Project State

Updated: YYYY-MM-DD

## Objective

## Current truth

## Active work

## Risks and blockers

## Rejected approaches

## Next checkpoint
""",
    "DECISIONS.md": """# Decisions

Append durable decisions using the schema in the project-reasoning-loop Skill.
""",
    "LESSONS.md": """# Project Lessons

Keep scoped evidence, the effective fix, a counterexample and what would invalidate it. Verify reuse on the next independent task.
""",
    "GLOBAL_CANDIDATES.md": """# Cross-Project Reasoning Candidates

These are proposals only. Promotion requires evidence, boundary analysis, and user approval.
""",
}


def project_loop_template(loop_id: str) -> str:
    return f"""# Project Loop Contract

**Loop ID:** {loop_id}
**Status:** active
**Global loop:** project-reasoning-loop
**Updated:** {date.today().isoformat()}

## Identity and scope

- Native Codex project or local-folder identity:
- Related task/chat lanes and distinct outcomes:
- Objective:
- Acceptance evidence:
- Non-goals:

## Authority map

- Current user objective or project contract:
- Roadmap or phase plan:
- Active workflow or implementation pointer:
- Current evidence and run records:

## Task lanes and handoff

- Project/strategy lane (`【项目】`) and canonical write ownership:
- Execution/run lane (`【执行】`) and permitted scope:
- Cognitive phases and crystallization gate: Explore, Crystallize, and Reflect stay in the project lane; Execute stays in the execution lane. Define the reasoning source, settled decisions, open design space, assumptions to test, and reopen conditions before execution.
- Project-to-execution packet location or rule:
- Execution-to-project feedback location or rule:
- Parallel-safe work and serialized resources:
- Escalation path for blocked or strategy-changing execution:

## Inbound from global loop

- Applied or localized methods:
- Relevant methods rejected and why:

## Execution and recovery

- Local validation gates and evidence limits:
- Quality-review triggers and maximum scope:
- Review-policy version, budget, receipt, invalidation, and stop conditions:
- Current side-effect authority and shared-resource ownership:
- Irreversible-action containment and unknown-run reconciliation:
- Rollback and recovery (current version, remaining outcome and safe return point):
- Per-run manifest policy:

## Project-owned improvement

- At ordinary completion use the original outcome, repeated error, handoff and cost receipts; review success as well as failure. Pick one evidenced opportunity, trial-delete with the original owner, then validate the real entry. The existing weekly review uses the same evidence; no separate form or run.
- Ordinary review returns go directly to execution. Recurring errors or an acceptance-check gap go to the original project owner; code repair uses the original developer. Only unresolved shared causes go to central management. Preserve original event/version and recheck the original task.
- Keep validated low-frequency protections. Replace or retire default lessons only with scoped counterevidence or a measured superior substitute; retain history and restore path.

## Outbound to global loop

- Candidate queue: `.project-reasoning/GLOBAL_CANDIDATES.md`
- Project-specific content that must remain local:

## Current phase and next checkpoint

- Current phase:
- Next falsifiable checkpoint:
- Pass/fail signal:
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root")
    parser.add_argument(
        "--loop-id",
        help="Stable project-specific loop identifier (defaults to <root-name>-project-loop)",
    )
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    target = root / ".project-reasoning"
    target.mkdir(parents=True, exist_ok=True)
    loop_id = args.loop_id or f"{root.name}-project-loop"
    templates = {"PROJECT_LOOP.md": project_loop_template(loop_id), **TEMPLATES}

    created: list[str] = []
    preserved: list[str] = []
    for name, content in templates.items():
        path = target / name
        if path.exists():
            preserved.append(name)
            continue
        path.write_text(content, encoding="utf-8", newline="\n")
        created.append(name)

    print(f"Project reasoning directory: {target}")
    print("Created: " + (", ".join(created) if created else "none"))
    print("Preserved: " + (", ".join(preserved) if preserved else "none"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
