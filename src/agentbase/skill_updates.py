"""Verified optional skill policies and explicit, metadata-only upstream checks."""

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

from . import integrity
from .adapters import POLICY_FILES, selection_policy
from .fs import AgentBaseError
from .install import text_at, verify_global

# Where a source keeps its skills when it is not the top-level "skills" folder.
LAYOUT = {"ref-ui-ux-pro-max": ".claude/skills"}

# This allowlist is also the offline staging manifest. Project data never selects a URL.
PACKS = {
    # using-superpowers is left out: it forces a skill check before every reply (see docs/skill-review.md).
    "upstream-superpowers": ("obra/superpowers", "522986dabe61efd8bee711a6ffe30df679cf6195", {
        "brainstorming", "diagnosing-superpowers", "dispatching-parallel-agents", "executing-plans",
        "finishing-a-development-branch", "receiving-code-review", "requesting-code-review",
        "subagent-driven-development", "systematic-debugging", "test-driven-development",
        "using-git-worktrees", "verification-before-completion", "writing-plans", "writing-skills"}),
    "ref-ui-ux-pro-max": ("nextlevelbuilder/ui-ux-pro-max-skill", "80b938ed4c823726fc5bc43bd69fb4c2e7b5ef14",
                          {"ui-ux-pro-max"}),
    "ref-skills": ("emilkowalski/skills", "82d613b20ae1ef6e8c1951232d8f8edabf784f95",
                   {"emil-design-eng", "animate", "animation-performance", "fix-layout-shift", "interrupt-ui", "review-animations"}),
    "ref-hallmark": ("Nutlope/hallmark", "04977e15f3dfd6ee4b74c887dac3eb52665d6c92", {"hallmark"}),
    "ref-andrej-karpathy-skills": ("multica-ai/andrej-karpathy-skills", "2c606141936f1eeef17fa3043a72095b4765b9c2",
                                  {"karpathy-guidelines"}),
}
LABELS = {"upstream-superpowers": "Superpowers", "ref-skills": "Emil Kowalski", "ref-hallmark": "Hallmark",
          "ref-andrej-karpathy-skills": "Karpathy Guidelines", "ref-ui-ux-pro-max": "UI UX Pro Max"}
REFERENCE = ("Cloudflare Security Audit", "cloudflare/security-audit-skill", "ff8913ca900023b4b50b7d0db54fb9c321d7d29f", 0)
SHA = re.compile("[0-9a-f]{40}")


def _targets():
    lock = json.loads(integrity.asset("skill-lock.json"))
    for host, destinations in integrity.DESTINATIONS.items():
        directory = destinations["skills"]
        names = {n for n in lock[host]["skills"] if not n.startswith("agentbase-")}
        if len(names) != 23 or names != set(lock[host]["autoSkills"]):
            raise AgentBaseError("Incomplete skill policy lock.")
        for name in sorted(names):
            path = f"{directory}/{name}/{POLICY_FILES[host]}"
            yield path, host, directory, name, lock[host]["skills"][name], lock[host]["autoSkills"][name]


def plan(home: Path, before: dict, enabled: bool, *, restore: dict | None = None) -> dict:
    """Preview exact transitions and reject non-policy edits, even in an undo record."""
    verify_global(home, list(integrity.DESTINATIONS))
    changes = {}
    for path, host, directory, name, manual, active in _targets():
        previous = before[path] = text_at(home, path)
        if previous is None:
            raise AgentBaseError("Optional skill missing.")
        current = integrity.fingerprint(home, directory, name)
        if current not in (manual, active):
            raise AgentBaseError("Optional skill changed.")
        if restore is not None and path not in restore:
            continue
        target = current != active if restore is not None else enabled
        new = selection_policy(host, previous, target)
        if restore is not None and restore[path] != new:
            raise AgentBaseError("Unexpected policy backup content.")
        if current == (active if target else manual):
            if new != previous:
                raise AgentBaseError("Unexpected skill policy.")
            continue
        projected = integrity.fingerprint(home, directory, name, projected=(POLICY_FILES[host], new.encode()))
        if projected != (active if target else manual):
            raise AgentBaseError("Unexpected policy fingerprint.")
        changes[path] = new
    if restore is not None and changes != restore:
        raise AgentBaseError("Unexpected skill backup.")
    return changes


