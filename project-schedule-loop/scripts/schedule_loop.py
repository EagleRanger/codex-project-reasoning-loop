"""Local, event-driven project scheduler. No shell, network, watcher or automatic approval."""
import argparse
import hashlib
import json
import sqlite3
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected a non-empty identifier or text")
    return value


def compile_plan(plan):
    """A priority edit reorders work. A changed input invalidates its descendants."""
    project, goal = name(plan["project"]), name(plan["goal"])
    steps = plan["steps"]
    if not isinstance(steps, list) or not steps or type(plan.get("paused", False)) is not bool:
        raise ValueError("expected steps and an optional boolean pause")
    tasks = {}
    for task in steps:
        key = name(task["id"])
        name(task["revision"])
        name(task["accept"])
        needs = task.get("needs", [])
        if (key in tasks or not isinstance(needs, list) or any(not isinstance(n, str) for n in needs)
                or len(set(needs)) != len(needs) or type(task.get("priority", 0)) is not int
                or type(task.get("paused", False)) is not bool):
            raise ValueError("duplicate id, invalid dependency, priority or pause")
        tasks[key] = task
    pins = {}
    while len(pins) != len(tasks):
        pending = [k for k, t in tasks.items() if k not in pins and set(t.get("needs", [])) <= pins.keys()]
        if not pending:
            raise ValueError("cycle or missing prerequisite")
        for key in pending:
            t = tasks[key]
            spec = {k: v for k, v in t.items() if k not in ("priority", "paused", "needs")}
            pins[key] = digest([project, goal, spec, sorted(pins[x] for x in t.get("needs", []))])
    return tasks, pins


@dataclass(frozen=True)
class Grant:
    """Issued by the trusted caller for one revision, never read from a plan."""
    project: str
    revision: str
    steps: frozenset

    def __post_init__(self):
        name(self.project)
        name(self.revision)
        if not isinstance(self.steps, frozenset) or not all(name(k) for k in self.steps):
            raise ValueError("an immutable set of approved step ids is required")


def project_view(plan, receipts=()):
    tasks, pins = compile_plan(plan)
    latest, failures = {}, {}
    active = []
    for record in receipts:
        if record["project"] != plan["project"]:
            continue
        key = record["step"]
        if record["outcome"] == "pending":
            active.append(record["ticket"])
        if pins.get(key) == record["pin"]:
            latest[key] = record
            if record["outcome"] == "rework":
                failures[key] = failures.get(key, 0) + 1
    accepted = {k for k, v in latest.items() if v["outcome"] == "accepted"}
    ready, waiting = [], {}
    for key, task in tasks.items():
        if key in accepted:
            continue
        missing = [x for x in task.get("needs", []) if x not in accepted]
        if task.get("paused") or plan.get("paused"):
            waiting[key] = "paused"
        elif missing:
            waiting[key] = missing
        elif failures.get(key, 0) >= 2:
            waiting[key] = "review_failure"
        elif latest.get(key, {}).get("outcome") == "pending":
            waiting[key] = "reconcile"
        else:
            ready.append(key)
    ready.sort(key=lambda k: -tasks[k].get("priority", 0))
    action = ("paused" if plan.get("paused") else "reconcile" if active else
              "complete" if len(accepted) == len(tasks) else "ready" if ready else
              "review_failure" if "review_failure" in waiting.values() else "wait")
    return {"project": plan["project"], "action": action, "ready": ready, "waiting": waiting,
            "accepted": sorted(accepted), "pending": active, "next": ready[0] if action == "ready" else None}


