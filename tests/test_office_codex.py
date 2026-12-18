import argparse
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from agentbase import office
from agentbase.fs import AgentBaseError
from agentbase.office_codex import CodexTree

MAIN = "private-parent"
STAMP = 1_800_000_000


def event(kind, second=0):
    return (json.dumps({"timestamp": f"2027-01-15T08:00:{second:02d}.100Z", "ordinal": 1, "type": "event_msg",
                        "payload": {"type": kind, "message": "private-text"}}, separators=(",", ":")) + "\n").encode()


class NativeObserverTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / "repo"
        self.root.mkdir()
        (self.home / "sessions").mkdir()
        self.db = self.home / "state_5.sqlite"
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""
                CREATE TABLE threads(id TEXT PRIMARY KEY, rollout_path TEXT, cwd TEXT, agent_path TEXT, archived INT, updated_at INT);
                CREATE TABLE thread_spawn_edges(parent_thread_id TEXT,child_thread_id TEXT);
            """)
        self.enterContext(patch.dict(os.environ, CODEX_HOME=str(self.home), CODEX_THREAD_ID=MAIN))
        self.enterContext(patch("agentbase.office_codex.time.time", return_value=STAMP + 60))
        self.main = self.thread(MAIN, parent=None)

    def thread(self, name, *, parent=MAIN, root=None, external=False, archived=0):
        tid = name if name == MAIN else "private-id-" + name
        path = (self.home if external else self.home / "sessions") / f"rollout-{tid}.jsonl"
        path.write_bytes(event("task_started"))
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("INSERT INTO threads VALUES (?,?,?,?,?,?)",
                       (tid, str(path), str(root or self.root), "/root/" + name, archived, STAMP))
            if parent:
                db.execute("INSERT INTO thread_spawn_edges VALUES (?,?)", (parent, tid))
        return path

    def read(self):
        return CodexTree(self.root).snapshot()

    def test_combined_view_preserves_other_projects_without_double_counting_or_exposing_unrelated_signals(self):
        self.thread("tester")
        self.thread("second", parent=None, root=self.home)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("ALTER TABLE threads ADD COLUMN source TEXT DEFAULT 'cli'")
        with patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(self.home / "empty")):
            args = argparse.Namespace(action="signal", this_thread=True, id="chief", role="Orchestrator",
                                      task="Current work", file="src/active.py", state="working", provider="codex")
            office.run(args, self.root)
            office.record(self.root, {"provider":"codex", "id":"other", "state":"working",
                                      "role":"unrelated", "task":"private-elsewhere", "file":"secret.py"})
            view = office.snapshot(self.root, office.CombinedOffice(self.root))
        self.assertEqual(len(view["agents"]), 3)
        self.assertEqual(sum(a.get("current", False) for a in view["agents"]), 2)
        self.assertEqual(view["agents"][0]["task"], "Current work")
        self.assertEqual([a["file"] for a in view["edits"]], ["src/active.py"])
        self.assertNotIn("private-", json.dumps(view))
        self.assertNotIn("secret.py", json.dumps(view))

    def test_only_this_project_and_descendants_including_an_unregistered_nested_role(self):
        self.thread("tester")
        self.thread("nested", parent="private-id-tester")
        self.thread("elsewhere", root=self.home)
        self.thread("indirect", parent="private-id-elsewhere")
        self.thread("unrelated", parent=None)
        result = self.read()
        self.assertTrue(result["ready"])
        self.assertEqual({a["role"] for a in result["agents"]}, {"Orchestrator", "tester", "nested"})
        self.assertNotIn("private-", json.dumps(result))
        self.assertNotIn(str(self.home), json.dumps(result))
        self.assertNotIn("native", office.snapshot(self.root))
        self.assertFalse((self.root / office.LOG).exists())

    def test_thread_mode_filters_manual_edits_hooks_and_project_plan_on_server(self):
        office.record(self.root, {"provider": "codex", "id": "outside", "role": "Tester", "task": "unrelated",
                                   "file": "unrelated.js", "state": "working"})
        office.receive(self.root, "claude", {"hook_event_name": "SubagentStart", "session_id": "other", "agent_id": "a"})
        (self.root / office.PLAN).write_text("must not read this plan")
        state = office.snapshot(self.root, CodexTree(self.root))
        for field in ("events", "agents", "edits", "claims"):
            self.assertEqual(state[field], [])
        self.assertNotIn("unrelated", json.dumps(state))
        self.assertTrue(state["native"]["ready"])

    def test_latest_turn_first_even_when_resumed_in_same_second(self):
        self.main.write_bytes(event("task_complete") + event("task_started"))
        result = self.read()
        self.assertEqual([item["state"] for item in result["events"]], ["working", "done"])

    def test_skill_and_counter_outlive_newer_tool_but_never_leak_into_history_or_resumed_turn(self):
        def append(second, kind, payload):
            row = {"timestamp": f"2027-01-15T08:00:{second:02d}.100Z", "ordinal": second, "type": kind, "payload": payload}
            with self.main.open("ab") as stream:
                stream.write((json.dumps(row, separators=(",", ":")) + "\n").encode())

        append(1, "response_item", {"type": "function_call", "name": "exec_command",
                                    "arguments": json.dumps({"cmd": "cat ~/.agents/skills/agentbase-office/SKILL.md"})})
        self.assertEqual(self.read()["agents"][0]["activity"], "terminal")
        append(2, "token_usage_record", {"thread_id": MAIN, "thread_token_usage": {"total_tokens": 219}})
        append(40, "response_item", {"type": "function_call", "name": "apply_patch", "arguments": "private-text"})
        snapshot = self.read()
        agent, = snapshot["agents"]
        self.assertEqual(agent["activityAt"], STAMP+40)
        self.assertEqual(agent["skills"], [{"name": "agentbase-office", "source": "read", "at": STAMP+1}])
        self.assertEqual(agent["usage"], {"totalTokens": 219, "partial": False})
        self.assertNotIn("private-", json.dumps(snapshot))
        self.assertNotIn("skills", snapshot["events"][0])
        with patch("agentbase.office_codex.time.time", return_value=STAMP+301):
            agent, = self.read()["agents"]
            self.assertFalse(agent["stale"])
            self.assertNotIn("skills", agent)
        append(41, "event_msg", {"type": "task_complete"})
        self.assertNotIn("skills", self.read()["agents"][0])
        append(42, "event_msg", {"type": "task_started"})
        agent, = self.read()["agents"]
        self.assertNotIn("skills", agent)
        self.assertEqual(agent["usage"]["totalTokens"], 219)

    def test_tracking_through_large_append_split_completion_and_replacement(self):
        def lead():
            return self.read()["agents"][0]["state"]

        self.assertEqual(lead(), "working")
        complete = event("task_complete", 8)
        with self.main.open("ab") as stream:
            stream.write(b"padding" + b"x" * (9*1024*1024) + b"\n" + event("progress", 7) + complete[:-6])
        self.assertEqual(lead(), "working")
        with self.main.open("ab") as stream:
            stream.write(complete[-6:])
        self.assertEqual(lead(), "idle")
        with self.main.open("ab") as stream:
            stream.write(event("task_started", 10))
        self.assertEqual(lead(), "working")
        self.main.write_bytes(event("turn_aborted", 11))
        self.assertEqual(lead(), "stopped")
        self.main.write_bytes(event("progress", 12) * 4)
        self.assertEqual(lead(), "unknown")

    def test_larger_rewrite_with_same_edges_does_not_reuse_an_open_turn(self):
        padding = event("other") * 20
        self.main.write_bytes(padding + event("task_started") + padding)
        self.assertEqual(self.read()["agents"][0]["state"], "working")
        self.main.write_bytes(padding + event("turn_aborted") + padding + event("progress", 7))
        self.assertEqual(self.read()["agents"][0]["state"], "stopped")

    def test_cross_block_marker_and_small_append_do_not_rescan_history(self):
        from agentbase import office_codex

        self.main.write_bytes(event("task_started") + event("progress", 1) * 500)
        with patch.object(office_codex, "_BLOCK", 61):
            self.assertEqual(self.read()["agents"][0]["state"], "working")
        with self.main.open("ab") as stream:
            stream.write(event("task_complete", 3))
        with patch.object(office_codex, "_read_at", wraps=office_codex._read_at) as reads:
            self.assertEqual(self.read()["agents"][0]["state"], "idle")
            self.assertLess(sum(call.args[2] for call in reads.call_args_list), 8192)
            reads.reset_mock()
            self.assertEqual(self.read()["agents"][0]["state"], "idle")
            reads.assert_not_called()

    def test_realistic_sequence_grows_to_ten_shrinks_and_resumes_without_duplicates(self):
        observer = CodexTree(self.root)
        with patch("agentbase.office_codex.time.monotonic", side_effect=range(10)):
            self.assertEqual(len(observer.snapshot()["agents"]), 1)
            paths = [self.thread(f"extra{i}") for i in range(9)]
            start = observer.snapshot()["agents"]
            self.assertEqual(len(start), 10)
            self.assertTrue(all(a["state"] == "working" and not a["stale"] for a in start))
            for path in paths[:6]:
                with path.open("ab") as stream:
                    stream.write(event("task_complete", 12))
            self.assertEqual(sum(a["state"] == "working" for a in observer.snapshot()["agents"]), 4)
            with paths[0].open("ab") as stream:
                stream.write(event("task_started", 17))
            new = observer.snapshot()["agents"]
            self.assertEqual(sum(a["state"] == "working" for a in new), 5)
            self.assertEqual({a["id"] for a in start}, {a["id"] for a in new})

    def test_idle_root_stops_partial_records_and_unknown_sources(self):
        self.main.write_bytes(event("task_complete"))
        self.thread("archived", archived=1)
        self.thread("out", external=True)
        self.thread("cut").write_bytes(event("task_started") + event("task_complete", 1)[:-5])
        self.thread("aborted").write_bytes(event("turn_aborted"))
        self.thread("unsupported").write_bytes(event("other"))
        agents = self.read()["agents"]
        self.assertEqual({a["role"]: a["state"] for a in agents},
                         {"Orchestrator": "idle", "archived": "stopped", "out": "unknown",
                          "cut": "working", "aborted": "stopped", "unsupported": "unknown"})

    def test_activity_expires_and_unrelated_event_content_cannot_forge_a_turn(self):
        self.main.write_bytes(event("task_started") + event("task_complete", 2).replace(b'"event_msg"', b'"other"'))
        with patch("agentbase.office_codex.time.time", return_value=STAMP + 301):
            self.assertFalse(self.read()["agents"][0]["stale"])
        with patch("agentbase.office_codex.time.time", return_value=STAMP + 302):
            agent, = self.read()["agents"]
            self.assertTrue(agent["stale"])
            self.assertEqual(agent["state"], "working")

    def test_no_thread_wrong_root_and_missing_schema_do_not_expose_other_projects(self):
        with patch.dict(os.environ, CODEX_THREAD_ID=""):
            with self.assertRaises(AgentBaseError):
                CodexTree(self.root)
        self.assertFalse(CodexTree(self.home).snapshot()["ready"])
        with patch.dict(os.environ, CODEX_HOME=str(self.root)):
            self.assertFalse(self.read()["ready"])
            self.assertFalse((self.root / self.db.name).exists())

    def test_explicit_label_only_links_to_calling_thread_and_keeps_raw_id_private(self):
        args = argparse.Namespace(action="signal", this_thread=True, id="chief", role="Orchestrator",
                                  task="Manual label", file=None, state="done", provider="codex")
        office.run(args, self.root)
        state = office.snapshot(self.root, CodexTree(self.root))
        self.assertEqual(state["native"]["agents"][0]["id"], state["agents"][0]["thread"])
        self.assertEqual(state["native"]["agents"][0]["state"], "working")
        self.assertNotIn(MAIN, (self.root / office.LOG).read_text())
        args.provider = "claude"
        with self.assertRaises(AgentBaseError):
            office.run(args, self.root)

    def test_provider_hooks_can_be_filtered_by_session_without_exposing_ids(self):
        for session, agent in (("one", "a"), ("one", "b"), ("two", "b")):
            office.receive(self.root, "claude", {"hook_event_name": "SubagentStart",
                           "session_id": "private-" + session, "agent_id": "private-" + agent})
        first, second, third = office.snapshot(self.root)["agents"]
        self.assertEqual(first["group"], second["group"])
        self.assertNotEqual(second["group"], third["group"])
        self.assertNotIn("private-", (self.root / office.LOG).read_text())
