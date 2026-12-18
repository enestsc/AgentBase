"""Explicit upgrades from a single repository, never from a project-provided URL."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import zipfile
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from tempfile import TemporaryDirectory

from .fs import AgentBaseError, confined
from .updates import ERRORS

REPO = "enestsc/AgentBase"
SHA = re.compile("[0-9a-f]{40}")
PACKAGE = "src/agentbase/"
# A new packaging layout requires an explicit bootstrap upgrade.
ALLOWED = re.compile(r"[a-z_]+\.py|assets/(?:[a-z0-9-]+\.(?:html|css|js|md|json)|skills/agentbase-[a-z0-9-]+/SKILL\.md)")
REQUIRED = {"__init__.py", "__main__.py", "updates.py", "releases.py", "cli.py", "office.py",
            "routing.py", "compatibility.py", "assets/global-workflow.md",
            "review.py", "design.py", "recommend.py", "skill_updates.py", "observations.py", "office_metrics.py",
            "assets/office-insights.js", "assets/office-design.js",
            "office_peer.py", "office_updates.py", "assets/office-updates.js", "assets/office-model.js",
            "assets/office.html", "assets/office.js", "assets/office.css", "assets/skill-lock.json"}


def _get(host, path, limit):
    client = HTTPSConnection(host, timeout=10)
    try:
        client.request("GET", path, headers={"User-Agent": "AgentBase-Updates"})
        response = client.getresponse()
        if response.status != 200:
            raise AgentBaseError("Release service unavailable.")
        data = response.read(limit + 1)
        if len(data) > limit:
            raise AgentBaseError("Release exceeds size limit.")
        return data
    finally:
        client.close()


def _api(path):
    return json.loads(_get("api.github.com", f"/repos/{REPO}/{path}", 3_000_000))


def check(current):
    if not current:
        return "local", ""
    try:
        if not SHA.fullmatch(current):
            raise ValueError
        runs = _api("actions/workflows/ci.yml/runs?branch=main&event=push&per_page=1")
        run = runs["workflow_runs"][0]
        sha = run["head_sha"]
        if not (SHA.fullmatch(sha) and run["head_branch"] == "main" and run["event"] == "push"
                and run["head_repository"]["full_name"] == REPO and run["path"] == ".github/workflows/ci.yml"):
            raise ValueError
        if run["status"] != "completed" or run["conclusion"] != "success":
            return "pending", ""
        if sha == current:
            return "current", ""
        if _api("git/ref/heads/main")["object"]["sha"] != sha:
            return "pending", ""
        compare = _api(f"compare/{current}...{sha}")
        if compare["status"] != "ahead" or compare["merge_base_commit"]["sha"] != current:
            return "diverged", ""
        return "available", sha
    except (*ERRORS, HTTPException, IndexError):
        return "offline", ""


def _files(sha):
    # The tree comes from the fixed GitHub API, independently of the archive.
    import hashlib
    tree = _api(f"git/trees/{sha}?recursive=1")
    if tree["truncated"]:
        raise ValueError
    expected = {}
    for item in tree["tree"]:
        if not item["path"].startswith(PACKAGE) or item["type"] == "tree":
            continue
        name = item["path"][len(PACKAGE):]
        if (item["mode"] != "100644" or not ALLOWED.fullmatch(name)
                or not SHA.fullmatch(item["sha"]) or name in expected):
            raise ValueError
        expected[name] = item["sha"]
    if not REQUIRED <= expected.keys() or len(expected) > 512:
        raise ValueError
    data = _get("codeload.github.com", f"/{REPO}/zip/{sha}", 12_000_000)
    result = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        left = 16_000_000
        prefix = f"AgentBase-{sha}/{PACKAGE}"
        for item in archive.infolist():
            if not item.filename.startswith(prefix) or item.is_dir():
                continue
            name = item.filename[len(prefix):]
            if name not in expected or name in result or item.file_size > min(2_000_000, left):
                raise ValueError
            body = archive.read(item)
            left -= len(body)
            # Match Git's object identifier. This is not a publisher signature.
            blob = b"blob %d\0" % len(body) + body
            if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != expected[name]:
                raise ValueError
            result[name] = body
    if result.keys() != expected.keys():
        raise ValueError
    return result


def stage(center, sha):
    if not SHA.fullmatch(sha):
        raise AgentBaseError("Invalid revision.")
    files = _files(sha)
    folder = confined(center.directory, "versions")
    folder.mkdir(exist_ok=True)
    target = confined(folder, sha)
    if not target.exists():
        with TemporaryDirectory(dir=folder) as temp:
            pkg = Path(temp) / "agentbase"
            pkg.mkdir()
            for name, body in files.items():
                path = confined(pkg, name)
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(body)
            Path(temp).rename(target)
    # A previously staged slot can be reused after rollback only when identical.
    pkg = confined(target, "agentbase")
    if set(target.iterdir()) != {pkg}:
        raise AgentBaseError("Unexpected files in version folder.")
    existing = {p.relative_to(pkg).as_posix() for p in pkg.rglob("*") if not p.is_dir()}
    if existing != files.keys() or any(confined(pkg, name).read_bytes() != body for name, body in files.items()):
        raise AgentBaseError("Version folder changed locally.")
    return target


_WORKER = """
import sys, json
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from agentbase.updates import UpdateCenter
from agentbase.cli import main, parser
from agentbase.office import OfficeHub, asset, server
from agentbase.office_updates import UpdateActions
from agentbase.office_peer import same_user
parser()
for name in ("office.html", "office.css", "office.js", "office-model.js", "office-updates.js",
             "office-insights.js", "office-design.js"):
    if not asset(name):
        raise RuntimeError("Missing office asset")
center = UpdateCenter(Path.home())
if center.home != Path(sys.argv[5]):
    raise RuntimeError("Unexpected upgrade home")
UpdateActions(center)
result = center.apply(sys.argv[2] == "all", release=sys.argv[3], signature=sys.argv[4], excluded=json.loads(sys.argv[6]))
print(json.dumps(result))
"""


def execute(center, all_projects, sha, signature, excluded=()):
    if not sha:
        return center.apply(all_projects, signature=signature, excluded=excluded)
    current = center.installed()
    if check(current["release"] or current["base"]) != ("available", sha):
        raise AgentBaseError("Version changed. Refresh the preview.")
    try:
        folder = stage(center, sha)
        # Isolate imports from the current project and keep the launcher immutable.
        child = subprocess.run([sys.executable, "-I", "-B", "-c", _WORKER, str(folder),
                                "all" if all_projects else "global", sha, signature, str(center.home), json.dumps(excluded)],
                               check=True, cwd=folder, capture_output=True,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        return json.loads(child.stdout)
    except (*ERRORS, HTTPException, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        raise AgentBaseError("Could not validate or activate the selected build. Refresh the preview.") from exc


def preview(center, all_projects):
    result = center.preview(all_projects)
    status, sha = check(result["revision"])
    return result | {"channel": status, "candidate": sha}


def upgrade(center, all_projects, dry_run):
    signature = center.signature()
    result = preview(center, all_projects)
    if dry_run:
        return result
    return execute(center, all_projects, result["candidate"], signature) | {"channel": result["channel"]}
