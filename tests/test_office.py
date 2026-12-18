import argparse
import io
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection, HTTPMessage
from pathlib import Path
from unittest.mock import patch

from test_tasks import plan, task

from agentbase import office
from agentbase.catalog import asset
from agentbase.config import DEFAULT
from agentbase.fs import AgentBaseError, json_text, project_lock

SIGNAL = {"provider": "codex", "id": "worker-1", "state": "working", "role": "Güvenlik", "task": "İzin testi"}
HOOK = {"session_id": "private-session", "agent_id": "private-agent", "agent_type": "code-reviewer",
        "hook_event_name": "SubagentStart", "prompt": "private-prompt", "tool_input": {"arg": "private-tool"},
        "transcript_path": "private-path", "last_assistant_message": "private-output"}


class OfficeProject(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.log = self.root / office.LOG


class OfficeEventTests(OfficeProject):
    def hook(self, data):
        args = argparse.Namespace(action="hook", provider="claude")
        with patch("agentbase.office.sys.stdin", new=io.TextIOWrapper(io.BytesIO(data))):
            office.run(args, self.root)

    def test_hook_requires_project_opt_in_and_ignores_unknown_or_broken_input(self):
        valid = json_text(HOOK).encode()
        self.hook(valid)
        self.assertEqual(list(self.root.iterdir()), [])
        self.log.parent.mkdir()
        (self.log.parent / "config.json").write_text(json_text(DEFAULT), encoding="utf-8")
        for raw in (b"invalid", b"[]", b"\xff", valid + b" " * 1_000_001,
                    json_text(HOOK | {"hook_event_name": "Other"}).encode(),
                    json_text(HOOK | {"agent_id": None}).encode()):
            self.hook(raw)
            self.assertFalse(self.log.exists())
        self.hook(valid)
        self.assertEqual(office.history(self.root)[0]["source"], "hook")

    def test_hook_persists_only_sanitized_fields_and_merges_start_stop(self):
        payload = HOOK | {"agent_type": "private-role\nextra"}
        office.receive(self.root, "codex", payload)
        first, = office.snapshot(self.root)["agents"]
        self.assertEqual(first["role"], "Subagent")
        self.assertEqual(first["state"], "working")
        office.receive(self.root, "codex", payload | {"hook_event_name": "SubagentStop"})
        state = office.snapshot(self.root)
        last, = state["agents"]
        self.assertEqual(last["id"], first["id"])
        self.assertEqual(last["state"], "stopped")
        self.assertEqual([row["task"] for row in state["events"]], ["SubagentStop", "SubagentStart"])
        self.assertNotIn("private-", self.log.read_text(encoding="utf-8"))
        self.assertNotIn("private-", json_text(state))

    def test_agents_are_keyed_by_provider_source_and_session(self):
        office.receive(self.root, "codex", HOOK)
        same_id = office.history(self.root)[0]["id"]
        office.record(self.root, SIGNAL | {"id": same_id})
        office.record(self.root, SIGNAL | {"id": same_id, "provider": "claude"})
        office.receive(self.root, "codex", HOOK | {"session_id": "another"})
        office.receive(self.root, "claude", HOOK)
        agents = office.snapshot(self.root)["agents"]
        self.assertEqual(len(agents), 5)
        self.assertEqual(len({(row["provider"], row["source"], row["id"]) for row in agents}), 5)

    def test_catalog_and_more_than_two_rooms_do_not_inflate_live_session_count(self):
        self.assertEqual(office.snapshot(self.root)["agents"], [])
        for n in range(19):
            office.record(self.root, SIGNAL | {"id": f"worker-{n}", "provider": "codex" if n % 2 else "claude"})
        state = office.snapshot(self.root)
        self.assertEqual(len(state["roles"]), 19)
        self.assertEqual([a["id"] for a in state["agents"]], [f"worker-{n}" for n in range(19)])
        office.record(self.root, SIGNAL | {"state": "done"})
        updated = office.snapshot(self.root)["agents"]
        self.assertEqual(len(updated), 19)
        self.assertEqual(updated[1]["state"], "done")

    def test_quiet_worker_stays_in_roster_after_recent_history_rolls_over(self):
        self.log.parent.mkdir()
        events = [SIGNAL | {"at": 1, "id": "quiet"}] + [SIGNAL | {"at": n} for n in range(199)]
        self.log.write_text(json_text({"schema_version": 1, "events": events}), encoding="utf-8")
        office.record(self.root, SIGNAL | {"state": "done"})
        self.assertNotIn("quiet", [a["id"] for a in office.history(self.root)])
        state = office.snapshot(self.root)
        self.assertEqual(state["agents"][0]["id"], "quiet")
        self.assertTrue(state["agents"][0]["stale"])

    def test_post_tool_use_requires_opt_in_and_only_keeps_relative_file_name(self):
        edit = HOOK | {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_response": "private-output",
                       "tool_input": {"file_path": str(self.root / "src" / "thing.py"), "new_string": "private-new"}}
        office.receive(self.root, "claude", edit)
        self.assertFalse(self.log.exists())
        office.receive(self.root, "claude", HOOK)
        office.receive(self.root, "claude", edit, with_edits=True)
        state = office.snapshot(self.root)
        agent, = state["agents"]
        event, = state["edits"]
        self.assertEqual(event["id"], agent["id"])
        self.assertEqual(event["file"], "src/thing.py")
        self.assertEqual(agent["task"], "SubagentStart")
        raw = self.log.read_text(encoding="utf-8")
        self.assertNotIn("private-", raw)
        self.assertNotIn(self.root.name, raw)

    def test_patch_metadata_has_no_guessed_owner_or_body(self):
        patch_text = ("*** Begin Patch\n*** Update File: src/app.py\n@@\n+private-content\n"
                      "+*** Update File: ignored.py\n+foo\u2028*** Update File: private-text.py\n*** Add File: .env.json\n"
                      "*** Update File: ../outside.py\n*** Add File: ui/main.css\n*** End Patch")
        payload = {"hook_event_name": "PostToolUse", "tool_name": "apply_patch", "cwd": str(self.root),
                   "tool_input": {"command": patch_text}}
        office.receive(self.root, "codex", payload, with_edits=True)
        state = office.snapshot(self.root)
        self.assertEqual([e["file"] for e in state["edits"]], ["ui/main.css", "src/app.py"])
        self.assertEqual(state["edits"][0]["id"], "unknown")
        self.assertEqual(state["agents"], [])
        self.assertNotIn("private-", self.log.read_text(encoding="utf-8"))

    def test_manual_file_name_does_not_read_or_expose_sensitive_paths(self):
        for path in ("../x.py", ".env", "config/secrets.json", ".git/config", ".ssh/id_rsa", "private/db.txt", "src/key.pem"):
            with self.subTest(path=path), self.assertRaises(AgentBaseError):
                office.record(self.root, SIGNAL | {"file": path})
        self.assertFalse(self.log.exists())
        office.record(self.root, SIGNAL | {"file": "src/plan.py"})
        self.assertEqual(office.snapshot(self.root)["edits"][0]["source"], "signal")

    def test_hook_config_defaults_to_lifecycle_only(self):
        for provider in ("codex", "claude"):
            args = argparse.Namespace(action="hooks", provider=provider, with_edits=False)
            self.assertEqual(set(office.run(args, self.root)["hooks"]), set(office.HOOKS))
            args.with_edits = True
            hook, = office.run(args, self.root)["hooks"]["PostToolUse"]
            self.assertIn("--with-edits", hook["hooks"][0]["command"])

    def test_stale_threshold_clock_skew_and_finished_status(self):
        with patch("agentbase.office.time.time", return_value=1000):
            office.record(self.root, SIGNAL)
            office.record(self.root, SIGNAL | {"id": "finished", "state": "done"})
        for now, expected in ((999, True), (1000, False), (1299, False), (1300, True)):
            with self.subTest(now=now), patch("agentbase.office.time.time", return_value=now):
                state = {row["id"]: row["stale"] for row in office.snapshot(self.root)["agents"]}
                self.assertEqual(state, {"worker-1": expected, "finished": False})

    def test_history_and_recent_events_are_bounded_and_extra_keys_are_removed(self):
        self.log.parent.mkdir()
        events = [SIGNAL | {"at": i, "prompt": "discard-me"} for i in range(205)]
        self.log.write_text(json_text({"schema_version": 1, "events": events}), encoding="utf-8")
        self.assertNotIn("discard-me", json_text(office.snapshot(self.root)))
        office.record(self.root, SIGNAL | {"state": "review"})
        saved = json.loads(self.log.read_bytes())["events"]
        self.assertEqual(len(saved), 200)
        self.assertEqual(saved[0]["at"], 6)
        latest = office.snapshot(self.root)["events"]
        self.assertEqual(len(latest), 20)
        self.assertEqual(latest[0]["state"], "review")
        self.assertEqual(latest[-1]["at"], 186)

    def test_invalid_events_and_busy_writer_do_not_damage_existing_history(self):
        office.record(self.root, SIGNAL)
        before = self.log.read_bytes()
        for changes in ({"provider": "other"}, {"id": "../outside"}, {"state": []}, {"role": " "},
                        {"task": "two\nlines"}, {"task": "x" * 161}, {"source": "external"}):
            with self.subTest(changes=changes), self.assertRaises(AgentBaseError):
                office.record(self.root, SIGNAL | changes)
        with project_lock(self.root), patch("agentbase.office.time.sleep") as sleep:
            with self.assertRaises(AgentBaseError):
                office.record(self.root, SIGNAL)
            self.assertTrue(sleep.called)
            self.assertTrue((self.log.parent / "write.lock").exists())
        self.assertEqual(self.log.read_bytes(), before)


class OfficeServerTests(OfficeProject):
    def setUp(self):
        super().setUp()
        self.http = office.server(self.root, 0)
        self.addCleanup(self.http.server_close)
        self.assertEqual(self.http.server_address[0], "127.0.0.1")
        thread = threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.http.shutdown)

    def get(self, path, **headers):
        # Avoid system proxy settings, redirects and external connections.
        client = HTTPConnection(*self.http.server_address, timeout=5)
        try:
            client.request("GET", path, headers=headers)
            response = client.getresponse()
            return response.status, response.headers, response.read()
        finally:
            client.close()

    def test_serves_packaged_assets_only_and_disables_caching(self):
        (self.root / "office.js").write_bytes(b"project-script")
        for path, name, mime in (("/", "office.html", "text/html"), ("/office.js", "office.js", "text/javascript"),
                                 ("/office-model.js", "office-model.js", "text/javascript"),
                                 ("/office.css", "office.css", "text/css")):
            with self.subTest(path=path):
                status, headers, data = self.get(path)
                self.assertEqual(status, 200)
                self.assertEqual(data, asset(name).encode())
                self.assertEqual(headers.get_content_type(), mime)
                self.assertEqual(int(headers["Content-Length"]), len(data))
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
                self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")
                self.assertEqual(headers["Referrer-Policy"], "no-referrer")
                self.assertIn("fullscreen=(self)", headers["Permissions-Policy"])
                self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for path in ("/office.html", "/.agentbase/office.json", "/state?path=test", "/unknown"):
            with self.subTest(path=path):
                self.assertEqual(self.get(path)[0], 404)

    def test_rejects_foreign_host_origin_and_fetch_site(self):
        for headers in ({"Host": "other.invalid"}, {"Origin": "https://other.invalid"}, {"Origin": "null"},
                        {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.get("/state", **headers)[0], 403)
        allowed = {"Origin": f"http://127.0.0.1:{self.http.server_port}", "Sec-Fetch-Site": "same-origin"}
        self.assertEqual(self.get("/state", **allowed)[0], 200)

    def test_ambiguous_request_metadata_is_rejected_before_reading_state(self):
        # Test the exact received headers independently of host rewrites by the transport.
        for header in ("Host", "Origin", "Sec-Fetch-Site"):
            with self.subTest(duplicate=header):
                fields = HTTPMessage()
                fields["Host"] = "127.0.0.1:8765"
                fields["Origin"] = "http://127.0.0.1:8765"
                fields["Sec-Fetch-Site"] = "same-origin"
                self.assertTrue(office._local_request(fields, 8765))
                fields[header.lower()] = "duplicate"
                self.assertFalse(office._local_request(fields, 8765))

    def test_live_state_separates_claims_from_reported_agents_and_omits_private_task_data(self):
        self.log.parent.mkdir()
        (self.log.parent / "config.json").write_text(json_text(DEFAULT), encoding="utf-8")
        job = task() | {"status": "running", "inputs": ["private-input"], "verification": ["private-logs"]}
        (self.root / office.PLAN).write_text(json_text(plan(job)), encoding="utf-8")
        status, headers, body = self.get("/state")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        self.assertNotIn(b"private-", body)
        self.assertEqual(json.loads(body)["agents"], [])
        self.assertEqual(json.loads(body)["claims"][0]["state"], "running")
        office.record(self.root, SIGNAL)
        self.assertEqual(json.loads(self.get("/state")[2])["agents"][0]["task"], SIGNAL["task"])

    def test_corrupt_state_is_unavailable_without_exposing_private_data(self):
        self.log.parent.mkdir()
        self.log.write_bytes(b"private-content")
        status, _, body = self.get("/state")
        self.assertEqual(status, 503)
        self.assertNotIn(b"private-content", body)
        self.assertNotIn(self.root.name.encode(), body)
        self.assertEqual(self.get("/")[0], 200)
