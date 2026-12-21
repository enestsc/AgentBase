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
    with closing(sqlite3.connect(uri, uri=True, timeout=0.25)) as db:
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


def _claude_project(row, folder):
    # Claude encodes the initial project directory in the log folder. A later
    # tool can run in a subdirectory. Compare prefixes without touching that tree.
    cwd = _local_path(row.get("cwd"))
    for parent in cwd.parents:
        if re.sub(r"[^a-zA-Z0-9]", "-", str(parent)).casefold() == folder.casefold():
            cwd = parent
            break
    return project_identity(str(cwd))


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
    for line in reversed(lines[1 if offset else 0:-1]):
        try:
            row = json.loads(line)
            if names and display is None and (b'"custom-title"' in line or b'"ai-title"' in line):
                if isinstance(row, dict) and row.get("sessionId") == session and row.get("type") in ("custom-title", "ai-title"):
                    display = _display_name(row.get("customTitle") or row.get("aiTitle"))
            if record := _claude_record(row, session, worker):
                if not marker:
                    marker = (_claude_project(row, folder), *record)
                metrics.observe(row, record[0], record[1])
        except _ERRORS:
            metrics.partial = True
            continue
    return (*marker, display, metrics.skills, metrics.summary()) if marker else None


def _entries(directory: Path):
    for entry in directory.iterdir():
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            continue
        if stat.S_ISDIR(info.st_mode) or (entry.suffix == ".jsonl" and stat.S_ISREG(info.st_mode)):
            yield entry, info


def _claude_files(home: Path, since: int):
    base = confined(home, "projects")
    for folder, info in _entries(base):
        if not stat.S_ISDIR(info.st_mode):
            continue
        for entry, meta in _entries(folder):
            if stat.S_ISREG(meta.st_mode):
                if meta.st_mtime >= since:
                    yield entry, entry.stem, True, meta.st_mtime
                continue
            for sub, subinfo in _entries(entry):
                if sub.name != "subagents" or not stat.S_ISDIR(subinfo.st_mode):
                    continue
                for file, agent in _entries(sub):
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


def _claude(home: Path, now: int, names=False):
    candidates = sorted(_claude_files(home, now - DAY), key=lambda item: -item[3])
    agents, skipped = {}, 0
    for file, session, primary, _ in candidates[:CAP]:
        try:
            path = confined(home, file.relative_to(home).as_posix())
            info = path.stat()
            marker = _claude_tail(path, session, info.st_size, info.st_mtime_ns, names and primary)
            if not marker:
                skipped += 1
                continue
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
        except _ERRORS:
            skipped += 1
    for row in agents.values():
        if not row["primary"] and (root := agents.get(row["group"])):
            for field in ("projectId", "projectName", "sessionName"):
                if field in root:
                    row[field] = root[field]
    return list(agents.values()), len(candidates) > CAP, skipped


class OfficeHub:
    """Read each provider independently, even when the other one is absent."""

    def __init__(self, *, session_names=False):
        self.session_names = session_names
        self.lock = threading.Lock()
        self.last_read = float("-inf")
        self.result = {}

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
                rows, truncated, skipped = reader(home, now, self.session_names)
                agents.extend(rows)
                providers[provider] = {"ready": True, "truncated": truncated, "skipped": skipped}
            except _ERRORS:
                providers[provider] = {"ready": False}
        names = {}
        for row in agents:
            names.setdefault(row["projectName"].casefold(), set()).add(row["projectId"])
        for row in agents:
            if len(names[row["projectName"].casefold()]) > 1:
                row["projectName"] += " · " + row["projectId"][:6]
        agents.sort(key=lambda a: (a["projectName"].casefold(), a["provider"], a["group"], a["id"]))
        return {"project": "Bu bilgisayar", "hub": providers, "agents": agents, "events": [], "claims": [], "edits": []}
