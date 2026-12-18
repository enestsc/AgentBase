"""Read-only integrity checks for the default user installation, including bundled helpers."""

from __future__ import annotations

import json
import stat
from pathlib import Path

from .adapters import POLICY_FILES
from .catalog import asset
from .fs import confined, digest, json_text, relative

DESTINATIONS = {
    "codex": {"skills": ".agents/skills", "agents": ".codex/agents"},
    "claude": {"skills": ".claude/skills", "agents": ".claude/agents"},
}
MAX_FILE = 4_000_000


def _mode(path: Path) -> int:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Linked path")
    return info.st_mode


def fingerprint(home: Path, directory: str, name: str, *, projected: tuple[str, bytes] | None = None) -> str:
    """Hash the tree or a one-file preview. Never import code or follow links."""
    root = home
    for component in relative(f"{directory}/{name}").split("/"):
        root /= component
        _mode(root)
    entries = {}
    remaining = 20_000_000

    def visit(path: Path, depth: int) -> None:
        nonlocal remaining
        if depth > 12 or len(entries) >= 512:
            raise ValueError("Too many entries")
        mode = _mode(path)
        key = path.relative_to(root).as_posix()
        if stat.S_ISDIR(mode):
            entries[key] = "directory"
            for child in path.iterdir():
                visit(child, depth + 1)
            return
        if not stat.S_ISREG(mode):
            raise ValueError("Not a regular file")
        with path.open("rb") as stream:
            data = stream.read(min(MAX_FILE, remaining) + 1)
        remaining -= len(data)
        if len(data) > MAX_FILE or remaining < 0:
            raise ValueError("Size limit exceeded")
        if projected and key == projected[0]:
            data = projected[1]
        # Git checkouts can materialize text with platform-specific newlines.
        if b"\x00" not in data:
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                pass
            else:
                data = data.replace(b"\r\n", b"\n")
        entries[key] = digest(data)

    visit(root, 0)
    return digest(json_text(sorted(entries.items())))


def audit(home: Path, provider: str = "both", with_upstream: bool = False) -> tuple[dict, dict]:
    baseline = json.loads(asset("skill-lock.json"))
    checked, blockers, modes = {}, [], {}
    for host in DESTINATIONS if provider == "both" else [provider]:
        checked[host] = {}
        modes[host] = {}
        for kind, directory in DESTINATIONS[host].items():
            checked[host][kind] = 0
            for name, expected in baseline[host][kind].items():
                if not with_upstream and not name.startswith("agentbase-"):
                    continue
                checked[host][kind] += 1
                try:
                    actual = fingerprint(home, directory, name)
                    optional = kind == "skills" and not name.startswith("agentbase-")
                    if optional:
                        if actual == baseline[host].get("autoSkills", {}).get(name):
                            modes[host][name] = True
                            continue
                        if actual == expected:
                            modes[host][name] = False
                    if actual == expected:
                        continue
                    reason = "changed"
                    if optional and not confined(home, f"{directory}/{name}/{POLICY_FILES[host]}").exists():
                        reason = "missing"
                except FileNotFoundError:
                    reason = "missing"
                except (OSError, ValueError):
                    reason = "unsafe_or_unreadable"
                blockers.append({"provider": host, "kind": kind, "name": name, "reason": reason})
    report = {"ok": not blockers, "checked": checked, "blockers": blockers, "with_upstream": with_upstream,
              "limitations": "Default user paths only. Verifies packaged fingerprints, not code safety or host permissions."}
    return report, modes


def verify(home: Path, provider: str = "both", with_upstream: bool = False) -> dict:
    return audit(home, provider, with_upstream)[0]
