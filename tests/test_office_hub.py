import json
import os
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from agentbase.office import LOG, snapshot
from agentbase.office_hub import OfficeHub

NOW = 1_800_000_000


def stamp(at):
    return datetime.fromtimestamp(at, UTC).isoformat()


def line(data):
    return (json.dumps(data, separators=(",", ":")) + "\n").encode()


class AllProjectsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.codex = self.home / "codex"
        self.claude = self.home / "claude"
        (self.codex / "sessions").mkdir(parents=True)
        (self.claude / "projects").mkdir(parents=True)
        self.db = self.codex / "state_5.sqlite"
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""
                CREATE TABLE threads(id TEXT PRIMARY KEY,cwd TEXT,rollout_path TEXT,agent_path TEXT,
                    updated_at INT,archived INT,source TEXT);
                CREATE TABLE thread_spawn_edges(parent_thread_id TEXT,child_thread_id TEXT);
            """)
        self.enterContext(patch.dict(os.environ, CODEX_HOME=str(self.codex), CLAUDE_CONFIG_DIR=str(self.claude)))
        self.enterContext(patch("agentbase.office_hub.time.time", return_value=NOW))

    def add_codex(self, project, tid, *, parent=None, kind="task_started", at=NOW, source="cli"):
        file = self.codex / "sessions" / ("rollout-" + tid + ".jsonl")
        file.write_bytes(line({"timestamp": stamp(at), "type": "event_msg", "payload": {"type": kind, "text": "secret-prompt"}}))
        label = "/root/design" if parent else None
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("INSERT INTO threads VALUES (?,?,?,?,?,0,?)", (tid, str(self.home / project), str(file), label, at, source))
            if parent:
                db.execute("INSERT INTO thread_spawn_edges VALUES (?,?)", (parent, tid))

    def add_claude(self, project, session, *, child=False, at=NOW, reason="tool_use"):
        folder = self.claude / "projects" / "secret-directory"
        file = folder / session / "subagents" / "agent-secret-child.jsonl" if child else folder / (session + ".jsonl")
        file.parent.mkdir(parents=True, exist_ok=True)
        row = {"sessionId": session, "timestamp": stamp(at), "cwd": str(self.home / project), "type": "assistant",
               "message": {"content": "secret-reply", "stop_reason": reason}, "slug": "secret-title"}
        file.write_bytes(line(row))
        os.utime(file, (at, at))
        return file

    def read(self):
        return snapshot(self.home, OfficeHub())

    def test_cold_start_finds_lead_and_worker_beyond_eight_mib(self):
        self.add_codex("Atlas", "lead", at=NOW-700)
        self.add_codex("Atlas", "worker", parent="lead", at=NOW-600)
        for tid in ("lead", "worker"):
            with (self.codex / f"sessions/rollout-{tid}.jsonl").open("ab") as stream:
                for _ in range(14):
                    stream.write(line({"timestamp": stamp(NOW-400), "type": "response_item",
                                       "payload": {"type": "message", "content": "x"*(1024*1024)}}))
                stream.write(line({"timestamp": stamp(NOW-2), "type": "response_item", "payload": {
                    "type": "function_call", "name": "apply_patch", "arguments": "secret-argument"}}))
                stream.write(line({"timestamp": stamp(NOW), "type": "token_usage_record", "payload": {}}))
        rows = self.read()["agents"]
        self.assertEqual(len(rows), 2)
        self.assertEqual({(a["primary"], a["state"], a["stale"]) for a in rows},
                         {(True, "working", False), (False, "working", False)})
        self.assertEqual({a["activity"] for a in rows}, {"edit"})
        self.assertEqual({a["last"] for a in rows}, {NOW})
        self.assertEqual(len({a["group"] for a in rows}), 1)
        self.assertNotIn("secret-", json.dumps(rows))
        with patch("agentbase.office_hub.time.time", return_value=NOW + 300):
            self.assertTrue(all(a["stale"] and "activity" not in a for a in self.read()["agents"]))

    def test_long_history_cannot_revive_closed_or_invalid_turns(self):
        for i, kind in enumerate(("task_complete", "turn_aborted", "broken", "absent")):
            self.add_codex(f"P{i}", kind, at=NOW-800)
            path = self.codex / f"sessions/rollout-{kind}.jsonl"
            with path.open("wb" if kind == "absent" else "ab") as stream:
                if kind != "absent":
                    marker = line({"timestamp": stamp(NOW-600), "type": "event_msg",
                                   "payload": {"type": "task_complete" if kind == "broken" else kind}})
                    stream.write(marker[:-3]+b"\n" if kind == "broken" else marker)
                stream.write(b"x" * (9*1024*1024) + b"\n")
                stream.write(line({"timestamp": stamp(NOW), "type": "token_usage_record", "payload": {}}))
        rows = self.read()["agents"]
        self.assertEqual([a["state"] for a in rows], ["done", "stopped", "unknown", "unknown"])

    def test_last_action_is_per_worker_allowlisted_and_resets_on_next_turn(self):
        self.add_codex("Atlas", "lead")
        self.add_codex("Atlas", "worker", parent="lead")

        def append(tid, kind, **fields):
            path = self.codex / "sessions" / ("rollout-" + tid + ".jsonl")
            with path.open("ab") as stream:
                stream.write(line({"timestamp": stamp(NOW), "type": "response_item", "payload": {"type": kind, **fields}}))

        append("lead", "function_call", name="js", namespace="mcp__cua_repl", arguments="secret-text")
        append("worker", "custom_tool_call", id="secret-id", name="apply_patch", input="secret-path")
        append("worker", "function_call_output", output="secret-result")
        rows = self.read()["agents"]
        self.assertEqual({a["primary"]: a.get("activity") for a in rows}, {True: "browser", False: "edit"})
        self.assertTrue(all(a["activityAt"] == NOW for a in rows))
        self.assertNotIn("secret-", json.dumps(rows))
        append("lead", "function_call", name="secret-plugin", arguments="secret-arguments")
        append("worker", "function_call", name="js", namespace="secret-name")
        rows = self.read()["agents"]
        self.assertEqual({a.get("activity") for a in rows}, {"tool"})
        self.assertNotIn("secret-", json.dumps(rows))
        with (self.codex / "sessions/rollout-lead.jsonl").open("ab") as stream:
            for kind in ["task_complete", "task_started"]:
                stream.write(line({"timestamp": stamp(NOW), "type": "event_msg", "payload": {"type": kind}}))
        root = next(a for a in self.read()["agents"] if a["primary"])
        self.assertNotIn("activity", root)
        self.assertNotIn("activityAt", root)

    def test_claude_only_uses_the_current_tool_type_not_content(self):
        file = self.add_claude("Atlas", "secret-chat")
        with file.open("ab") as stream:
            row = {"sessionId": "secret-chat", "timestamp": stamp(NOW), "cwd": str(self.home / "Atlas"),
                   "type": "assistant", "message": {"stop_reason": "tool_use", "content": [
                       {"type": "text", "text": "secret-text"}, {"type": "tool_use", "name": "Read", "input": "secret-file"}]}}
            stream.write(line(row))
        os.utime(file, (NOW, NOW))
        agent, = self.read()["agents"]
        self.assertEqual(agent.get("activity"), "read")
        self.assertEqual(agent["activityAt"], NOW)
        self.assertNotIn("secret-", json.dumps(agent))
        with patch("agentbase.office_hub.time.time", return_value=NOW+300):
            stale, = self.read()["agents"]
            self.assertTrue(stale["stale"])
            self.assertNotIn("activity", stale)
            self.assertNotIn("activityAt", stale)
        with file.open("ab") as stream:
            row["message"]["stop_reason"] = "end_turn"
            stream.write(line(row))
        os.utime(file, (NOW, NOW))
        agent, = self.read()["agents"]
        self.assertNotIn("activity", agent)
        self.assertEqual(agent["state"], "done")

    def test_malformed_records_cannot_start_or_refresh_a_turn(self):
        self.add_codex("Atlas", "lead", at=NOW-500)
        path = self.codex / "sessions/rollout-lead.jsonl"
        with path.open("ab") as stream:
            stream.write(line({"timestamp": stamp(NOW), "type": "response_item", "payload": {"type": "message"}})[:-3]+b"\n")
        self.assertTrue(self.read()["agents"][0]["stale"])
        with path.open("ab") as stream:
            stream.write(line({"timestamp": stamp(NOW), "type": "event_msg", "payload": {"type": "task_started"}})[:-3]+b"\n")
        self.assertEqual(self.read()["agents"][0]["state"], "unknown")
        file = self.add_claude("Atlas", "chat", reason="end_turn")
        with file.open("ab") as stream:
            stream.write(line({"timestamp": stamp(NOW), "type": "assistant", "cwd": str(self.home/"Atlas"),
                               "sessionId": "chat", "message": {}}))
        os.utime(file, (NOW, NOW))
        self.assertEqual(next(a for a in self.read()["agents"] if a["provider"] == "claude")["state"], "done")

    def test_new_heartbeat_formats_refresh_only_an_existing_open_turn(self):
        for kind in ["task_started", "task_complete", "other"]:
            self.add_codex("Atlas", kind, kind=kind, at=NOW-500)
            with (self.codex / f"sessions/rollout-{kind}.jsonl").open("ab") as stream:
                stream.write(line({"timestamp": stamp(NOW), "type": "token_usage_record", "payload": {"hidden": 1}}))
        rows = self.read()["agents"]
        self.assertCountEqual([(a["state"], a["stale"]) for a in rows], [("working", False), ("done", False), ("unknown", False)])
        self.assertNotIn("hidden", json.dumps(rows))

    def test_stale_malformed_or_untrusted_tool_cannot_claim_an_edit(self):
        self.add_codex("Atlas", "lead", at=NOW-500)
        for at, fields, expect in [(NOW-400, {"name": "apply_patch"}, None),
                                   (NOW, {"name": "apply_patch", "namespace": "private-extension"}, "tool"),
                                   (NOW, {"name": ["apply_patch"]}, None)]:
            with (self.codex / "sessions/rollout-lead.jsonl").open("ab") as stream:
                stream.write(line({"timestamp": stamp(at), "type": "response_item",
                                   "payload": {"type": "function_call", **fields}}))
            agent, = self.read()["agents"]
            self.assertEqual(agent.get("activity"), expect)
            self.assertNotIn("private-extension", json.dumps(agent))

    def test_worktree_and_nested_cwd_stay_under_original_project(self):
        self.add_codex("Alpha", "root")
        self.add_codex("other/worktree", "child", parent="root")
        self.add_codex("third", "grandchild", parent="child")
        self.add_claude("Alpha/.workspace/task", "chat")
        self.add_claude("Alpha/.claude/worktrees/topic", "chat", child=True)
        rows = self.read()["agents"]
        self.assertEqual(len(rows), 5)
        self.assertEqual({a["projectName"] for a in rows}, {"Alpha"})
        self.assertEqual(len({a["group"] for a in rows}), 2)

    def test_claude_log_directory_recovers_root_after_tool_changes_directory(self):
        file = self.add_claude("Workspace/src/feature", "chat")
        folder = re.sub(r"[^a-zA-Z0-9]", "-", str(self.home / "Workspace"))
        file.parent.rename(file.parent.with_name(folder))
        self.assertEqual(self.read()["agents"][0]["projectName"], "Workspace")

    def test_codex_old_parent_preserves_identity_of_recent_worker(self):
        self.add_codex("Workspace", "root", at=NOW-90000)
        self.add_codex("Worker", "child", parent="root")
        rows = self.read()["agents"]
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["primary"])
        self.assertEqual(rows[0]["projectName"], "Workspace")

    def test_explicit_session_names_are_opt_in_and_inherited_without_prompts(self):
        self.add_codex("Alpha", "root")
        self.add_codex("Alpha", "child", parent="root")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("ALTER TABLE threads ADD COLUMN title TEXT DEFAULT 'secret-prompt'")
            db.execute("ALTER TABLE threads ADD COLUMN name TEXT")
            db.execute("UPDATE threads SET name='Arayüz tasarımı' WHERE id='root'")
        file = self.add_claude("Alpha", "chat")
        self.add_claude("Alpha", "chat", child=True)
        with file.open("ab") as stream:
            stream.write(line({"type": "custom-title", "sessionId": "chat", "customTitle": "Yeni ekran"}))
            stream.write(line({"type": "custom-title", "sessionId": "other", "customTitle": "hidden"}))
        os.utime(file, (NOW, NOW))
        self.assertTrue(all("sessionName" not in a for a in self.read()["agents"]))
        rows = OfficeHub(session_names=True).snapshot()["agents"]
        self.assertCountEqual([a["sessionName"] for a in rows], ["Arayüz tasarımı", "Yeni ekran"] * 2)
        self.assertNotIn("secret-", json.dumps(rows))

    def test_sensitive_title_and_legacy_schema_use_unnamed_fallback(self):
        self.add_codex("Alpha", "root")
        file = self.add_claude("Alpha", "chat")
        with file.open("ab") as stream:
            stream.write(line({"type": "custom-title", "sessionId": "chat", "customTitle": "token=secret-sample"}))
        os.utime(file, (NOW, NOW))
        rows = OfficeHub(session_names=True).snapshot()["agents"]
        self.assertEqual(len(rows), 2)
        self.assertFalse(any(a.get("sessionName") for a in rows))

    def test_two_projects_with_both_providers_and_children_keep_distinct_identities(self):
        for project in ("Alpha", "Beta"):
            tid = "secret-parent-" + project
            self.add_codex(project, tid)
            self.add_codex(project, "secret-worker-" + project, parent=tid)
            self.add_claude(project, tid)
            self.add_claude(project, tid, child=True)
        # This mode must ignore all project-local labels, claims and file names.
        path = self.home / LOG
        path.parent.mkdir()
        path.write_text("unreadable")
        state = self.read()
        self.assertNotIn("secret-", json.dumps(state))
        self.assertNotIn(self.home.name, json.dumps(state))
        rows = state["agents"]
        self.assertEqual(len({a["id"] for a in rows}), 8)
        self.assertEqual(len({a["group"] for a in rows}), 4)
        self.assertEqual(len({a["projectId"] for a in rows}), 2)
        for project in ("Alpha", "Beta"):
            for provider in ("codex", "claude"):
                group = [a for a in rows if a["projectName"] == project and a["provider"] == provider]
                self.assertEqual({a["primary"] for a in group}, {True, False})
                self.assertEqual(group[0]["group"], group[1]["group"])
                self.assertTrue(all(a["state"] == "working" and not a["stale"] for a in group))

    def test_matching_folder_names_are_disambiguated_without_parent_paths(self):
        self.add_claude("secret-root/Shared", "secret-one")
        self.add_codex("secret-other/Shared", "secret-two")
        state = self.read()
        self.assertEqual(len({r["projectName"] for r in state["agents"]}), 2)
        self.assertNotIn("secret-", json.dumps(state))

    def test_completed_stale_and_expired_records_and_background_jobs(self):
        self.add_codex("A", "old", at=NOW-86401)
        self.add_codex("A", "internal", source='{"subagent":{"other":"internal"}}')
        self.add_claude("B", "old", at=NOW-86401)
        self.add_codex("A", "stale", at=NOW-300)
        self.add_claude("A", "stale", at=NOW-300)
        self.add_codex("B", "done", kind="task_complete")
        self.add_claude("B", "done", reason="end_turn")
        state = self.read()
        self.assertCountEqual([(a["state"], a["stale"]) for a in state["agents"]],
                              [("working", True), ("done", False)] * 2)

    def test_live_claude_turn_end_partial_write_and_missing_codex(self):
        with patch.dict(os.environ, CODEX_HOME=str(self.home / "missing")):
            file = self.add_claude("Project", "secret-session")
            with file.open("ab") as stream:
                stream.write(b'{"secret-private":')
            os.utime(file, (NOW, NOW))
            hub = OfficeHub()
            with patch("agentbase.office_hub.time.monotonic", side_effect=range(10)):
                first = hub.snapshot()
                self.assertFalse(first["hub"]["codex"]["ready"])
                self.assertEqual(first["agents"][0]["state"], "working")
                self.add_claude("Project", "secret-session", reason="end_turn")
                self.assertEqual(hub.snapshot()["agents"][0]["state"], "done")
            self.assertFalse((self.home / "missing").exists())

    def test_missing_claude_never_prevents_codex_or_creates_files(self):
        self.add_codex("A", "secret-parent")
        with patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(self.home / "missing")):
            result = self.read()
            self.assertFalse(result["hub"]["claude"]["ready"])
            self.assertEqual(len(result["agents"]), 1)
            self.assertFalse((self.home / "missing").exists())
