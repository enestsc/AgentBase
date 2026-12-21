"""Opt-in, read-only view of recent Codex and Claude Code activity for this OS account."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
import threading
import time
from contextlib import closing
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from .fs import confined, digest
from .office_codex import _local_path, _read_turns, thread_key
from .office_metrics import ClaudeMetrics, attach

DAY = 86400
CAP = 200
TAIL = 512 * 1024
# How long a provider's last good reading survives read failures, and how long SQLite waits on a lock.
GRACE = 15
# Background commands and agents outlive the turn that started them. A job whose end was never
# written (the host was closed) is forgotten after JOB_AGE.
JOB_AGE = 2 * 3600
BACKLOG = 16 * 1024 * 1024
_JOB_MARKS = (b'"backgroundTaskId"', b'"isAsync"', b'<task-notification>', b'"task_id"')
DB_TIMEOUT = 1.0
_ERRORS = (OSError, ValueError, TypeError, OverflowError, RuntimeError, sqlite3.Error)
_CLAUDE_TOOLS = {"Read": "read", "Grep": "search", "Glob": "search", "Edit": "edit", "Write": "edit",
                 "MultiEdit": "edit", "Bash": "terminal", "WebFetch": "web", "WebSearch": "web",
                 "Agent": "delegate", "Task": "delegate", "TodoWrite": "plan", "SendMessage": "coordinate"}
_RECENT = """
SELECT t.id,t.cwd,t.rollout_path,t.agent_path,t.updated_at,e.parent_thread_id,{session_name},t.archived
FROM threads t LEFT JOIN thread_spawn_edges e ON e.child_thread_id=t.id
WHERE t.updated_at>=? AND (t.archived=0 OR e.parent_thread_id IS NOT NULL)
  AND (e.parent_thread_id IS NOT NULL OR t.source NOT LIKE '%"subagent"%')
