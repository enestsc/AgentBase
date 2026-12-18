"""Read-only, bounded project discovery. No paths come from sessions or the browser."""

import os
import stat
from collections import Counter, deque
from pathlib import Path

from . import routing
from .compatibility import check_project, delegation, local_cli
from .config import load_config
from .fs import AgentBaseError, confined, digest, json_text
from .install import LOCAL, MANIFEST, check_inventory, load_manifest, prepare, prepare_share, verify_global
from .updates import ERRORS, _check_root, _reason

LOCATIONS = ("Desktop", "Documents", "Projects", "source/repos", "repos", "code", "dev")
SKIP = {"node_modules", "vendor", "venv", "build", "dist", "target", "bin", "obj", "__pycache__"}
LIMIT = 1000


def _discover(home: Path):
    pending = deque()
    found = set()
    for location in LOCATIONS:
        try:
            start = confined(home, location)
            if start.is_dir():
                pending.append((start, 0))
        except ERRORS:
            continue
    budget = LIMIT
    while pending:
        root, depth = pending.popleft()
        try:
            # Validate parents again before descending. Never follow a redirected scan root.
            _check_root(root)
            git = confined(root, ".git")
            if git.is_file():
                continue
            if confined(root, ".agentbase").is_dir():
                if confined(root, MANIFEST).is_file() and load_manifest(root)["files"]:
                    found.add(root)
                    if len(found) >= 64:
                        return found, True
                    continue
            if depth >= 3 or git.exists() or not budget:
                continue
            with os.scandir(root) as entries:
                for entry in entries:
                    if not budget:
                        break
                    budget -= 1
                    if entry.name.startswith(".") or entry.name.casefold() in SKIP:
                        continue
                    if not entry.is_dir(follow_symlinks=False):
                        continue
                    info = entry.stat(follow_symlinks=False)
                    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        continue
                    pending.append((Path(entry.path), depth + 1))
        except ERRORS:
            continue
    return found, not budget


def _inspect(root, registered, globals_ok):
    row = {"name": root.name, "registered": registered, "action": "", "copies": 0}
    try:
        _check_root(root)
        if confined(root, ".agentbase/write.lock").exists():
            raise AgentBaseError("Busy write.lock")
        manifest = load_manifest(root)
        config = load_config(root)
        shared = manifest.get("layout") == "shared"
        row.update(layout="shared" if shared else "standalone", providers=config["providers"],
                   model=config["model_policy"], copies=len(manifest["files"].keys() - LOCAL),
                   execution=config["execution"], delegation=delegation(root),
                   cli="local" if local_cli(root) else "global")
        check_project(root)
        if (registered or shared) and not all(globals_ok[p] for p in config["providers"]):
            return row | {"reason": "global"}
        if not registered:
            # Web enrollment is only offered for current, complete installations.
            check_inventory(root, manifest)
            if prepare(root, update=True, before={}):
                return row | {"reason": "review"}
            row["action"] = "enroll"
        else:
            prepare_share(root, {})
            if not shared:
                row["action"] = "share"
        return row
    except ERRORS as exc:
        return row | {"reason": _reason(exc)}


def inventory(center, issue=None):
    center._check_runtime()
    state = center.installed()
    revision = state["release"] or state["base"]
    registered = center.projects()
    discovered, limited = _discover(center.home)
    roots = registered + sorted(discovered.difference(registered), key=lambda p: str(p).casefold())
    names = Counter(root.name.casefold() for root in roots)
    globals_ok = {}
    for p in ("codex", "claude"):
        try:
            verify_global(center.home, [p])
            globals_ok[p] = True
        except ERRORS:
            globals_ok[p] = False
    rows = []
    for root in roots:
        row = _inspect(root, root in registered, globals_ok)
        row["revision"] = revision if row.get("cli") == "global" else ""
        row["access"] = {p: globals_ok[p] for p in row.get("providers", [])}
        if names[root.name.casefold()] > 1:
            row.update(reason="ambiguous", action="")
        row["compatibility"] = "blocked" if row.get("reason") else "compatible"
        if issue and row["action"]:
            row["ticket"] = issue(root, row["action"], identity(root))
        rows.append(row)
    return {"rows": rows, "global": globals_ok, "limited": limited, "version": state["version"],
            "revision": revision, "routing": routing.status(center.home, state, globals_ok)}


def identity(root):
    _check_root(root)
    info = root.stat()
    return digest(json_text([info.st_dev, info.st_ino, load_manifest(root), load_config(root)]))