class Schedule:
    """Pass an owner-controlled SQLite file. Preserve it across turns and restarts."""
    def __init__(self, file, project):
        self.project = name(project)
        self.db = sqlite3.connect(file, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS loop_plans(project TEXT PRIMARY KEY, revision TEXT, body TEXT);
        CREATE TABLE IF NOT EXISTS loop_steps(ticket TEXT PRIMARY KEY, project TEXT, step TEXT,
            pin TEXT, outcome TEXT, evidence TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS loop_one_active ON loop_steps(project) WHERE outcome='pending';
        """)

    def close(self):
        self.db.close()

    @contextmanager
    def _lock(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def _plan(self):
        return self.db.execute("SELECT revision,body FROM loop_plans WHERE project=?", (self.project,)).fetchone()

    def _receipts(self):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM loop_steps WHERE project=? ORDER BY rowid", (self.project,))]

    def set_plan(self, plan, previous=None):
        """First registration or compare-and-swap. Never erase prior work."""
        if plan["project"] != self.project:
            raise ValueError("wrong project")
        compile_plan(plan)
        body = encode(plan)
        with self._lock():
            current = self._plan()
            if current and current["body"] == body:
                return current["revision"]
            if (current and current["revision"] != previous) or (not current and previous is not None):
                raise ValueError("stale plan revision")
            revision = uuid4().hex
            self.db.execute("INSERT OR REPLACE INTO loop_plans VALUES(?,?,?)", (self.project, revision, body))
            return revision

    def view(self):
        with self.db:
            self.db.execute("BEGIN")
            row = self._plan()
            if row is None:
                raise ValueError("no plan for this project")
            return dict(project_view(json.loads(row["body"]), self._receipts()), revision=row["revision"])

    def claim(self, grant):
        """Only the owner supplies an explicit grant for this exact revision."""
        if not isinstance(grant, Grant) or grant.project != self.project:
            raise ValueError("missing grant or wrong project")
        with self._lock():
            row = self._plan()
            if not row or row["revision"] != grant.revision:
                return {"action": "replan"}
            plan = json.loads(row["body"])
            history = self._receipts()
            view = project_view(plan, history)
            key = view["next"]
            if not key:
                return view
            if key not in grant.steps:
                return {"action": "needs_authority", "step": key}
            tasks, pins = compile_plan(plan)
            previous = next((x for x in reversed(history) if x["pin"] == pins[key]), None)
            ticket = uuid4().hex
            self.db.execute("INSERT INTO loop_steps VALUES(?,?,?,?,'pending',NULL)",
                            (ticket, self.project, key, pins[key]))
            return dict(action="execute", project=self.project, revision=grant.revision, ticket=ticket,
                        step=key, pin=pins[key], spec=tasks[key], previous=previous)

    def record(self, job, outcome, evidence):
        """Call only after checking the real result. Lost acknowledgments stay pending."""
        if outcome not in ("accepted", "rework", "superseded"):
            raise ValueError("unknown outcome; reconcile the original ticket")
        name(evidence)
        with self._lock():
            prev = self.db.execute("SELECT * FROM loop_steps WHERE ticket=?", (job["ticket"],)).fetchone()
            if (not prev or self.project != job["project"] or
                    any(prev[k] != job[k] for k in ("project", "step", "pin"))):
                raise ValueError("unmatched ticket")
            if prev["outcome"] != "pending":
                if (prev["outcome"], prev["evidence"]) == (outcome, evidence):
                    return "already_recorded"
                raise ValueError("conflicting receipt")
            _, pins = compile_plan(json.loads(self._plan()["body"]))
            current = pins.get(job["step"]) == job["pin"]
            if current == (outcome == "superseded"):
                raise ValueError("recheck input version and prior effects")
            self.db.execute("UPDATE loop_steps SET outcome=?,evidence=? WHERE ticket=?",
                            (outcome, evidence, job["ticket"]))
            return outcome

    def pending(self):
        """Only return identities for readback. Never issue another execution."""
        return [row for row in self._receipts() if row["outcome"] == "pending"]

    def drive(self, grant, execute, review):
        """Trusted project functions only. An exception leaves a durable pending ticket."""
        while True:
            job = self.claim(grant)
            if job["action"] != "execute":
                return job
            # Isolate the original identity from accidental edits by the executor.
            result = execute(json.loads(encode(job)))
            verdict, evidence = review(json.loads(encode(job)), result)
            if verdict not in ("accepted", "rework"):
                return {"action": "reconcile", "ticket": job["ticket"]}
            self.record(job, verdict, evidence)
            if verdict == "rework":
                if job["previous"] and job["previous"]["outcome"] == "rework":
                    return {"action": "review_failure", "step": job["step"], "evidence": evidence}


def demo():
    plan = {"project": "sample", "goal": "Check every row before delivery", "steps": [
        {"id": "load", "revision": "1", "accept": "four distinct rows"},
        {"id": "check", "needs": ["load"], "revision": "1", "accept": "keep the fourth row"},
        {"id": "deliver", "needs": ["check"], "revision": "1", "accept": "reviewed summary"}]}
    path = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        db = Schedule(folder / "demo.sqlite", plan["project"])
        revision = db.set_plan(plan)

        def execute(job):
            key = job["step"]
            path.append(key)
            target = folder / (job["ticket"] + ".json")
            if key == "load":
                data = [1, 2, 3, 4]
            elif key == "check":
                rows = json.loads((folder / "rows.json").read_text())
                data = rows if job["previous"] else rows[:3]
            else:
                data = sum(json.loads((folder / "checked.json").read_text()))
            target.write_text(encode(data))
            return target

        def verify(job, file):
            actual = json.loads(file.read_text())
            expected = 10 if job["step"] == "deliver" else [1, 2, 3, 4]
            if actual != expected:
                return "rework", "Missing fourth row"
            if job["step"] != "deliver":
                file.replace(folder / ("rows.json" if job["step"] == "load" else "checked.json"))
            return "accepted", digest(actual)

        try:
            grant = Grant(plan["project"], revision, frozenset({"load", "check", "deliver"}))
            result = db.drive(grant, execute, verify)
            return dict(result, trace=path, synthetic=True)
        finally:
            db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--plan", type=Path, help="Preview a JSON plan without starting work")
    modes.add_argument("--demo", action="store_true", help="Run a temporary local example")
    args = parser.parse_args()
    data = demo() if args.demo else project_view(json.loads(args.plan.read_bytes()))
    print(json.dumps(data, ensure_ascii=False, indent=2))
