"""Opt-in observer for one local Codex thread tree. No provider writes or transcript API."""

from __future__ import annotations

import json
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
from .office_metrics import attach, codex_skill, codex_usage, completed_reads

# Private formats can change. Only recognize complete records with known envelope prefixes.
_HEADER = rb'^\{"timestamp":"([\dT:.Z+-]{16,40})",(?:"ordinal":\d+,)?"type":"'
_TURN = re.compile(_HEADER + rb'event_msg","payload":\{"type":"(task_started|task_complete|turn_aborted)"', re.M)
_EVENT = re.compile(_HEADER, re.M)
_CALL = re.compile(_HEADER + rb'response_item","payload":\{"type":"(?:function_call|custom_tool_call|web_search_call)"', re.M)
_COUNT = re.compile(_HEADER + rb'(?:token_usage_record"|event_msg","payload":\{"type":"token_count")')
_SKILL = re.compile(_HEADER + rb'event_msg","payload":\{"type":"(?:skill_invoked|skill_used)"')
_COMPLETED = re.compile(_HEADER + rb'event_msg","payload":\{"type":"item_completed"')
_TOOLS = {
    "apply_patch": "edit", "exec_command": "terminal", "shell_command": "terminal", "shell": "terminal",
    "spawn_agent": "delegate", "send_input": "coordinate", "wait_agent": "wait", "wait_for_agent": "wait",
    "view_image": "image", "web_search": "web", "update_plan": "plan", "read_file": "read",
}
_STATES = {b"task_started": "working", b"task_complete": "done", b"turn_aborted": "stopped"}
_BLOCK = 256 * 1024
_MAX_RECORD = 8 * 1024 * 1024
_HISTORY = 8 * 1024 * 1024
_EMPTY = ((), 0, None, {}, None)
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


def _payload(data, match, thread):
    """Validate complete envelopes before a prefix can affect turn state or freshness."""
    if not data.endswith(b"\n"):
        return None
    try:
        record = json.loads(data)
        if record["timestamp"] != match[1].decode("ascii") or not isinstance(record["type"], str) or not record["type"]:
            return None
        _seconds(match[1])
        if match.re == _TURN and record["type"] != "event_msg":
            return None
        if match.re == _CALL and record["type"] != "response_item":
            return None
        if match.re == _COUNT and record["type"] not in ("event_msg", "token_usage_record"):
            return None
        if match.re == _SKILL and record["type"] != "event_msg":
            return None
        payload = record.get("payload")
        if not isinstance(payload, dict):
            return None
        if record["type"] == "token_usage_record" or payload.get("type") in (
            "skill_invoked", "skill_used", "token_count", "function_call", "custom_tool_call", "item_completed"
        ):
            if payload.get("thread_id", thread) != thread:
                return None
        return payload
    except (KeyError, TypeError, ValueError, OverflowError, OSError, RecursionError):
        return None


def _activity(payload, call):
    # Tool categories never depend on free text or command contents.
    try:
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


def _read_at(stream, offset, count):
    stream.seek(offset)
    data = stream.read(count)
    if len(data) != count:
        raise OSError("Rollout changed while reading")
    return data


def _records(stream, start, size):
    """Walk complete JSONL rows backwards, including rows split across blocks."""
    right, end = size, None
    while right > start:
        left = max(start, right - _BLOCK)
        block = _read_at(stream, left, right - left)
        cursor = len(block)
        while cursor >= 0:
            newline = block.rfind(b"\n", 0, cursor)
            if newline < 0 and left > start:
                break
            offset = left + newline + 1
            if end is not None:
                length = end - offset
                if end <= right:
                    data = block[newline + 1:end - left]
                else:
                    # An oversized row can invalidate a marker, never prove one.
                    data = _read_at(stream, offset, length if length <= _MAX_RECORD else 256)
                yield offset, end, data
            end = offset
            cursor = newline
        right = left


def _turn_key(payload):
    value = payload.get("turn_id")
    return digest(value) if isinstance(value, str) and 0 < len(value) <= 128 and value.isascii() else None


