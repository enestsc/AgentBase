"""Build a reviewable, user-scoped Codex and Claude installation tree offline.

Read only pinned git objects from optional local checkouts. Never run their code.
"""
import argparse
import io
import re
import subprocess
import zipfile
from pathlib import Path

from agentbase.adapters import render
from agentbase.catalog import asset, skills
from agentbase.fs import json_text
from agentbase.integrity import DESTINATIONS, fingerprint

PACKS = {
    "upstream-superpowers": ("obra/superpowers", "522986dabe61efd8bee711a6ffe30df679cf6195", None),
    "ref-skills": ("emilkowalski/skills", "82d613b20ae1ef6e8c1951232d8f8edabf784f95",
                   {"emil-design-eng", "animate", "animation-performance", "fix-layout-shift", "interrupt-ui", "review-animations"}),
    "ref-hallmark": ("Nutlope/hallmark", "04977e15f3dfd6ee4b74c887dac3eb52665d6c92", {"hallmark"}),
    "ref-andrej-karpathy-skills": ("multica-ai/andrej-karpathy-skills", "2c606141936f1eeef17fa3043a72095b4765b9c2", {"karpathy-guidelines"}),
}
NOTICE = """Use the installed AgentBase CLI. If unavailable on Windows, check
`$env:LOCALAPPDATA\\AgentBase\\bin\\agentbase.cmd`. When .agentbase/config.json
is absent, use project tools and provide an in-chat result where possible.
Do not implicitly initialize the project, change shared state or enable local models.

"""


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content if isinstance(content, bytes) else content.encode())


def upstream(root, checkout, source, revision, selected):
    cmd = ["git", "-C", str(checkout), "archive", "--format=zip", revision, "skills"]
    archive = subprocess.check_output(cmd)
    credit = f"Source https://github.com/{source}/tree/{revision}\n"
    if source.startswith("multica-ai/"):
        license_text = b"MIT as declared by the upstream SKILL.md and README.md\n"
    else:
        license_text = subprocess.check_output(["git", "-C", str(checkout), "show", revision + ":LICENSE"])
    found = set()
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        for info in files.infolist():
            if info.is_dir():
                continue
            prefix, name, relative = info.filename.split("/", 2)
            if selected and name not in selected:
                continue
            if (prefix != "skills" or not re.fullmatch("[a-z0-9-]+", name)
                    or not re.fullmatch(r"[\w./ -]+", relative) or relative.startswith("/") or ".." in relative.split("/")):
                raise ValueError(info.filename)
            raw = files.read(info)
            if relative == "SKILL.md" or "/scripts/" in info.filename and b"\x00" not in raw:
                raw = raw.replace(b"\r\n", b"\n")
            for provider in (".agents", ".claude"):
                dest = root / provider / "skills" / name
                body = raw
                if relative == "SKILL.md":
                    found.add(name)
                    write(dest/"UPSTREAM.txt", credit.encode() + license_text)
                    if provider == ".claude" and b"disable-model-invocation:" not in raw.split(b"\n---", 1)[0]:
                        body = raw.replace(b"---\n", b"---\ndisable-model-invocation: true\n", 1)
                    if provider == ".agents" and f"skills/{name}/agents/openai.yaml" not in files.namelist():
                        write(dest/"agents/openai.yaml", "policy:\n  allow_implicit_invocation: false\n")
                elif relative == "agents/openai.yaml":
                    body = raw.replace(b"allow_implicit_invocation: true", b"allow_implicit_invocation: false")
                write(dest / relative, body)
    if selected and selected != found or not selected and len(found) != 15:
        raise ValueError(f"Incomplete skill set for {source}")
    print(source, len(found))


def stage(root, refs=None):
    root.mkdir(parents=True, exist_ok=False)
    for path, body in render(["codex", "claude"], model_policy="host").items():
        if path.startswith(".agentbase/"):
            continue
        if "/agents/" in path:
            body = body.replace("Read .agentbase/policy.md for coordination.", "Follow .agentbase/policy.md if present.")
        elif ".agentbase/" in body or "\x60agentbase " in body:
            body = body.replace("\n---\n\n", "\n---\n\n"+NOTICE, 1)
        write(root/path, body)
        if any(f"/agentbase-{name}/" in path for name in ("test-driven-development", "verification-before-completion", "systematic-debugging")):
            write((root/path).with_name("LICENSE.md"), asset("superpowers-license.md"))
    write(root/".agents/skills/agentbase-office/agents/openai.yaml", """interface:
  display_name: "AgentBase Ofis"
  short_description: "Codex ve Claude ekiplerini tek ofiste izle"
  default_prompt: "$agentbase-office ile tüm projelerde çalışan ajanları tek ekranda göster."
""")
    print("AgentBase", len(skills()))
    if refs:
        for folder, args in PACKS.items():
            upstream(root, refs / folder, *args)


def write_lock(preview):
    lock = {}
    for provider, targets in DESTINATIONS.items():
        lock[provider] = {}
        for kind, directory in targets.items():
            lock[provider][kind] = {
                path.name: fingerprint(preview, directory, path.name)
                for path in sorted((preview / directory).iterdir(), key=lambda p: p.name)
            }
    write(preview / "skill-lock.json", json_text(lock))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--refs", type=Path, help="Directory of pinned optional Git checkouts")
    args = parser.parse_args()
    stage(args.output, args.refs)
    if args.refs:
        write_lock(args.output)
