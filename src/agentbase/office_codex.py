"""Opt-in observer for one local Codex thread tree. No provider writes or transcript API."""

from __future__ import annotations

import os
import re
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from .fs import AgentBaseError, confined, digest

# Private formats can change. Only recognize complete records with known envelope prefixes.
_HEADER = rb'^\{"timestamp":"([\dT:.Z+-]{16,40})",(?:"ordinal":\d+,)?"type":"'
_TURN = re.compile(_HEADER + rb'event_msg","payload":\{"type":"(task_started|task_complete|turn_aborted)"', re.M)
_EVENT = re.compile(_HEADER, re.M)
_STATES = {b"task_started": "working", b"task_complete": "done", b"turn_aborted": "stopped"}
_LIMIT = 8 * 1024 * 1024
_TREE = """
WITH RECURSIVE family(id) AS (
  SELECT id FROM threads WHERE id=? AND matches_project(cwd)
  UNION
  SELECT e.child_thread_id FROM thread_spawn_edges e JOIN family f ON e.parent_thread_id=f.id
  JOIN threads child ON child.id=e.child_thread_id WHERE matches_project(child.cwd)
  LIMIT 201
)
SELECT t.id,t.rollout_path,t.agent_path,t.archived,t.updated_at
FROM family JOIN threads t ON t.id=family.id
ORDER BY t.id=? DESC, t.updated_at DESC, t.id
"""


def thread_key(thread: str) -> str:
    return digest("agentbase.codex/" + thread)[:12]


def _seconds(raw: bytes) -> int:
    return int(datetime.fromisoformat(raw.decode("ascii")).timestamp())


@lru_cache(maxsize=256)
def _markers(path: Path, size: int, modified: int) -> tuple[tuple[tuple[str, int], ...], int]:
    # Cache only lifecycle metadata. Skip partial records at both ends, including mid-append.
    with path.open("rb") as stream:
        offset = max(0, size - _LIMIT)
        stream.seek(offset)
        data = stream.read(size - offset)
    start = data.find(b"\n") + 1 if offset else 0
    end = data.rfind(b"\n")
    if end <= start:
        return (), 0
    turns = [(_STATES[m[2]], _seconds(m[1])) for m in _TURN.finditer(data, start, end)]
    last = next(_EVENT.finditer(data, data.rfind(b"\n", 0, end) + 1, end), None)
    return tuple(turns[-4:]), _seconds(last[1]) if last else 0


def _local_path(value: str) -> Path:
    if os.name == "nt" and re.match(r"^\\\\\?\\[A-Za-z]:\\", value):
        value = value[4:]
    path = Path(value)
    if not path.is_absolute() or path.drive.startswith("\\\\") or ".." in path.parts:
        raise AgentBaseError("Expected an absolute local Codex path.")
    return path


def _read_turns(home: Path, path: str, thread: str):
    try:
        relative = _local_path(path).relative_to(home / "sessions")
        if not relative.name.endswith("-" + thread + ".jsonl"):
            return (), 0
        file = confined(home, "sessions/" + relative.as_posix())
        if not file.is_file():
            return (), 0
        info = file.stat()
        return _markers(file, info.st_size, info.st_mtime_ns)
    except (OSError, ValueError, TypeError, OverflowError, RuntimeError):
        return (), 0


def _same_project(cwd: str, root: Path) -> bool:
    try:
        return isinstance(cwd, str) and _local_path(cwd) == root
    except ValueError:
        return False


class CodexTree:
    """Read only the launching session and descendants from the known local metadata schema."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.thread = os.getenv("CODEX_THREAD_ID", "")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", self.thread):
            raise AgentBaseError("Run office --current-codex from the root Codex session with CODEX_THREAD_ID available.")
        self.home = _local_path(os.getenv("CODEX_HOME") or str(Path.home() / ".codex")).resolve()
        self.lock = threading.Lock()
        self.last_read = float("-inf")
        self.result = {}

    def snapshot(self) -> dict:
        with self.lock:
            if time.monotonic() - self.last_read >= 1:
                try:
                    self.result = self._read()
                except (sqlite3.Error, OSError, TypeError, ValueError, RuntimeError):
                    self.result = {"ready": False, "agents": [], "events": []}
                self.last_read = time.monotonic()
            return self.result

    def _read(self) -> dict:
        uri = confined(self.home, "state_5.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=0.25)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.create_function("matches_project", 1, lambda cwd: _same_project(cwd, self.root))
            rows = db.execute(_TREE, (self.thread, self.thread)).fetchall()
        if not rows or rows[0][0] != self.thread:
            raise ValueError("No matching root")
        now = int(time.time())
        agents, events = [], []
        for tid, path, name, archived, updated in rows[:200]:
            primary = tid == self.thread
            key = thread_key(tid)
            label = (name or "").removeprefix("/root/")
            if not re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*", label) or len(label) > 64:
                label = "Subagent"
            turns, last = _read_turns(self.home, path, tid)
            state, at = turns[-1] if turns else ("unknown", updated)
            item = {"provider": "codex", "source": "native", "id": key, "primary": primary,
                    "role": "Orchestrator" if primary else label}
            for kind, timestamp in reversed(turns):
                events.append(item | {"state": kind, "at": timestamp})
            if archived:
                state = "stopped"
            elif primary and state == "done":
                state = "idle"
            stale = state == "working" and not 0 <= now - max(last, at) < 300
            agents.append(item | {"state": state, "at": at, "stale": stale})
        agents.sort(key=lambda a: (not a["primary"], -a["at"], a["id"]))
        return {"ready": True, "agents": agents, "truncated": len(rows) > 200,
                "events": sorted(events, key=lambda a: -a["at"])[:20]}