def _scan(stream, start, size, previous, anchor, thread, turn_key):
    turns, observed, activity, previous_skills, usage = previous
    skills = {}
    recent = []
    boundary = start
    found_call = found_usage = False
    # The turn marker comes after its events in this reverse scan. Defer only
    # reduced catalog data, and keep no raw paths, commands, output or IDs.
    reads = {}
    for offset, end, data in _records(stream, start, size):
        if boundary == start:
            boundary = end
            last = _EVENT.match(data)
            if last and _payload(data, last, thread) is not None:
                observed = _seconds(last[1])
        # Limit optional history, never the search for the latest lifecycle event.
        if recent and size - offset > _HISTORY:
            break
        if marker := _TURN.match(data):
            if not recent:
                anchor = offset
            payload = _payload(data, marker, thread)
            if not payload or payload.get("type") != marker[2].decode("ascii"):
                turns = ()
                turn_key = None
                break
            if not recent:
                turn_key = _turn_key(payload) if marker[2] == b"task_started" else None
            recent.append((_STATES[marker[2]], _seconds(marker[1])))
            if len(recent) == 4 or size - offset >= _HISTORY:
                break
        elif not found_usage and len(data) <= 64 * 1024 and (count := _COUNT.match(data)):
            payload = _payload(data, count, thread)
            if payload and (totals := codex_usage(payload)):
                usage = (_seconds(count[1]), totals)
                found_usage = True
        elif (not recent and len(data) <= 512 * 1024 and (event := _COMPLETED.match(data))
              and b'"type":"CommandExecution"' in data[:1024] and b"SKILL.md" in data):
            payload = _payload(data, event, thread)
            if payload and (turn := _turn_key(payload)) and (turn in reads or len(reads) < 16):
                for name in completed_reads(payload, thread):
                    reads.setdefault(turn, {}).setdefault(name, (_seconds(event[1]), "loaded"))
        elif not recent and (event := _CALL.match(data) or _SKILL.match(data)):
            payload = _payload(data, event, thread) if len(data) <= 512 * 1024 else None
            if event.re == _CALL and not found_call:
                found_call = True
                activity = _activity(payload, event)
            if payload and (hit := codex_skill(payload)):
                skills.setdefault(hit[0], (_seconds(event[1]), hit[1]))
    if recent and not found_call:
        activity = None
    if not recent:
        skills = previous_skills | skills
    for name, entry in reads.get(turn_key, {}).items():
        if name not in skills or (entry[0] >= skills[name][0] and skills[name][1] != "invoked"):
            skills[name] = entry
    turns = (turns + tuple(reversed(recent)))[-4:]
    if not turns or turns[-1][0] != "working":
        activity = None
        skills = {}
    return boundary, anchor, turn_key, (turns, max(observed, activity[1] if activity else 0), activity, skills, usage)


def _guard(stream, end, anchor):
    # Check the last lifecycle header as well as both edges after a possible rewrite.
    length = min(end, 1024)
    marker = _read_at(stream, anchor, min(256, end - anchor)) if anchor is not None else b""
    return digest(_read_at(stream, 0, length) + _read_at(stream, end - length, length) + marker)


class _Cursor:
    """One in-memory summary per file. Revisit partial rows after the next append."""

    def __init__(self, thread):
        self.thread = thread
        self.lock = threading.Lock()
        self.size = self.modified = self.end = 0
        self.guard = None
        self.anchor = None
        self.turn_key = None
        self.summary = _EMPTY

    def read(self, path, size, modified):
        with self.lock:
            if (size, modified) == (self.size, self.modified):
                return self.summary
            with path.open("rb") as stream:
                if size > self.size and self.end and _guard(stream, self.end, self.anchor) == self.guard:
                    end, anchor, turn_key, summary = _scan(stream, self.end, size, self.summary, self.anchor,
                                                           self.thread, self.turn_key)
                else:
                    end, anchor, turn_key, summary = _scan(stream, 0, size, _EMPTY, None, self.thread, None)
                guard = _guard(stream, end, anchor)
            self.size, self.modified = size, modified
            self.anchor = anchor
            self.turn_key = turn_key
            self.end, self.guard, self.summary = end, guard, summary
            return summary


@lru_cache(maxsize=256)
def _cursor(path, device, inode, thread):
    return _Cursor(thread)


def _local_path(value: str) -> Path:
    if os.name == "nt" and re.match(r"^\\\\\?\\[A-Za-z]:\\", value):
        value = value[4:]
    path = Path(value)
    if not path.is_absolute() or path.drive.startswith("\\\\") or ".." in path.parts:
        raise AgentBaseError("Expected an absolute local Codex path.")
    return path


_LAST_TURNS: dict = {}


def _read_turns(home: Path, path: str, thread: str):
    key = (str(home), path, thread)
    try:
        relative = _local_path(path).relative_to(home / "sessions")
        if not relative.name.endswith("-" + thread + ".jsonl"):
            return _EMPTY
        file = confined(home, "sessions/" + relative.as_posix())
        if not file.is_file():
            return _EMPTY
        info = file.stat()
        result = _cursor(file, info.st_dev, info.st_ino, thread).read(file, info.st_size, info.st_mtime_ns)
    except OSError:
        # The log can be locked for a moment on Windows; keep the last reading of this thread.
        return _LAST_TURNS.get(key, _EMPTY)
    except (ValueError, TypeError, OverflowError, RuntimeError):
        return _EMPTY
    if len(_LAST_TURNS) >= 512:
        _LAST_TURNS.clear()
    _LAST_TURNS[key] = result
    return result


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
            turns, last, activity, skills, usage = _read_turns(self.home, path, tid)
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
            item.update(state=state, at=at, last=max(last, at), stale=stale)
            attach(item, skills, usage, now, since=at)
            agents.append(item)
        agents.sort(key=lambda a: (not a["primary"], -a["at"], a["id"]))
        return {"ready": True, "agents": agents, "truncated": len(rows) > 200,
                "events": sorted(events, key=lambda a: -a["at"])[:20]}
