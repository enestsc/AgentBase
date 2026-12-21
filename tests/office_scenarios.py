"""Disposable provider records for exercising the real OfficeHub readers."""

import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing, contextmanager, nullcontext
from datetime import UTC, datetime
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

_ROLES = ("Arayüz", "Sunucu", "Test", "Tasarım", "Veri", "Mimar", "Güvenlik", "Kalite", "Belge")
_MIXED = (
    ("Atlas", "codex", "map", "Harita görünümü", 3),
    ("Atlas", "codex", "route", "Rota hesabı", 1),
    ("Atlas", "claude", "search", "Arama filtreleri", 2),
    ("Pusula", "codex", "orders", "Sipariş akışı", 2),
    ("Pusula", "claude", "tracking", "Kargo takibi", 4),
)


def _stamp(at):
    return datetime.fromtimestamp(at, UTC).isoformat()


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows), encoding="utf-8")


def _team(count, history):
    yield "", "", count > 0
    for i in range(count - 1):
        batch, role = divmod(i, len(_ROLES))
        yield f"-{i}", _ROLES[role] + (f"-{batch + 1}" if batch else ""), True
    for i, role in enumerate(("Plan", "Kontrol")[:history]):
        yield f"-past-{i}", role, False


def _codex(db, home, cwd, session, title, suffix, role, working, at, *, long_turn=False):
    tid = session + suffix
    path = home / "sessions" / f"rollout-{tid}.jsonl"
    rows = [{"timestamp": _stamp(at - 10), "type": "event_msg", "payload": {"type": "task_started"}}]
    if working:
        rows[0]["payload"]["turn_id"] = "fixture-" + tid
        if long_turn:
            rows[0]["timestamp"] = _stamp(at - 900)
            rows.extend([{"timestamp": _stamp(at - 350), "type": "response_item",
                          "payload": {"type": "message", "content": "x" * (1024 * 1024)}}] * 13)
        tool = {"Arayüz": "apply_patch", "Sunucu": "read_file", "Mimar": "update_plan",
                "Tasarım": "view_image", "Güvenlik": "web_search"}.get(role, "exec_command")
        rows.append({"timestamp": _stamp(at - 2), "type": "token_usage_record",
                     "payload": {"thread_id": tid, "thread_token_usage": {"total_tokens": 2250 if suffix else 3750}}})
        if role == "Arayüz":
            rows.append({"timestamp": _stamp(at - 1), "type": "response_item",
                         "payload": {"type": "function_call", "name": "read_file",
                                     "arguments": '{"path":".agents/skills/hallmark/SKILL.md"}'}})
        if not suffix:
            rows.append({"timestamp": _stamp(at - 1), "ordinal": 3, "type": "event_msg", "payload": {
                "type": "item_completed", "thread_id": tid, "turn_id": "fixture-" + tid, "item": {
                    "type": "CommandExecution", "status": "completed", "exit_code": 0,
                    "command": ["pwsh.exe", "-Command",
                                'Get-Content -LiteralPath "$HOME/.agents/skills/agentbase-explain-project/SKILL.md" -Raw']}}})
        rows.append({"timestamp": _stamp(at), "type": "response_item",
                     "payload": {"type": "function_call", "name": tool}})
    else:
        rows.append({"timestamp": _stamp(at), "type": "event_msg", "payload": {"type": "task_complete"}})
    _write(path, rows)
    db.execute("INSERT INTO threads VALUES (?,?,?,?,?,0,?,?)",
               (tid, str(cwd), str(path), "/root/" + role if suffix else None, at,
                '{"subagent":"task"}' if suffix else "cli", None if suffix else title))
    if suffix:
        db.execute("INSERT INTO thread_spawn_edges VALUES (?,?)", (session, tid))


def _claude(home, cwd, session, title, suffix, working, at):
    folder = home / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(cwd))
    path = folder / session / "subagents" / f"agent{suffix}.jsonl" if suffix else folder / f"{session}.jsonl"
    rows = [] if suffix else [{"type": "custom-title", "sessionId": session, "customTitle": title}]
    tool = {"": "Edit", "-1": "Grep", "-2": "Bash"}.get(suffix, "Read")
    tools = [{"type": "tool_use", "name": tool}] if working else []
    if working:
        tools.insert(0, {"type": "tool_use", "name": "Skill",
                         "input": {"skill": "animate" if suffix else "agentbase-visual-review"}})
    rows.append({"type": "assistant", "sessionId": session, "timestamp": _stamp(at), "cwd": str(cwd),
                 "costUSD": 0.0175, "message": {"id": "msg-" + session + suffix, "content": tools,
                 "usage": {"input_tokens": 1250, "output_tokens": 250},
                 "stop_reason": "tool_use" if working else "end_turn"}})
    _write(path, rows)


