"""Build a reviewable, user-scoped Codex and Claude installation tree offline.

Read only pinned git objects from optional local checkouts. Never run their code.
"""
import argparse
import io
import re
import subprocess
import zipfile
from pathlib import Path

from agentbase.adapters import POLICY_FILES, selection_policy, user_files
from agentbase.catalog import skills
from agentbase.fs import json_text
from agentbase.integrity import DESTINATIONS, fingerprint
from agentbase.skill_updates import LAYOUT, PACKS


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content if isinstance(content, bytes) else content.encode())


def upstream(root, checkout, source, revision, selected, base="skills"):
    cmd = ["git", "-C", str(checkout), "archive", "--format=zip", revision, base]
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
            if not info.filename.startswith(base + "/"):
                raise ValueError(info.filename)
            name, relative = info.filename.removeprefix(base + "/").split("/", 1)
            if selected and name not in selected:
                continue
            if (not re.fullmatch("[a-z0-9-]+", name)
                    or not re.fullmatch(r"[\w./ -]+", relative) or relative.startswith("/") or ".." in relative.split("/")):
                raise ValueError(info.filename)
            raw = files.read(info)
            if relative == "SKILL.md" or "/scripts/" in info.filename and b"\x00" not in raw:
                raw = raw.replace(b"\r\n", b"\n")
            if name == "ui-ux-pro-max":
                # A __pycache__ written into the installed skill would fail its integrity check.
                if relative.endswith(".py"):
                    raw = re.sub(rb"(?m)^import sys\r?$", b"import sys\nsys.dont_write_bytecode = True", raw, count=1)
                elif relative.endswith(".md"):
                    raw = raw.replace(b"python scripts/", b"python3 -B scripts/")
            for provider in (".agents", ".claude"):
                dest = root / provider / "skills" / name
                body = raw
                if relative == "SKILL.md":
                    found.add(name)
                    write(dest/"UPSTREAM.txt", credit.encode() + license_text)
                    if provider == ".claude" and b"disable-model-invocation:" not in raw.split(b"\n---", 1)[0]:
                        body = raw.replace(b"---\n", b"---\ndisable-model-invocation: true\n", 1)
                    if provider == ".agents" and f"{base}/{name}/agents/openai.yaml" not in files.namelist():
                        write(dest/"agents/openai.yaml", "policy:\n  allow_implicit_invocation: false\n")
                elif relative == "agents/openai.yaml":
                    body = raw.replace(b"allow_implicit_invocation: true", b"allow_implicit_invocation: false")
                write(dest / relative, body)
    if selected != found:
        raise ValueError(f"Incomplete skill set for {source}")
    print(source, len(found))


def stage(root, refs=None):
    root.mkdir(parents=True, exist_ok=False)
    for path, body in user_files().items():
        write(root / path, body)
    print("AgentBase", len(skills()))
    if refs:
        for folder, args in PACKS.items():
            upstream(root, refs / folder, *args, base=LAYOUT.get(folder, "skills"))


def write_lock(preview):
    lock = {}
    for provider, targets in DESTINATIONS.items():
        lock[provider] = {}
        for kind, directory in targets.items():
            lock[provider][kind] = {
                path.name: fingerprint(preview, directory, path.name)
                for path in sorted((preview / directory).iterdir(), key=lambda p: p.name)
            }
        directory = targets["skills"]
        policy = POLICY_FILES[provider]
        automatic = lock[provider]["autoSkills"] = {}
        for name in lock[provider]["skills"]:
            if name.startswith("agentbase-"):
                continue
            body = (preview / directory / name / policy).read_bytes().decode()
            if selection_policy(provider, body, False) != body:
                raise ValueError("Expected a manual-only staging tree.")
            enabled = selection_policy(provider, body, True)
            automatic[name] = fingerprint(preview, directory, name, projected=(policy, enabled.encode()))
    write(preview / "skill-lock.json", json_text(lock))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--refs", type=Path, help="Directory of pinned optional Git checkouts")
    args = parser.parse_args()
    stage(args.output, args.refs)
    if args.refs:
        write_lock(args.output)
