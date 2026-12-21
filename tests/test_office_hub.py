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

    def _turn(self, name, turn):
        path = self.codex / f"sessions/rollout-{name}.jsonl"
        with path.open("ab") as stream:
            stream.write(line({"timestamp": stamp(NOW), "type": "event_msg",
                               "payload": {"type": "task_started", "turn_id": turn}}))

    def _execution(self, name, turn, script, *, thread=None, **overrides):
        item = {"type": "CommandExecution", "command": [r"C:\Tools\pwsh.exe", "-Command", script],
                "status": "completed", "exit_code": 0, "aggregated_output": "secret-output",
                "parsed_cmd": [{"type": "unknown", "cmd": "secret"}], **overrides}
        return line({"timestamp": stamp(NOW), "ordinal": 2, "type": "event_msg", "payload": {
            "type": "item_completed", "thread_id": thread or name, "turn_id": turn, "item": item}})

    def test_desktop_completed_reads_are_automatic_and_agent_local(self):
        self.add_codex("Atlas", "main")
        self.add_codex("Atlas", "helper", parent="main")
        self._turn("main", "secret-main")
        self._turn("helper", "secret-helper")
        path = self.codex / "sessions/rollout-main.jsonl"
        name = "agentbase-explain-project"
        command = f"Get-Content -LiteralPath '{Path.home().as_posix()}/.agents/skills/{name}/SKILL.md' -Raw"
        event = self._execution("main", "secret-main", command)
        with path.open("ab") as stream:
            stream.write(event[:-5])
        self.assertTrue(all("skills" not in row for row in self.read()["agents"]))
        with path.open("ab") as stream:
            stream.write(event[-5:] + event)
        other = self.codex / "sessions/rollout-helper.jsonl"
        with other.open("ab") as stream:
            stream.write(self._execution("helper", "secret-helper",
                                         r'Get-Content -Raw -LiteralPath "$HOME\.agents\skills\hallmark\SKILL.md"'))
        agents = {a["primary"]: a for a in self.read()["agents"]}
        self.assertEqual(agents[True].get("skills"), [{"name": name, "source": "loaded", "at": NOW}])
        self.assertEqual(agents[False].get("skills"), [{"name": "hallmark", "source": "loaded", "at": NOW}])
        self.assertNotIn("secret", json.dumps(agents))
        self.assertNotIn("SKILL.md", json.dumps(agents))
        with path.open("ab") as stream:
            stream.write(self._execution("main", "secret-main",
                                         'Get-Content -Encoding UTF8 "$HOME/.agents/skills/animate/SKILL.md",'
                                         ' "$HOME/.agents/skills/agentbase-office/SKILL.md"'))
        agent = next(a for a in self.read()["agents"] if a["primary"])
        self.assertEqual({s["name"] for s in agent["skills"]}, {name, "animate", "agentbase-office"})
        self._turn("main", "new-turn")
        with path.open("ab") as stream:
            stream.write(event)
        agent = next(a for a in self.read()["agents"] if a["primary"])
        self.assertNotIn("skills", agent)
        # A late old completion cannot mask a valid read on a cold scan either.
        with path.open("ab") as stream:
            stream.write(self._execution("main", "new-turn", command.replace(name, "animate")))
            stream.write(event)
        from agentbase.office_codex import _cursor
        _cursor.cache_clear()
        agent = next(a for a in self.read()["agents"] if a["primary"])
        self.assertEqual([s["name"] for s in agent["skills"]], ["animate"])

    def test_completed_reads_ignore_untrusted_failed_and_unrelated_events(self):
        self.add_codex("Atlas", "main")
        self._turn("main", "t")
        path = self.codex / "sessions/rollout-main.jsonl"
        cmd = 'Get-Content -Raw "$HOME/.agents/skills/hallmark/SKILL.md"'
        with path.open("ab") as stream:
            for changes in ({"exit_code": 1}, {"exit_code": False}, {"status": "failed"},
                            {"thread": "helper"}, {"type": "AgentMessage"},
                            {"command": ["other.exe", "-Command", cmd]},
                            {"command": ["pwsh", "-Command", cmd, "extra"]},
                            {"command": [None]}, {"command": None},
                            {"parsed_cmd": [{"type": "read", "path": cmd}], "command": ["echo", cmd]}):
                stream.write(self._execution("main", "t", cmd, **changes))
            for text in ("echo " + cmd, "echo example", cmd + " | more", cmd + ";exit 0",
                         cmd.replace("hallmark", "not-in-catalog"), cmd.replace("$HOME", "../unknown"),
                         cmd.replace('"', "'"), cmd.replace("hallmark", "../hallmark")):
                stream.write(self._execution("main", "t", text, aggregated_output=cmd))
        self.assertNotIn("skills", self.read()["agents"][0])
        with path.open("ab") as stream:
            stream.write(self._execution("main", "t", "", command=["/bin/bash", "-lc", 'cat -- ~/.agents/skills/hallmark/SKILL.md']))
        self.assertEqual(self.read()["agents"][0].get("skills"), [{"name": "hallmark", "source": "loaded", "at": NOW}])

    def test_codex_skill_evidence_and_usage_follow_each_worker_across_appends(self):
        self.add_codex("Atlas", "lead", at=NOW-1)
        self.add_codex("Atlas", "worker", parent="lead")

        def append(tid, envelope, kind, **payload):
            with (self.codex / f"sessions/rollout-{tid}.jsonl").open("ab") as stream:
                stream.write(line({"timestamp": stamp(NOW), "type": envelope, "payload": {"type": kind, **payload}}))

        append("lead", "event_msg", "skill_invoked", skill="agentbase-office", extra="secret-path")
        append("worker", "response_item", "function_call", name="read_file",
               arguments=json.dumps({"path": ".agents/skills/hallmark/SKILL.md"}))
        total = {"total_token_usage": {"input_tokens": 7, "cached_input_tokens": 4, "output_tokens": 4, "total_tokens": 11}}
        for _ in range(2):
            append("lead", "event_msg", "token_count", info=total)
        agents = {a["primary"]: a for a in self.read()["agents"]}
        self.assertEqual(agents[True].get("skills"), [{"at": NOW, "name": "agentbase-office", "source": "invoked"}])
        self.assertEqual(agents[False].get("skills"), [{"at": NOW, "name": "hallmark", "source": "read"}])
        self.assertEqual(agents[True]["usage"], {"totalTokens": 11, "partial": False})
        self.assertNotIn("usage", agents[False])
        self.assertNotIn("secret-", json.dumps(agents))
        append("lead", "response_item", "function_call", name="apply_patch", arguments="secret-content")
        lead = next(a for a in self.read()["agents"] if a["primary"])
        self.assertEqual(lead["skills"], agents[True]["skills"])
        self.assertEqual(lead["activity"], "edit")
        with patch("agentbase.office_hub.time.time", return_value=NOW+300):
            self.assertTrue(all("skills" not in a for a in self.read()["agents"]))
        append("lead", "event_msg", "task_complete")
        append("lead", "event_msg", "task_started")
        lead = next(a for a in self.read()["agents"] if a["primary"])
        self.assertNotIn("skills", lead)
        self.assertEqual(lead["usage"], agents[True]["usage"])

    def test_latest_thread_counter_wins_over_turn_counters_and_invalid_reports(self):
        self.add_codex("Atlas", "lead")
        path = self.codex / "sessions/rollout-lead.jsonl"

        def report(total, thread="lead", cost=None):
            return line({"timestamp": stamp(NOW), "ordinal": 2, "type": "token_usage_record", "payload": {
                "thread_id": thread, "response_id": "secret-id", "usage": {"total_tokens": 7, "cost_usd": 99},
                "turn_token_usage": {"total_tokens": 11},
                "thread_token_usage": {"total_tokens": total, "cost_usd": cost, "cached_input_tokens": 10}}})

        with path.open("ab") as stream:
            stream.write(line({"timestamp": stamp(NOW), "type": "event_msg", "payload": {
                "type": "token_count", "info": {"total_token_usage": {"total_tokens": 15}}}}))
            stream.write(report(50, cost=0.02) * 2 + report(999, "foreign"))
            for bad in (True, -1, 1.5, 10**30, "55", {}, None):
                stream.write(report(bad))
            stream.write(report(88, cost=float("nan"))[:-2])
        agent, = self.read()["agents"]
        self.assertEqual(agent["usage"], {"totalTokens": 50, "costUsd": 0.02, "partial": False})
        self.assertNotIn("secret-", json.dumps(agent))
        with path.open("ab") as stream:
            stream.write(b"}\n")
        agent, = self.read()["agents"]
        self.assertEqual(agent["usage"], {"totalTokens": 88, "partial": False})

    def test_only_exact_skill_reads_qualify_and_same_name_keeps_latest_observation(self):
        self.add_codex("Atlas", "lead")
        path = self.codex / "sessions/rollout-lead.jsonl"

        def call(cmd, namespace="functions"):
            return line({"timestamp": stamp(NOW), "type": "response_item", "payload": {
                "type": "function_call", "name": "exec_command", "namespace": namespace,
                "arguments": json.dumps({"cmd": cmd, "secret": "agentbase-verify-security"})}})

        cmd = 'Get-Content -LiteralPath "$HOME\\.agents\\skills\\hallmark\\SKILL.md"'
        with path.open("ab") as stream:
            for bad in ("echo " + cmd, cmd+"; more", cmd+" | more", cmd.replace("hallmark", "secret-thing"),
                        cmd.replace("$HOME", "../unrelated"), cmd.replace("hallmark", "../hallmark")):
                stream.write(call(bad))
            stream.write(call(cmd, "other"))
            stream.write(line({"timestamp": stamp(NOW), "type": "response_item", "payload": {
                "type": "message", "content": "$hallmark", "name": "Skill"}}))
        self.assertNotIn("skills", self.read()["agents"][0])
        with path.open("ab") as stream:
            stream.write(call(cmd) * 2)
        skill, = self.read()["agents"][0]["skills"]
        self.assertEqual(skill, {"name": "hallmark", "source": "read", "at": NOW})
        with path.open("ab") as stream:
            stream.write(line({"timestamp": stamp(NOW), "type": "event_msg", "payload": {
                "type": "skill_invoked", "skill": {"name": "hallmark"}}}))
        self.assertEqual(self.read()["agents"][0]["skills"], [skill | {"source": "invoked"}])

    def test_claude_skill_calls_and_deduplicated_usage_are_agent_local(self):
        for child in (False, True):
            path = self.add_claude("Atlas", "private-chat", child=child)
            base = {"sessionId": "private-chat", "timestamp": stamp(NOW), "cwd": str(self.home / "Atlas")}
            tool = {"type": "tool_use", "name": "Skill", "input": {"skill": "hallmark", "args": "secret-prompt"}}
            if child:
                tool = {"type": "tool_use", "name": "Read",
                        "input": {"file_path": ".claude/skills/agentbase-verify-security/SKILL.md"}}
            msg = {"id": "private-1", "stop_reason": "tool_use", "content": [tool],
                   "usage": {"input_tokens": 3, "output_tokens": 2, "cache_read_input_tokens": 4,
                             "cache_creation_input_tokens": 1, "cache_creation": {"ephemeral_5m_input_tokens": 1}}}
            row = base | {"type": "assistant", "message": msg, "costUSD": 0.01}
            tool_result = base | {"type": "user", "message": {"content": [{"type": "tool_result", "content": "secret"}]}}
            second = row | {"message": msg | {"id": "private-2", "content": [{"type": "text", "text": "secret"}]}}
            path.write_bytes(line(row) * 2 + (b"" if child else line(tool_result) + line(second)))
            os.utime(path, (NOW, NOW))
        by_primary = {a["primary"]: a for a in self.read()["agents"]}
        self.assertEqual(by_primary[True].get("skills"), [{"at": NOW, "name": "hallmark", "source": "invoked"}])
        self.assertEqual(by_primary[False].get("skills"), [{"at": NOW, "name": "agentbase-verify-security", "source": "read"}])
        self.assertEqual(by_primary[True]["usage"], {"totalTokens": 20, "costUsd": 0.02, "partial": False})
        self.assertEqual(by_primary[False]["usage"], {"totalTokens": 10, "costUsd": 0.01, "partial": False})
        self.assertNotIn("secret", json.dumps(by_primary))
        self.assertNotIn("private-", json.dumps(by_primary))
        with path.open("ab") as stream:
            stream.write(line(base | {"type": "user", "message": {"content": "new turn"}}))
        os.utime(path, (NOW, NOW))
        child = next(a for a in self.read()["agents"] if not a["primary"])
        self.assertNotIn("skills", child)
        self.assertEqual(child["usage"], by_primary[False]["usage"])

    def test_claude_truncation_untrusted_tools_and_missing_usage_are_not_silent(self):
        path = self.add_claude("Atlas", "chat")
        base = {"sessionId": "chat", "timestamp": stamp(NOW), "cwd": str(self.home / "Atlas"), "type": "assistant"}
        msg = {"id": "private", "usage": {"input_tokens": 5, "output_tokens": 3}, "content": [
            {"type": "text", "text": "Skill: hallmark"},
            {"type": "tool_use", "name": "Skill", "input": {"skill": "hallmark secret-arg"}},
            {"type": "tool_use", "name": "plugin/Skill", "input": {"skill": "hallmark"}},
            {"type": "tool_use", "name": "Skill", "input": {"skill": ["secret-token"]}}]}
        row = base | {"message": msg}
        path.write_bytes(b"x" * (513*1024) + b"\n" + line(row))
        os.utime(path, (NOW, NOW))
        agent, = self.read()["agents"]
        self.assertEqual(agent["usage"], {"totalTokens": 8, "partial": True})
        self.assertNotIn("skills", agent)
        self.assertNotIn("secret", json.dumps(agent))
        corrupt = base | {"message": msg | {"id": "other", "usage": {"input_tokens": False, "output_tokens": 7}}}
        path.write_bytes(line(corrupt) + line(row))
        os.utime(path, (NOW, NOW))
        self.assertEqual(self.read()["agents"][0]["usage"], agent["usage"])
        path.write_bytes(line(corrupt))
        os.utime(path, (NOW, NOW))
        self.assertNotIn("usage", self.read()["agents"][0])

    def test_conflicting_worker_metadata_or_bad_timestamps_do_not_forge_signals(self):
        self.add_codex("Atlas", "lead")
        with (self.codex / "sessions/rollout-lead.jsonl").open("ab") as stream:
            for tid, at in (("foreign", stamp(NOW)), ("lead", "2027-15-90T21:15:00Z")):
                stream.write(line({"type": "irrelevant"}))
                stream.write(line({"timestamp": at, "type": "event_msg",
                                   "payload": {"type": "skill_invoked", "thread_id": tid, "name": "hallmark"}}))
        for child in (False, True):
            path = self.add_claude("Atlas", "chat", child=child)
            row = {"sessionId": "chat", "timestamp": stamp(NOW), "cwd": str(self.home/"Atlas"),
                   "type": "assistant", "isSidechain": True, "agentId": "foreign",
                   "message": {"id": "other", "usage": {"total_tokens": 25}, "content": [
                       {"type": "tool_use", "name": "Skill", "input": {"skill": "hallmark"}}]}}
            with path.open("ab") as stream:
                stream.write(line(row))
            os.utime(path, (NOW, NOW))
        agents = self.read()["agents"]
        self.assertEqual(len(agents), 3)
        for agent in agents:
            self.assertEqual(agent["state"], "working")
            self.assertNotIn("usage", agent)
            self.assertNotIn("skills", agent)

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

    def test_claude_user_interrupt_marker_stops_the_turn_without_keeping_text(self):
        file = self.add_claude("Atlas", "chat")
        base = {"sessionId": "chat", "timestamp": stamp(NOW), "cwd": str(self.home / "Atlas")}
        file.write_bytes(line(base | {"type": "user", "message": {"content": "start"}}))
        os.utime(file, (NOW, NOW))
        self.assertEqual(self.read()["agents"][0]["state"], "working")
        for content in ([{"type": "text", "text": "[Request interrupted by user]"}],
                        [{"type": "text", "text": "[Request interrupted by user for tool use]"}],
                        "[Request interrupted by user]"):
            with file.open("ab") as stream:
                stream.write(line(base | {"type": "user", "message": {"content": content}}))
            os.utime(file, (NOW, NOW))
            agent, = self.read()["agents"]
            self.assertEqual(agent["state"], "stopped")
            self.assertNotIn("interrupted", json.dumps(agent))
            # Yeni kullanıcı mesajı turu yeniden başlatır.
            with file.open("ab") as stream:
                stream.write(line(base | {"type": "user", "message": {"content": "again"}}))
            os.utime(file, (NOW, NOW))
            self.assertEqual(self.read()["agents"][0]["state"], "working")

    def test_claude_subagent_type_is_shown_and_task_title_needs_session_names(self):
        self.add_claude("Atlas", "chat")
        child = self.add_claude("Atlas", "chat", child=True)
        meta = child.with_suffix(".meta.json")
        meta.write_text(json.dumps({"agentType": "agentbase-qa-test-engineer", "description": "Kapsam testi yaz"}),
                        encoding="utf-8")
        def worker(hub):
            return next(a for a in snapshot(self.home, hub)["agents"] if not a["primary"])
        plain = worker(OfficeHub())
        self.assertEqual(plain["role"], "agentbase-qa-test-engineer")
        self.assertNotIn("task", plain)
        self.assertEqual(worker(OfficeHub(session_names=True))["task"], "Kapsam testi yaz")
        # Kimlik biçimine uymayan tür ve gizli görünen başlık gösterilmez.
        meta.write_text(json.dumps({"agentType": "../x y", "description": "token=abc123"}), encoding="utf-8")
        bad = worker(OfficeHub(session_names=True))
        self.assertEqual(bad["role"], "Subagent")
        self.assertNotIn("task", bad)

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

    def test_brief_read_failure_keeps_agents_and_a_lasting_one_does_not(self):
        self.add_codex("Atlas", "lead")
        hub = OfficeHub()
        with patch("agentbase.office_hub.time.monotonic", return_value=100.0):
            self.assertEqual(len(hub.snapshot()["agents"]), 1)
        locked = patch("agentbase.office_hub.sqlite3.connect", side_effect=sqlite3.OperationalError("database is locked"))
        with locked, patch("agentbase.office_hub.time.monotonic", return_value=105.0):
            state = hub.snapshot()
        self.assertEqual(len(state["agents"]), 1)
        self.assertTrue(state["hub"]["codex"]["retrying"])
        with locked, patch("agentbase.office_hub.time.monotonic", return_value=130.0):
            state = hub.snapshot()
        self.assertEqual(state["agents"], [])
        self.assertFalse(state["hub"]["codex"]["ready"])

    def test_locked_claude_log_keeps_the_known_agent_only_if_it_was_read_before(self):
        self.add_claude("Atlas", "chat")
        hub, fresh = OfficeHub(), OfficeHub()
        with patch("agentbase.office_hub.time.monotonic", return_value=100.0):
            hub.snapshot()
        with patch("agentbase.office_hub._claude_tail", side_effect=PermissionError), \
                patch("agentbase.office_hub.time.monotonic", return_value=105.0):
            self.assertEqual(len(hub.snapshot()["agents"]), 1)
            self.assertEqual(fresh.snapshot()["agents"], [])

    def test_refused_claude_folder_keeps_the_agent_only_within_grace(self):
        self.add_claude("Atlas", "chat", child=True)
        hub = OfficeHub()
        with patch("agentbase.office_hub.time.monotonic", return_value=100.0):
            self.assertEqual(len(hub.snapshot()["agents"]), 1)
        real = Path.iterdir

        def refuse(path):
            if path.name == "subagents":
                raise PermissionError
            return real(path)

        with patch.object(Path, "iterdir", refuse):
            with patch("agentbase.office_hub.time.monotonic", return_value=105.0):
                self.assertEqual(len(hub.snapshot()["agents"]), 1)
            with patch("agentbase.office_hub.time.monotonic", return_value=130.0):
                self.assertEqual(hub.snapshot()["agents"], [])

    def test_subagent_handback_ends_the_worker_until_it_is_resumed(self):
        file = self.add_claude("Atlas", "chat", child=True)

        def append(kind, content):
            with file.open("ab") as stream:
                stream.write(line({"sessionId": "chat", "timestamp": stamp(NOW), "cwd": str(self.home / "Atlas"),
                                   "type": kind, "message": {"content": content, "stop_reason": "tool_use"}}))
            os.utime(file, (NOW, NOW))

        append("assistant", [{"type": "tool_use", "name": "SubagentHandback"}])
        append("user", [{"type": "tool_result"}])
        self.assertEqual(self.read()["agents"][0]["state"], "done")
        append("user", "one more question")
        self.assertEqual(self.read()["agents"][0]["state"], "working")

    def test_background_work_keeps_the_main_agent_at_its_desk_until_it_ends(self):
        file = self.add_claude("Atlas", "chat", reason="end_turn")

        def append(row, at=NOW):
            with file.open("ab") as stream:
                stream.write(line({"sessionId": "chat", "timestamp": stamp(at), **row}))
            os.utime(file, (NOW, NOW))

        note = "<task-notification><task-id>job1</task-id><status>completed</status></task-notification>"
        hub = OfficeHub()

        def fresh():
            hub.last_read = 0  # skip the one second response cache
            return snapshot(self.home, hub)["agents"][0]

        append({"type": "user", "toolUseResult": {"backgroundTaskId": "job1"}})
        agent = fresh()
        self.assertEqual((agent["state"], agent["activity"]), ("working", "background"))
        append({"type": "user", "message": {"content": note}})  # typed text is not a notification
        append({"type": "assistant", "message": {"content": "reply", "stop_reason": "end_turn"}})
        self.assertEqual(fresh()["activity"], "background")
        append({"type": "queue-operation", "operation": "enqueue", "content": note})
        self.assertEqual(fresh()["state"], "done")
        append({"type": "user", "toolUseResult": {"isAsync": True, "agentId": "old"}}, NOW - 3 * 3600)
        self.assertEqual(fresh()["state"], "done")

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