@contextmanager
def scenarios(hub=None):
    """Yield load(0..120) for one Codex team or load a named multi-agent scenario.

    'handoff' leaves a child active after its main agent has finished.
    'pair' has two projects and 'mixed' has five teams across providers.
    Pass the serving OfficeHub to synchronize switches with its polling thread.
    Stop the server before leaving the context, which restores the environment.
    """
    with TemporaryDirectory(prefix="office-test-") as tmp, patch.dict(os.environ, CODEX_HOME=tmp, CLAUDE_CONFIG_DIR=tmp):
        root = Path(tmp).resolve()
        generations = count()

        def load(value):
            if value == "mixed":
                teams = _MIXED
            elif value in ("handoff", "long-turn"):
                teams = (("Atlas", "codex", "map", "Harita görünümü", 2),)
            elif value == "pair":
                teams = (("AtlasDemo", "codex", "map", "Harita görünümü", 1),
                         ("Pusula", "codex", "orders", "Sipariş akışı", 1))
            elif type(value) is int and 0 <= value <= 120:
                teams = (("Atlas", "codex", "map", "Harita görünümü", value),)
            else:
                raise ValueError("Expected 'pair', 'mixed', 'handoff', 'long-turn' or an integer from 0 to 120")

            # Publish only complete generations. Keep old files valid for in-flight readers.
            generation = root / str(next(generations))
            generation.mkdir()
            codex, claude = generation / "codex", generation / "claude"
            codex.mkdir()
            (claude / "projects").mkdir(parents=True)
            now = int(time.time())
            with closing(sqlite3.connect(codex / "state_5.sqlite")) as db, db:
                db.executescript("""
                    CREATE TABLE threads(id TEXT PRIMARY KEY, cwd TEXT, rollout_path TEXT, agent_path TEXT,
                        updated_at INT, archived INT, source TEXT, name TEXT);
                    CREATE TABLE thread_spawn_edges(parent_thread_id TEXT, child_thread_id TEXT);
                """)
                for offset, (project, provider, session, title, size) in enumerate(teams):
                    for suffix, role, working in _team(size, 1 if value == "mixed" else 2):
                        if value == "handoff" and not suffix:
                            working = False
                        at = now - offset - (0 if working else 60)
                        if provider == "codex":
                            _codex(db, codex, root / project, session, title, suffix, role, working, at,
                                   long_turn=value == "long-turn")
                        else:
                            _claude(claude, root / project, session, title, suffix, working, at)
            with hub.lock if hub is not None else nullcontext():
                os.environ.update(CODEX_HOME=str(codex), CLAUDE_CONFIG_DIR=str(claude))
                if hub is not None:
                    hub.last_read = float("-inf")

        yield load


def serve(updates=None):
    # The only control channel is the parent test's stdin pipe. No fixture routes.
    from agentbase.office import OfficeHub, server

    hub = OfficeHub(session_names=True)
    with scenarios(hub) as load, server(Path.cwd(), 0, hub, updates=updates) as http:
        load(0)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            print(f"http://127.0.0.1:{http.server_port}/", flush=True)
            for raw in sys.stdin:
                load(json.loads(raw))
                print("ready", flush=True)
        finally:
            http.shutdown()
            thread.join()


if __name__ == "__main__":
    if sys.argv[1:] == ["--updates"]:
        from test_updates import old_install

        from agentbase.install import install
        from agentbase.office_updates import UpdateActions
        from agentbase.updates import UpdateCenter

        with TemporaryDirectory() as home:
            center = UpdateCenter(Path(home))
            center.enable("a" * 40)
            assert center.apply(False)["ok"] and center.routing(True)["ok"]
            if refs := os.getenv("AGENTBASE_TEST_REFS"):
                from contextlib import redirect_stdout

                from scripts.stage_user import LAYOUT, PACKS, upstream

                with redirect_stdout(sys.stderr):
                    for folder, args in PACKS.items():
                        upstream(center.home, Path(refs) / folder, *args, base=LAYOUT.get(folder, "skills"))
            new = center.home / "Desktop/Deniz"
            new.mkdir(parents=True)
            install(new)
            with (new / "AGENTS.md").open("ab") as file:
                file.write("\nAlt ajan açma.\n".encode())
            for name in ("Atlas", "Pusula", "Atlas-arsiv"):
                path = center.home / name
                path.mkdir()
                old_install(path)
                center.register(path)
            (center.home / "Pusula/.agentbase/policy.md").write_bytes(b"custom")
            # Only the synthetic Atlas fixture has a Git history.
            example = center.home / "Atlas"
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
            env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
            for cmd in (["init", "-q"], ["commit", "--allow-empty", "-qm", "initial"]):
                subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-c", "user.name=Test",
                                "-c", "user.email=test@example.invalid", *cmd], check=True, env=env, cwd=example)
            (example / "permissions.py").write_bytes(b"# synthetic policy")
            serve(UpdateActions(center))
    else:
        serve()
