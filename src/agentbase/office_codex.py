"""Opt-in observer for one local Codex thread tree. No provider writes or transcript API."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
from collections import deque
from contextlib import closing
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from .fs import AgentBaseError, confined, digest

# Private formats can change. Only recognize complete records with known envelope prefixes.
_HEADER = rb'^\{"timestamp":"([\dT:.Z+-]{16,40})",(?:"ordinal":\d+,)?"type":"'
_TURN = re.compile(_HEADER + rb'event_msg","payload":\{"type":"(task_started|task_complete|turn_aborted)"', re.M)
_EVENT = re.compile(_HEADER, re.M)
_CALL = re.compile(_HEADER + rb'response_item","payload":\{"type":"(?:function_call|custom_tool_call|web_search_call)"', re.M)
_TOOLS = {
    "apply_patch": "edit", "exec_command": "terminal", "shell_command": "terminal", "shell": "terminal",
    "spawn_agent": "delegate", "send_input": "coordinate", "wait_agent": "wait", "wait_for_agent": "wait",
    "view_image": "image", "web_search": "web", "update_plan": "plan", "read_file": "read",
}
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


def _payload(data, match, end):
    """Validate complete envelopes before a prefix can affect turn state or freshness."""
    stop = data.find(b"\n", match.end(), end + 1)
    if stop < 0:
        return None
    try:
        record = json.loads(data[match.start():stop])
        if record["timestamp"] != match[1].decode("ascii") or not isinstance(record["type"], str) or not record["type"]:
            return None
        if match.re == _TURN and record["type"] != "event_msg":
            return None
        if match.re == _CALL and record["type"] != "response_item":
            return None
        payload = record.get("payload")
        return payload if isinstance(payload, dict) else None
    except (KeyError, TypeError, ValueError, RecursionError):
        return None


def _activity(data, start, end):
    # Do not inspect commands, tool arguments or message text to infer intent.
    calls = deque(_CALL.finditer(data, start, end), maxlen=1)
    if not calls:
        return None
    call = calls[0]
    stop = data.find(b"\n", call.end(), end + 1)
    if stop == -1 or stop - call.start() > 512 * 1024:
        return None
    try:
        payload = _payload(data, call, end)
        if not payload:
            return None
        name = payload.get("name")
        namespace = payload.get("namespace")
        if payload.get("type") == "web_search_call":
            category = "web"
        elif not isinstance(name, str) or not name.strip():
            return None
        elif namespace == "mcp__cua_repl" and name == "js":
            category = "browser"
        elif namespace == "collaboration" and name in ("spawn_agent", "send_message", "followup_task", "wait_agent"):
            category = {"spawn_agent": "delegate", "wait_agent": "wait"}.get(name, "coordinate")
        elif namespace not in (None, "functions"):
            category = "tool"
        else:
            category = _TOOLS.get(name, "tool")
        return category, _seconds(call[1])
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return None


@lru_cache(maxsize=256)
def _markers(path: Path, size: int, modified: int):
    # Cache only lifecycle markers and a fixed category. Skip incomplete boundary records.
    with path.open("rb") as stream:
        offset = max(0, size - _LIMIT)
        stream.seek(offset)
        data = stream.read(size - offset)
    start = data.find(b"\n") + 1 if offset else 0
    end = data.rfind(b"\n")
    if end <= start:
        return (), 0, None
    markers = []
    for marker in deque(_TURN.finditer(data, start, end), maxlen=4):
        payload = _payload(data, marker, end)
        if not payload or payload.get("type") != marker[2].decode("ascii"):
            markers.clear()
        else:
            markers.append(marker)
    turns = tuple((_STATES[m[2]], _seconds(m[1])) for m in markers)
    last = next(_EVENT.finditer(data, data.rfind(b"\n", 0, end) + 1, end), None)
    activity = _activity(data, markers[-1].end(), end) if turns and turns[-1][0] == "working" else None
    # New provider envelopes (e.g. token_usage_record) can refresh, never start, a turn.
    observed = _seconds(last[1]) if last and _payload(data, last, end) else 0
    return turns, max(observed, activity[1] if activity else 0), activity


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
            return (), 0, None
        file = confined(home, "sessions/" + relative.as_posix())
        if not file.is_file():
            return (), 0, None
        info = file.stat()
        return _markers(file, info.st_size, info.st_mtime_ns)
    except (OSError, ValueError, TypeError, OverflowError, RuntimeError):
        return (), 0, None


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
            turns, last, activity = _read_turns(self.home, path, tid)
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
            if state == "working" and not stale and activity and at <= activity[1] <= now:
                item.update(activity=activity[0], activityAt=activity[1])
            agents.append(item | {"state": state, "at": at, "last": max(last, at), "stale": stale})
        agents.sort(key=lambda a: (not a["primary"], -a["at"], a["id"]))
        return {"ready": True, "agents": agents, "truncated": len(rows) > 200,
                "events": sorted(events, key=lambda a: -a["at"])[:20]}
