"""Opt-in, per-user upgrades with explicit project enrollment and reversible sharing."""

from __future__ import annotations

import json
import os
import re
import time
from contextlib import nullcontext
from pathlib import Path

from . import __version__, routing, skill_updates
from .adapters import user_files
from .compatibility import Incompatible, check_project
from .fs import AgentBaseError, atomic_write, batch_write, confined, digest, json_text, project_lock, read_json
from .install import MANIFEST, load_manifest, owned_path, prepare, prepare_share, text_at, verify_global

CONTROL = ".agentbase-updates"
INSTALL = CONTROL + "/installed.json"
REGISTRY = CONTROL + "/projects.json"
ERRORS = (OSError, ValueError, TypeError, KeyError, RecursionError, RuntimeError)


def _hash(body):
    return digest(body) if body is not None else None


def _normalized(body):
    return _hash(body.replace("\r\n", "\n")) if body is not None else None


def _key(path):
    return digest(os.path.normcase(str(path)))


def _check_root(path: Path):
    # Never create a missing project, trust a redirected parent, or follow a UNC share.
    if not path.is_absolute() or path.drive.startswith("\\\\") or ".." in path.parts or path.parent == path:
        raise AgentBaseError("Invalid root.")
    if not path.is_dir() or path.resolve(strict=True) != path:
        raise AgentBaseError("Missing or redirected root.")


def _reason(error):
    if isinstance(error, Incompatible):
        return str(error)
    if "Global files" in str(error):
        return "global"
    if "write.lock" in str(error):
        return "busy"
    if "missing" in str(error).lower() or "not initialized" in str(error).lower():
        return "missing"
    if "edit" in str(error).lower() or "collision" in str(error).lower() or "changed" in str(error).lower():
        return "edited"
    return "invalid"


def _row(root, global_target, state, count=0, reason=""):
    return {"name": "Global" if global_target else root.name, "global": global_target,
            "state": state, "count": count, "reason": reason}


