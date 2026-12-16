"""Find review candidates using both sides of a component registry change."""
from __future__ import annotations

from collections import defaultdict
import json
import sys
from pathlib import Path


def unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return values


def index(registry):
    if not isinstance(registry, dict) or not isinstance(registry.get("components"), list):
        raise ValueError("Supply a registry with a components array")
    result = {}
    for row in registry["components"]:
        if not isinstance(row, dict):
            raise ValueError("Expected a component object")
        key, deps = row.get("id"), row.get("dependencies", [])
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError("Component identity is missing or duplicated")
        if not isinstance(deps, list) or any(not isinstance(d, str) or not d.strip() for d in deps):
            raise ValueError("Expected dependency IDs")
        result[key] = dict(row, dependencies=sorted(set(deps)))
    return result


def links(rows, seeds):
    users = defaultdict(set)
    for key, row in rows.items():
        for dependency in row["dependencies"]:
            users[dependency].add(key)

    def expand(neighbors):
        seen = set(seeds)
        pending = list(seeds)
        while pending:
            for other in neighbors(pending.pop()):
                if other not in seen:
                    seen.add(other)
                    pending.append(other)
        return seen - seeds

    return (expand(lambda k: rows.get(k, {}).get("dependencies", [])),
            expand(lambda k: users.get(k, ())), set(users) - rows.keys())


def impact(before, after, changed=()):
    """Explicit IDs cover code changes that do not change the registry itself."""
    old, new = index(before), index(after)
    existing = old.keys() | new.keys()
    seeds = set(changed)
    if not seeds <= existing:
        raise ValueError("Unregistered change")
    def fingerprint(value):
        return json.dumps(value, allow_nan=False, sort_keys=True)
    seeds.update(k for k in existing if fingerprint(old.get(k)) != fingerprint(new.get(k)))
    original = links(old, seeds)
    current = links(new, seeds)
    return {
        "direct": sorted(seeds), "removed": sorted(old.keys()-new.keys()),
        "upstream": sorted(original[0] | current[0]),
        "downstream": sorted(original[1] | current[1]),
        "missing_before": sorted(original[2]), "missing_after": sorted(current[2]),
        "scope": "registry_only", "business_accepted": False, "actions_started": 0,
    }


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("before", type=Path)
    cli.add_argument("after", type=Path)
    cli.add_argument("--changed", action="append", default=[], metavar="ID")
    args = cli.parse_args()
    try:
        first, second = (json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
                         for p in (args.before, args.after))
        print(json.dumps(impact(first, second, args.changed)))
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        print(json.dumps({"status":"unverified","error":type(exc).__name__}))
        sys.exit(2)
