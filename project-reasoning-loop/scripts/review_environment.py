"""Bounded local capability inventory. Reads explicit roots, PATH and Windows registration only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

if __package__:
    from .review_change import unique
else:
    from review_change import unique


def name(s):
    return isinstance(s, str) and bool(s.strip()) and s.strip() == s and not any(c in s for c in "\\/:\0") and s not in {".", ".."}


def absolute(p):
    if not isinstance(p, str):
        raise ValueError("explicit absolute path required")
    p = Path(os.path.expandvars(p))
    if not p.is_absolute() or str(p).startswith(("//","\\\\")):
        raise ValueError("explicit absolute path required")
    return p


def file_info(path, source):
    try:
        real = path.resolve(strict=True)
        if not real.is_file():
            return None
        st1 = real.stat()
        if not 0 < st1.st_size <= 1048576:
            return None
        h = hashlib.sha256()
        with real.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        st2 = real.stat()
        if (st1.st_ino, st1.st_size, st1.st_mtime_ns) != (st2.st_ino, st2.st_size, st2.st_mtime_ns):
            return None
        return {"path": str(path), "resolved": str(real), "sha256": h.hexdigest(), "source": source}
    except (OSError, RuntimeError, ValueError):
        return None


def registry_candidates(exenames, display_terms):
    if os.name != "nt":
        return []
    import winreg
    out = []
    def value(k, label):
        try:
            v = winreg.QueryValueEx(k, label)[0]
            return v if isinstance(v, str) else ""
        except OSError:
            return ""
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            for exe in exenames:
                try:
                    with winreg.OpenKey(hive, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\"+exe, 0, winreg.KEY_READ|view) as k:
                        p = value(k, "").strip('"')
                        if p:
                            out.append((p, "registry_app_paths"))
                except OSError:
                    pass
            if not display_terms:
                continue
            try:
                with winreg.OpenKey(hive, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall", 0, winreg.KEY_READ|view) as tree:
                    count = min(winreg.QueryInfoKey(tree)[0], 4096)
                    for idx in range(count):
                        try:
                            with winreg.OpenKey(tree, winreg.EnumKey(tree, idx), 0, winreg.KEY_READ|view) as k:
                                display = value(k, "DisplayName").casefold()
                                if not any(t.casefold() in display for t in display_terms):
                                    continue
                                root = value(k, "InstallLocation").strip('"')
                                if root:
                                    for exe in exenames:
                                        out.append((str(Path(root)/exe), "registry_install_location"))
                        except OSError:
                            continue
            except OSError:
                pass
    return out


def inventory(data, registry=registry_candidates):
    if not isinstance(data, dict):
        raise ValueError("object required")
    skill = data.get("skill")
    roots = data.get("skill_roots", [])
    if skill is not None and not name(skill):
        raise ValueError("invalid skill name")
    if not isinstance(roots, list) or len(roots) > 32:
        raise ValueError("bounded explicit skill roots required")
    found = []
    for row in roots:
        if not isinstance(row, dict) or row.get("scope") not in {"project", "user", "plugin", "other"}:
            raise ValueError("explicit scope required")
        if skill is None:
            raise ValueError("skill name required when roots specified")
        f = file_info(absolute(row["path"])/skill/"SKILL.md", row["scope"])
        if f:
            found.append(f)
    software = []
    requests = data.get("software", [])
    if not isinstance(requests, list) or len(requests) > 16:
        raise ValueError("bounded software queries required")
    seen=set()
    for app in requests:
        if not isinstance(app, dict) or not name(app.get("id")) or app["id"] in seen:
            raise ValueError("invalid app")
        seen.add(app["id"])
        exes, terms, paths = app.get("executables", []), app.get("display_terms", []), app.get("paths", [])
        if (not isinstance(exes, list) or not exes or len(exes)>12 or not all(name(x) for x in exes)
                or not isinstance(terms, list) or len(terms)>12 or not all(isinstance(t,str) and t.strip() for t in terms)
                or not isinstance(paths,list) or len(paths)>32):
            raise ValueError("invalid software candidates")
        candidates = [(p, "explicit") for p in paths]
        candidates.extend((p,"PATH") for exe in exes if (p:=shutil.which(exe)))
        candidates.extend(registry(exes, terms))
        actual = {}
        for path, source in candidates:
            try:
                p = absolute(path)
                if p.name.casefold() not in {x.casefold() for x in exes}:
                    continue
                q = p.resolve(strict=True)
                if q.is_file():
                    actual.setdefault(str(q), set()).add(source)
            except (OSError, ValueError, RuntimeError):
                continue
        software.append({"id":app["id"],"candidates":[{"path":k,"sources":sorted(v)} for k,v in sorted(actual.items())],
                         "status":"candidate_found" if actual else "not_found_in_checked_sources",
                         "installed":None,"invoked":None})
    identities = {r["resolved"] for r in found}
    return {"skill_candidates":found, "skill_resolution":("ambiguous_or_multiple_scopes" if len(found)>1
             else "one_candidate" if found else "not_found_in_checked_roots"),"distinct_skill_files":len(identities),
            "software":software, "actual_native_selection":None, "business_accepted":False,
            "authority_granted":False,"note":"Inventory only. Missing candidates do not prove not installed. No process started."}


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path)
    args=p.parse_args()
    try:
        if args.input and args.input.stat().st_size>1048576:
            raise ValueError("oversize")
        raw=args.input.read_bytes() if args.input else sys.stdin.buffer.read(1048577)
        if len(raw)>1048576:
            raise ValueError("oversize")
        print(json.dumps(inventory(json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique)),ensure_ascii=True))
    except (TypeError,ValueError,KeyError,OSError,OverflowError):
        print(json.dumps({"action":"unverified","authority_granted":False}))
        sys.exit(2)