class UpdateCenter:
    def __init__(self, home: Path):
        self.home = home.resolve()
        self.directory = confined(self.home, CONTROL)

    @property
    def enabled(self):
        return confined(self.home, INSTALL).is_file()

    def installed(self):
        return read_json(confined(self.home, INSTALL))

    def _check_runtime(self, candidate=""):
        active = candidate or self.installed()["release"]
        if active:
            directory = confined(self.directory, "versions/" + active)
            if Path(__file__).resolve().parent != directory / "agentbase":
                raise AgentBaseError("Reopen AgentBase to use the active build.")

    def enable(self, revision=""):
        if revision and not re.fullmatch("[a-f0-9]{40}", revision):
            raise AgentBaseError("Expected the full installed commit.")
        self.directory.mkdir(mode=0o700, exist_ok=True)
        with project_lock(self.directory):
            if self.enabled:
                raise AgentBaseError("Update Center already enabled.")
            # Adopt only pristine first-party files. Unknown local copies never become trusted baselines.
            files = {k: digest(v) for k, v in user_files().items() if _normalized(text_at(self.home, k)) == digest(v)}
            state = {"files": files, "base": revision, "release": "", "version": __version__}
            atomic_write(confined(self.home, INSTALL), json_text(state).encode())
        return {"ok": True, "enabled": True}

    def projects(self):
        file = confined(self.home, REGISTRY)
        items = read_json(file)["projects"] if file.exists() else []
        if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
            raise AgentBaseError("Malformed project list.")
        roots = list(dict.fromkeys(Path(item) for item in items))
        if self.home in roots or self.directory in roots:
            raise AgentBaseError("Invalid project root.")
        return roots

    def register(self, root: Path, *, remove=False):
        if not self.enabled:
            raise AgentBaseError("Enable the update center first with agentbase upgrade --enable.")
        root = root.absolute()
        if root in (self.home, self.directory):
            raise AgentBaseError("Choose a project folder.")
        if not remove:
            _check_root(root)
            if not load_manifest(root)["files"]:
                raise AgentBaseError("Project has been uninstalled.")
        with project_lock(self.directory):
            roots = self.projects()
            if remove and root in roots:
                roots.remove(root)
            if not remove and root not in roots:
                roots.append(root)
            atomic_write(confined(self.home, REGISTRY), json_text({"projects": list(map(str, roots))}).encode())
        return {"ok": True, "registered": len(roots)}

    def latest_backup(self):
        folder = confined(self.home, CONTROL + "/backups")
        if not folder.is_dir():
            return ""
        for path in sorted(folder.iterdir(), reverse=True):
            if not re.fullmatch(r"\d{19,20}", path.name):
                continue
            folder_path = confined(self.directory, "backups/" + path.name)
            if folder_path.is_dir() and any(folder_path.glob("*.json")):
                return path.name
        return ""

    def signature(self):
        return digest(json_text([self.installed(), list(map(str, self.projects())), self.latest_backup()]))

    def _global(self, before, release, route=None):
        before[INSTALL] = text_at(self.home, INSTALL)
        previous = json.loads(before[INSTALL])
        new = user_files() if route is None else {}
        changes = {}
        # No deletion of retired, upstream or unrelated user tools.
        for name, value in new.items():
            old = before[name] = text_at(self.home, name)
            if _normalized(old) == digest(value):
                continue
            if _normalized(old) != previous["files"].get(name):
                raise AgentBaseError("Local edit detected.")
            changes[name] = value
        state = previous.copy()
        if route is None:
            state.update(files={k: digest(v) for k, v in new.items()}, version=__version__)
        if route is not None or previous.get("routing"):
            if route:
                verify_global(self.home, ["codex", "claude"])
            updates, records = routing.plan(self.home, previous, before, route is not False)
            changes.update(updates)
            if records:
                state["routing"] = records
            else:
                state.pop("routing", None)
        if release:
            state["release"] = release
        if state != previous:
            changes[INSTALL] = json_text(state)
        return changes

    def _backup(self, batch, root):
        return confined(self.directory, f"backups/{batch}/{_key(root)}.json")

    def _restore_files(self, root, before, batch):
        record = read_json(self._backup(batch, root))
        changes = record["before"]
        if not isinstance(changes, dict) or set(record["after"]) != set(changes):
            raise AgentBaseError("Malformed backup.")
        if root == self.home and record.get("operation") == "skill_mode":
            restored = skill_updates.plan(root, before, False, restore=changes)
            if any(_hash(before[name]) != record["after"][name] for name in restored):
                raise AgentBaseError("File changed since upgrade.")
            return restored
        global_names = set(user_files()) | {INSTALL, *routing.PATHS} if root == self.home else set()
        for name, body in changes.items():
            allowed = name in global_names if root == self.home else (
                name == MANIFEST or owned_path(name, "block") or owned_path(name, "file"))
            if not allowed or not isinstance(body, str | None):
                raise AgentBaseError("Unexpected backup entry.")
            before[name] = text_at(root, name)
            if _hash(before[name]) != record["after"][name]:
                raise AgentBaseError("File changed since upgrade.")
        return changes

    def _process(self, root, batch="", *, undo=False, release="", share=False, route=None, skill_mode=None):
        global_target = root == self.home
        try:
            _check_root(root)
            if not global_target:
                if not confined(root, MANIFEST).is_file():
                    raise AgentBaseError("Missing manifest.")
                if confined(root, ".agentbase/write.lock").exists():
                    raise AgentBaseError("Busy write.lock")
            with project_lock(root) if batch and not global_target else nullcontext():
                before = {}
                if undo:
                    changes = self._restore_files(root, before, batch)
                elif global_target and skill_mode is not None:
                    changes = skill_updates.plan(root, before, skill_mode)
                elif global_target:
                    changes = self._global(before, release, route)
                elif share:
                    verify_global(self.home, check_project(root)["providers"])
                    changes = prepare_share(root, before)
                else:
                    check_project(root)
                    changes = prepare(root, update=True, before=before)
                if not changes:
                    return _row(root, global_target, "current")
                if not batch:
                    return _row(root, global_target, "ready", len(changes))
                backup = self._backup(batch, root)
                if not undo:
                    record = {"before": {name: before[name] for name in changes},
                              "after": {name: _hash(value) for name, value in changes.items()}}
                    if skill_mode is not None:
                        record["operation"] = "skill_mode"
                    payload = json_text(record).encode()
                    if len(payload) > 4_000_000:
                        raise AgentBaseError("Backup too large.")
                    atomic_write(backup.with_suffix(".pending"), payload)
                    # Publish the backup before the first removal. A failed rename must leave
                    # the project intact, also when a Windows file scanner holds the destination.
                    backup.with_suffix(".pending").rename(backup)
                try:
                    batch_write(root, changes, expected=before)
                except ERRORS:
                    if not undo:
                        backup.rename(backup.with_suffix(".pending"))
                    raise
                if undo:
                    backup.rename(backup.with_suffix(".restored"))
                if share:
                    for name in changes:
                        if name.endswith("/SKILL.md") or name.startswith(".agentbase/roles/"):
                            try:
                                confined(root, name).parent.rmdir()
                            except (OSError, AgentBaseError):
                                pass  # A project may keep extra files here.
                return _row(root, global_target, "restored" if undo else "updated", len(changes))
        except ERRORS as exc:
            return _row(root, global_target, "blocked", reason=_reason(exc))

    def _report(self, rows):
        state = self.installed()
        batch = self.latest_backup()
        names = ["Global" if root == self.home else root.name for root in [self.home, *self.projects()]
                 if batch and self._backup(batch, root).is_file()]
        return {"ok": all(r["state"] != "blocked" for r in rows), "rows": rows, "version": state["version"],
                "revision": state["release"] or state["base"], "backup": batch if names else "", "backupNames": names}

    def preview(self, all_projects=True):
        self._check_runtime()
        roots = [self.home, *(self.projects() if all_projects else [])]
        return self._report([self._process(root) for root in roots])

    def routing(self, enabled, *, dry_run=False):
        with nullcontext() if dry_run else project_lock(self.directory):
            self._check_runtime()
            batch = "" if dry_run else str(time.time_ns())
            return self._report([self._process(self.home, batch, route=enabled)])

    def skill_mode(self, enabled: bool, *, dry_run=False, signature=""):
        if type(enabled) is not bool or not self.enabled:
            raise AgentBaseError("Use an enabled update center and a boolean skill mode.")
        with nullcontext() if dry_run else project_lock(self.directory):
            self._check_runtime()
            if signature and self.signature() != signature:
                raise AgentBaseError("Preview expired.")
            batch = "" if dry_run else str(time.time_ns())
            return self._report([self._process(self.home, batch, skill_mode=enabled)])

    def share(self, root: Path, *, dry_run=False, signature=""):
        root = root.absolute()
        with nullcontext() if dry_run else project_lock(self.directory):
            self._check_runtime()
            if root not in self.projects():
                raise AgentBaseError("Register this project before migration.")
            if signature and self.signature() != signature:
                raise AgentBaseError("Preview expired.")
            batch = "" if dry_run else str(time.time_ns())
            return self._report([self._process(root, batch, share=True)])

    def apply(self, all_projects=True, *, release="", signature="", excluded=()):
        with project_lock(self.directory):
            self._check_runtime(release)
            if signature and self.signature() != signature:
                raise AgentBaseError("Preview expired.")
            if release:
                # The candidate must understand registered projects before switching
                # the shared CLI, even when the request only updates the global build.
                failures = [row for root in self.projects()
                            if (row := self._process(root))["state"] == "blocked"]
                if failures:
                    return self._report([_row(self.home, True, "blocked", reason="compatibility"), *failures])
            batch = str(time.time_ns())
            rows = []
            for index, root in enumerate([self.home, *(self.projects() if all_projects else [])]):
                if index in excluded:
                    rows.append(_row(root, index == 0, "blocked", reason="protected"))
                else:
                    rows.append(self._process(root, batch, release=release if not index else ""))
                if not index and release and rows[0]["state"] == "blocked":
                    break
            return self._report(rows)

    def restore(self, *, signature=""):
        with project_lock(self.directory):
            self._check_runtime()
            if signature and self.signature() != signature:
                raise AgentBaseError("Preview expired.")
            batch = self.latest_backup()
            if not batch:
                raise AgentBaseError("No backup available.")
            rows = [self._process(root, batch, undo=True) for root in [*self.projects(), self.home]
                    if self._backup(batch, root).is_file()]
            if not rows:
                raise AgentBaseError("Backup targets not registered.")
            return self._report(rows)