ORDER BY t.updated_at DESC, t.id LIMIT ?
"""


def project_identity(cwd: str) -> tuple[str, str]:
    # Never access a project path from a session record. Only derive a local display name.
    path = _local_path(cwd)
    parts = [part.casefold() for part in path.parts]
    for index in range(2, len(parts)):
        if parts[index] == ".workspace" or parts[index:index+2] == [".claude", "worktrees"]:
            path = Path(*path.parts[:index])
            break
    name = path.name
    if not name.isprintable() or not name or name.startswith("."):
        name = "Proje"
    return digest(os.path.normcase(str(path)))[:12], name[:72]


def _agent(provider, project, group, key, primary, role, state, at, last, now):
    return {"provider": provider, "source": "recent", "projectId": project[0], "projectName": project[1],
            "id": key, "group": group, "primary": primary, "role": "Orchestrator" if primary else role,
            "state": state, "at": at, "last": last, "stale": state == "working" and not 0 <= now - last < 300}


def _display_name(value):
    # Provider display names only. Never fall back to title, preview or user messages.
    if not isinstance(value, str) or not value.isprintable() or len(value) > 180:
        return ""
    if re.search(r"(?i)://|[/\\]|@|[<>{}]|(?:key|token|password|secret|şifre)\s*[:=]|bearer\s|[\w-]{32,}", value):
        return ""
    return " ".join(value.split())[:96]


def _codex(home: Path, now: int, names=False):
    uri = confined(home, "state_5.sqlite").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=DB_TIMEOUT)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        columns = {r[1] for r in db.execute("PRAGMA table_info(threads)")}
        field = "t.name" if names and "name" in columns else "NULL"
        rows = db.execute(_RECENT.format(session_name=field), (now - DAY, CAP + 1)).fetchall()
        roots = {r[0]: (r[1], r[5], r[6]) for r in rows}
        # A parent can be outside the activity window or the displayed row budget.
        pending = {r[5] for r in rows if r[5]} - roots.keys()
        for _ in range(12):
            if not pending:
                break
            extra = db.execute(f"""SELECT t.id,t.cwd,e.parent_thread_id,{field} FROM threads t
                LEFT JOIN thread_spawn_edges e ON e.child_thread_id=t.id
                WHERE t.id IN ({','.join('?' for _ in pending)})""", tuple(pending)).fetchall()
            roots.update({r[0]: r[1:] for r in extra})
            pending = {r[2] for r in extra if r[2]} - roots.keys()
    agents, skipped = [], 0
    for tid, cwd, path, label, updated, parent, _, archived in rows[:CAP]:
        try:
            ancestor, seen = tid, set()
            while ancestor in roots and roots[ancestor][1] and ancestor not in seen:
                seen.add(ancestor)
                ancestor = roots[ancestor][1]
            root, _, session_name = roots.get(ancestor, (cwd, None, None))
            project = project_identity(root)
            name = (label or "").removeprefix("/root/")
            if len(name) > 64 or not re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*", name):
                name = "Subagent"
            turns, last, activity, skills, usage = _read_turns(home, path, tid)
            state, at = turns[-1] if turns else ("unknown", int(updated))
            agent = _agent("codex", project, thread_key(ancestor), thread_key(tid), not parent,
                           name, "stopped" if archived else state, at, max(last, at), now)
            attach(agent, skills, usage, now, since=at)
            if not archived and not agent["stale"] and activity and at <= activity[1] <= now:
                agent.update(activity=activity[0], activityAt=activity[1])
            if names and (display := _display_name(session_name)):
                agent["sessionName"] = display
            agents.append(agent)
        except _ERRORS:
            skipped += 1
    return agents, len(rows) > CAP, skipped


_INTERRUPT = "[Request interrupted by user"


def _interrupted(content) -> bool:
    """Only compare the fixed marker. The message text itself is never kept."""
    if isinstance(content, str):
        return content.startswith(_INTERRUPT)
    return isinstance(content, list) and any(
        isinstance(block, dict) and block.get("type") == "text"
        and isinstance(block.get("text"), str) and block["text"].startswith(_INTERRUPT)
        for block in content)


def _claude_record(row, session: str, worker: str):
    # Only keep derived lifecycle metadata. Message bodies never enter the snapshot.
    if not isinstance(row, dict) or row.get("sessionId") != session or row.get("type") not in ("assistant", "user"):
        return None
    if row.get("isMeta") or not isinstance(row.get("message"), dict):
        return None
    if (not worker and row.get("isSidechain")) or row.get("agentId") not in (None, worker):
        return None
    content = row["message"].get("content")
    if not (isinstance(content, (str, list)) and content) and not (
        row["type"] == "assistant" and (row["message"].get("stop_reason") or row.get("stopReason"))
    ):
        return None
    at = int(datetime.fromisoformat(row.get("timestamp")).timestamp())
    state, activity = "working", None
    if row["type"] == "user" and _interrupted(content):
        # Kullanıcı turu elle durdurunca Claude assistant satırı yazmaz; yalnızca bu işaret kalır.
        # Bunu tanımazsak durdurulmuş sohbet 5 dakika boyunca "çalışıyor" görünür.
        return "stopped", at, None
    if row["type"] == "assistant":
        reason = row["message"].get("stop_reason") or row.get("stopReason")
        if reason in ("end_turn", "stop_sequence", "max_tokens", "refusal"):
            state = "done"
        elif reason not in ("tool_use", "pause_turn", None):
            state = "unknown"
        if state == "working" and isinstance(content, list):
            for block in reversed(content):
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    name = block.get("name")
                    activity = _CLAUDE_TOOLS.get(name, "tool") if isinstance(name, str) and name.strip() else None
                    break
    return state, at, activity


def _only_results(content) -> bool:
    return isinstance(content, list) and bool(content) and all(
        isinstance(block, dict) and block.get("type") == "tool_result" for block in content)


def _handed_back(row) -> bool:
    content = row["message"].get("content")
    return isinstance(content, list) and any(
        isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "SubagentHandback"
        for block in content)


def _claude_project(row, folder):
    # Claude encodes the initial project directory in the log folder. A later
    # tool can run in a subdirectory. Compare prefixes without touching that tree.
    cwd = _local_path(row.get("cwd"))
    for parent in cwd.parents:
        if re.sub(r"[^a-zA-Z0-9]", "-", str(parent)).casefold() == folder.casefold():
            cwd = parent
            break
    return project_identity(str(cwd))


def _job_row(row, session: str, jobs: dict):
    """Track only job identifiers and start times. Commands and outputs are never kept."""
    if not isinstance(row, dict) or row.get("sessionId") != session or row.get("isSidechain"):
        return
    result, note = row.get("toolUseResult"), ""
    if row.get("type") == "queue-operation":
        note = row.get("content")
    elif row.get("type") == "user" and (row.get("origin") or {}).get("kind") == "task-notification":
        note = (row.get("message") or {}).get("content")
    if isinstance(note, str) and note.startswith("<task-notification>") and "<status>" in note:
        for job in re.findall(r"<task-id>([\w-]{1,64})</task-id>", note):
            jobs.pop(job, None)
    elif row.get("type") == "user" and isinstance(result, dict):
        started = result.get("backgroundTaskId") or (result.get("isAsync") is True and result.get("agentId"))
        if isinstance(started, str):
            jobs[started] = int(datetime.fromisoformat(row.get("timestamp")).timestamp())
        elif isinstance(result.get("task_id"), str):
            jobs.pop(result["task_id"], None)


def _claude_jobs(path: Path, session: str, size: int, now: int, seen: dict) -> bool:
    """Read only what was appended since the last snapshot."""
    offset, jobs = seen.get(path, (None, {}))
    if offset is None or size < offset:
        offset, jobs = max(0, size - BACKLOG), {}
    if size > offset:
        with path.open("rb") as stream:
            stream.seek(offset)
            for line in stream:
                if not line.endswith(b"\n"):
                    break
                offset += len(line)
                if any(mark in line for mark in _JOB_MARKS):
                    try:
                        _job_row(json.loads(line), session, jobs)
                    except _ERRORS:
                        continue
    seen[path] = (offset, jobs)
    return any(0 <= now - at < JOB_AGE for at in jobs.values())


@lru_cache(maxsize=256)
def _claude_tail(path: Path, session: str, size: int, mtime: int, names: bool):
    with path.open("rb") as stream:
        offset = max(0, size - TAIL)
        stream.seek(offset)
        lines = stream.read(size - offset).split(b"\n")
    marker = display = None
    metrics = ClaudeMetrics(partial=bool(offset or lines[-1]))
    worker = path.stem.removeprefix("agent-") if path.parent.name == "subagents" else ""
    folder = path.parents[2].name if worker else path.parent.name
    # A subagent that reports with SubagentHandback ends on that call and its result, without end_turn.
    closing = bool(worker)
    for line in reversed(lines[1 if offset else 0:-1]):
        try:
            row = json.loads(line)
            if names and display is None and (b'"custom-title"' in line or b'"ai-title"' in line):
                if isinstance(row, dict) and row.get("sessionId") == session and row.get("type") in ("custom-title", "ai-title"):
                    display = _display_name(row.get("customTitle") or row.get("aiTitle"))
            if record := _claude_record(row, session, worker):
                if not marker:
                    marker = (_claude_project(row, folder), *record)
                if closing:
                    if row["type"] == "assistant":
                        closing = False
                        if _handed_back(row):
                            marker = (marker[0], "done", marker[2], None)
                    elif not _only_results(row["message"].get("content")):
                        closing = False
                metrics.observe(row, record[0], record[1])
        except _ERRORS:
            metrics.partial = True
            continue
    return (*marker, display, metrics.skills, metrics.summary()) if marker else None


def _entries(directory: Path, refused=None):
    for entry in directory.iterdir():
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        except PermissionError:
            if refused is not None:
                refused.append(entry)
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            continue
        if stat.S_ISDIR(info.st_mode) or (entry.suffix == ".jsonl" and stat.S_ISREG(info.st_mode)):
            yield entry, info


def _child_entries(directory: Path, refused: list):
    # Windows can briefly refuse a folder that is being created, renamed or scanned.
    try:
        yield from _entries(directory, refused)
    except FileNotFoundError:
        return
    except PermissionError:
        refused.append(directory)


def _claude_files(home: Path, since: int, refused: list):
    base = confined(home, "projects")
    for folder, info in _entries(base, refused):
        if not stat.S_ISDIR(info.st_mode):
            continue
        for entry, meta in _child_entries(folder, refused):
            if stat.S_ISREG(meta.st_mode):
                if meta.st_mtime >= since:
                    yield entry, entry.stem, True, meta.st_mtime
                continue
            for sub, subinfo in _child_entries(entry, refused):
                if sub.name != "subagents" or not stat.S_ISDIR(subinfo.st_mode):
                    continue
                for file, agent in _child_entries(sub, refused):
                    if stat.S_ISREG(agent.st_mode) and file.stem.startswith("agent-") and agent.st_mtime >= since:
                        yield file, entry.name, False, agent.st_mtime


def _claude_meta(home: Path, file: Path, names: bool):
    """Claude writes agent-<id>.meta.json beside each subagent log: its type and task title.

    Tür (ör. general-purpose) kimlik biçiminde olduğu için her zaman gösterilir. Görev başlığı
    serbest metindir; yalnızca --session-names açıkken ve temizlenerek gösterilir."""
    try:
        meta = confined(home, file.with_suffix(".meta.json").relative_to(home).as_posix())
        if not meta.is_file() or meta.stat().st_size > 16384:
            return None, None
        data = json.loads(meta.read_text(encoding="utf-8"))
    except _ERRORS:
        return None, None
    kind = data.get("agentType") if isinstance(data, dict) else None
    kind = kind if isinstance(kind, str) and re.fullmatch(r"[\w.:-]{1,48}", kind) else None
    task = _display_name(data.get("description")) if names and isinstance(data, dict) else ""
    return kind, task or None


def _claude(home: Path, now: int, names=False, memo=None, jobs=None):
    memo = {} if memo is None else memo
    jobs = {} if jobs is None else jobs
    refused = []
    candidates = sorted(_claude_files(home, now - DAY, refused), key=lambda item: -item[3])
    listed = [(file, session, primary, None) for file, session, primary, _ in candidates[:CAP]]
    if refused:
        # The scan was partial: keep recently read logs that could not be listed this time.
        seen = {item[0] for item in listed}
        listed += [(file, session, primary, marker) for file, (marker, session, primary, at) in memo.items()
                   if file not in seen and time.monotonic() - at < GRACE]
    agents, skipped = {}, 0
    for file, session, primary, carried in listed:
        try:
            path = None if carried else confined(home, file.relative_to(home).as_posix())
            try:
                if path:
                    info = path.stat()
                    marker = _claude_tail(path, session, info.st_size, info.st_mtime_ns, names and primary)
                else:
                    marker = carried
            except OSError:
                if file not in memo:
                    raise
                marker = None
            if not marker:
                # A locked file, or a tail filled by one huge record, must not remove a known agent.
                skipped += 1
                if file not in memo:
                    continue
                marker = memo[file][0]
            if not carried:
                memo[file] = (marker, session, primary, time.monotonic())
            project, state, at, activity, display, skills, usage = marker
            if at < now - DAY:
                continue
            group = digest("agentbase.claude/" + session)[:12]
            key = group if primary else digest(group + "/" + file.stem)[:12]
            if key not in agents or agents[key]["at"] < at:
                agents[key] = _agent("claude", project, group, key, primary, "Subagent", state, at, at, now)
                attach(agents[key], skills, usage, now)
                if not primary:
                    kind, task = _claude_meta(home, file, names)
                    if kind:
                        agents[key]["role"] = kind
                    if task:
                        agents[key]["task"] = task
                if activity and not agents[key]["stale"]:
                    agents[key].update(activity=activity, activityAt=at)
                if display:
                    agents[key]["sessionName"] = display
                waiting = state == "done" or agents[key]["stale"]
                if primary and path and _claude_jobs(path, session, info.st_size, now, jobs) and waiting:
                    agents[key].update(state="working", stale=False, activity="background", activityAt=at)
        except _ERRORS:
            skipped += 1
    for gone in memo.keys() - {item[0] for item in listed}:
        del memo[gone]
    for row in agents.values():
        if not row["primary"] and (root := agents.get(row["group"])):
            for field in ("projectId", "projectName", "sessionName"):
                if field in root:
                    row[field] = root[field]
    return list(agents.values()), len(candidates) > CAP, skipped + len(refused)


class OfficeHub:
    """Read each provider independently, even when the other one is absent."""

    def __init__(self, *, session_names=False):
        self.session_names = session_names
        self.lock = threading.Lock()
        self.last_read = float("-inf")
        self.result = {}
        self.good = {}
        self.claude_memo = {}
        self.claude_jobs = {}

    def snapshot(self) -> dict:
        with self.lock:
            if time.monotonic() - self.last_read >= 1:
                self.result = self._read()
                self.last_read = time.monotonic()
            return self.result

    def _read(self):
        now = int(time.time())
        agents, providers = [], {}
        for provider, env, reader in (("codex", "CODEX_HOME", _codex), ("claude", "CLAUDE_CONFIG_DIR", _claude)):
            try:
                home = _local_path(os.getenv(env) or str(Path.home() / ("." + provider))).resolve()
                extra = {"memo": self.claude_memo, "jobs": self.claude_jobs} if provider == "claude" else {}
                rows, truncated, skipped = reader(home, now, self.session_names, **extra)
                status = {"ready": True, "truncated": truncated, "skipped": skipped}
                self.good[provider] = (time.monotonic(), [dict(row) for row in rows], status)
                agents.extend(rows)
                providers[provider] = status
            except _ERRORS:
                at, rows, status = self.good.get(provider, (float("-inf"), [], {}))
                if time.monotonic() - at < GRACE:
                    agents.extend(dict(row) for row in rows)
                    providers[provider] = status | {"retrying": True}
                else:
                    providers[provider] = {"ready": False}
        names = {}
        for row in agents:
            names.setdefault(row["projectName"].casefold(), set()).add(row["projectId"])
        for row in agents:
            if len(names[row["projectName"].casefold()]) > 1:
                row["projectName"] += " · " + row["projectId"][:6]
        agents.sort(key=lambda a: (a["projectName"].casefold(), a["provider"], a["group"], a["id"]))
        return {"project": "Bu bilgisayar", "hub": providers, "agents": agents, "events": [], "claims": [], "edits": []}
