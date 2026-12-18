"""Small, opt-in interface to the launcher-owned update center."""

from __future__ import annotations

import secrets
import threading
import time

from . import releases
from .updates import ERRORS


class UpdateActions:
    def __init__(self, center):
        self.center = center
        state = center.installed()
        self.build = state["release"] or state["base"]
        self.lock = threading.Lock()
        self.tickets = {}

    def request(self, action, key):
        if not self.lock.acquire(blocking=False):
            return 409, {"error": "busy"}
        try:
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
                    if i < len(result["rows"]):
                        result["rows"][i] = preview["rows"][i]
            return 200, result | {"restart": preview["revision"] != result["revision"]}
        except ERRORS:
            return 503, {"error": "failed"}
        finally:
            self.lock.release()