def _mode(modes, issues):
    if any(i["reason"] != "missing" for i in issues):
        return "blocked"
    if issues or not modes:
        return "missing"
    return "active" if all(modes) else "mixed" if any(modes) else "manual"


def _get(path: str, accept: str, limit: int) -> bytes:
    client = HTTPSConnection("api.github.com", timeout=4)
    try:
        client.request("GET", path, headers={"Accept": accept, "User-Agent": "AgentBase-Skills"})
        response = client.getresponse()
        if response.status != 200:
            raise ValueError
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError
        return data
    finally:
        client.close()


def _check(row):
    repo, revision = row["repo"], row["revision"]
    try:
        latest = _get(f"/repos/{repo}/commits/HEAD", "application/vnd.github.sha", 64).decode("ascii").strip()
        if not SHA.fullmatch(latest):
            raise ValueError
    except (OSError, HTTPException, ValueError):
        return row | {"status": "offline"}
    if latest == revision:
        return row | {"status": "current", "latest": latest}
    result = row | {"status": "available", "latest": latest, "truncated": True,
                    "compare": f"https://github.com/{repo}/compare/{revision}...{latest}"}
    try:
        # Never surface patch content, author data, messages or provider-supplied URLs.
        body = _get(f"/repos/{repo}/compare/{revision}...{latest}?per_page=1", "application/vnd.github+json", 1_000_000)
        data = json.loads(body)
        files = data["files"]
        if not isinstance(files, list) or data["base_commit"]["sha"] != revision:
            raise ValueError
        paths = []
        for info in files[:12]:
            path = info["filename"]
            if re.fullmatch(r"[a-zA-Z0-9_. /-]{1,160}", path) and not set(path.split("/")) & {"", ".", ".."}:
                paths.append(path)
        result.update(changedFiles=paths, truncated=len(paths) != len(files))
    except (OSError, HTTPException, ValueError, KeyError, TypeError, RecursionError):
        pass
    return result


def _sources(online):
    entries = [(LABELS[key], repo, revision, len(names))
               for key, (repo, revision, names) in PACKS.items()]
    rows = [{"name": name, "repo": repo, "revision": revision, "count": count, "reference": count == 0,
             "latest": "", "status": "unchecked", "changedFiles": [], "truncated": False, "compare": ""}
            for name, repo, revision, count in [*entries, REFERENCE]]
    if not online:
        return rows
    with ThreadPoolExecutor(max_workers=len(rows)) as pool:
        return list(pool.map(_check, rows))


def inventory(home: Path, online=False) -> dict:
    report, modes = integrity.audit(home, with_upstream=True)
    providers = {}
    for host, checked in report["checked"].items():
        issues = [issue for issue in report["blockers"] if issue["provider"] == host]
        count = checked["skills"] - sum(i["kind"] == "skills" for i in issues)
        agents = checked["agents"] - sum(i["kind"] == "agents" for i in issues)
        mode = _mode(list(modes[host].values()), issues)
        env = os.environ.get("CODEX_HOME" if host == "codex" else "CLAUDE_CONFIG_DIR")
        if env and home == Path.home().resolve() and Path(env).absolute() != home / ("." + host):
            mode = "blocked"
        providers[host] = {"skills": count, "agents": agents, "optionalSkills": len(modes[host]),
                           "nativeSkills": count - len(modes[host]), "issues": [i["name"] for i in issues],
                           "ok": mode not in ("missing", "blocked"), "auto": mode}
    auto = _mode([v for host in modes.values() for v in host.values()], report["blockers"])
    if any(p["auto"] == "blocked" for p in providers.values()):
        auto = "blocked"
    return {"auto": auto, "providers": providers, "sources": _sources(online)}
