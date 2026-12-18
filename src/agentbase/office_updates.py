"""Small, opt-in interface to the launcher-owned update center."""

from __future__ import annotations

import secrets
import threading
import time

from . import releases, security, skill_updates
from .projects import identity, inventory
from .updates import ERRORS, _check_root


class UpdateActions:
    def __init__(self, center):
        self.center = center
        state = center.installed()
        self.build = state["release"] or state["base"]
        self.lock = threading.Lock()
        self.tickets = {}
        self.project_tickets = {}
        self.library_tickets = {}

    def _library(self, action, key):
        # All paths come from the local registry. A skill-mode ticket can never
        # authorize a project review, an upgrade, or the opposite mode.
        self.center._check_runtime()
        signature = self.center.signature()
        if action in ("library", "sources") and key == action:
            self.library_tickets.clear()

            def issue(operation, root=None):
                token = secrets.token_urlsafe(32)
                self.library_tickets[token] = (operation, root, identity(root) if root else "",
                                                signature, time.monotonic() + 300)
                return token

            result = skill_updates.inventory(self.center.home, online=action == "sources")
            roots = self.center.projects()
            projects = []
            for root in roots:
                try:
                    _check_root(root)
                    if sum(p.name.casefold() == root.name.casefold() for p in roots) == 1:
                        projects.append({"name": root.name, "ticket": issue("review", root)})
                except ERRORS:
                    continue
            if result["auto"] in ("active", "manual", "mixed"):
                mode = "manual" if result["auto"] == "active" else "automatic"
                result.update(ticket=issue(mode), mode=mode)
            return 200, result | {"projects": projects}
        ticket = self.library_tickets.pop(key, None)
        if not ticket or ticket[0] != action:
            return 403, {"error": "expired"}
        _, root, fingerprint, previous, until = ticket
        if time.monotonic() > until or signature != previous:
            return 409, {"error": "expired"}
        if action == "review":
            if root not in self.center.projects() or identity(root) != fingerprint:
                return 409, {"error": "expired"}
            summary = security.overview(root)
            return 200, {k: summary[k] for k in ("state", "changed", "controls")}
        result = self.center.skill_mode(action == "automatic", signature=signature)
        self.library_tickets.clear()
        return (200, result) if result["ok"] else (409, {"error": "expired"})

    def _projects(self, action, key):
        sig = self.center.signature()
        if action == "projects" and key == "projects":
            self.project_tickets.clear()

            def issue(root, operation, fingerprint):
                token = secrets.token_urlsafe(32)
                self.project_tickets[token] = (operation, root, fingerprint, sig, time.monotonic() + 300)
                return token

            return 200, inventory(self.center, issue)
        ticket = self.project_tickets.pop(key, None)
        if not ticket or ticket[0] != action:
            return 403, {"error": "expired"}
        _, root, fingerprint, previous, until = ticket
        if time.monotonic() > until or sig != previous or fingerprint != identity(root):
            return 409, {"error": "expired"}
        self.project_tickets.clear()
        self.tickets.clear()
        if action == "enroll":
            from .compatibility import check_project
            from .install import load_manifest, prepare, verify_global
            try:
                config = check_project(root)
                if load_manifest(root).get("layout") == "shared":
                    verify_global(self.center.home, config["providers"])
            except ERRORS:
                return 409, {"error": "expired"}
            if prepare(root, update=True, before={}):
                return 409, {"error": "expired"}
            return 200, self.center.register(root)
        result = self.center.share(root, signature=sig)
        return (200, result) if result["ok"] else (409, {"error": "expired"})

    def request(self, action, key):
        if not self.lock.acquire(blocking=False):
            return 409, {"error": "busy"}
        try:
            if action in ("library", "sources", "automatic", "manual", "review"):
                return self._library(action, key)
            if action in ("projects", "enroll", "share"):
                return self._projects(action, key)
            if action == "preview" and key == "preview":
                sig = self.center.signature()
                report = releases.preview(self.center, True)
                if sig != self.center.signature():
                    return 409, {"error": "expired"}
                nonce = secrets.token_urlsafe(32)
                if len(self.tickets) >= 8:
                    self.tickets.pop(next(iter(self.tickets)))
                self.tickets[nonce] = (time.monotonic() + 300, sig, report)
                return 200, report | {"ticket": nonce}
            ticket = self.tickets.pop(key, None)
            if not ticket or action not in ("apply", "undo"):
                return 403, {"error": "expired"}
            until, sig, preview = ticket
            if time.monotonic() > until or sig != self.center.signature():
                return 409, {"error": "expired"}
            self.tickets.clear()
            if action == "undo":
                if not preview["backup"]:
                    return 409, {"error": "expired"}
                result = self.center.restore(signature=sig)
            else:
                if self.center.preview()["rows"] != preview["rows"]:
                    return 409, {"error": "expired"}
                excluded = [i for i, row in enumerate(preview["rows"]) if row["state"] == "blocked"]
                result = releases.execute(self.center, True, preview["candidate"], sig, excluded)
                for i in excluded:
                    if i < len(result["rows"]) and result["rows"][i]["reason"] == "protected":
                        result["rows"][i] = preview["rows"][i]
            return 200, result | {"restart": preview["revision"] != result["revision"]}
        except ERRORS:
            return 503, {"error": "failed"}
        finally:
            self.lock.release()
