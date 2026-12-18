"""Global guidance, shared CLI and release gates in disposable user homes."""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentbase import cli
from agentbase.catalog import asset, roles, skills
from agentbase.install import MANIFEST, install
from agentbase.projects import inventory
from agentbase.updates import UpdateCenter


class GlobalWorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.center = UpdateCenter(self.home)
        self.center.enable("a" * 40)
        self.assertTrue(self.center.apply(False)["ok"])
        self.root = self.home / "Desktop/Atlas"
        self.root.mkdir(parents=True)
        install(self.root, shared=True)
        self.center.register(self.root)
        self.codex = self.home / ".codex/AGENTS.md"
        self.claude = self.home / ".claude/CLAUDE.md"

    def test_guidance_only_names_installed_skills_and_roles(self):
        mentioned = set(re.findall(r"\bagentbase-[a-z-]+", asset("global-workflow.md")))
        self.assertIn("agentbase-security-verifier", mentioned)
        self.assertIn("agentbase-systematic-debugging", mentioned)
        self.assertFalse(mentioned - set(skills()) - {"agentbase-" + r["id"] for r in roles()})

    def test_routing_opt_in_preserves_both_user_files_and_undo(self):
        original = b"\xef\xbb\xbfPRIVATE\r\ncustom rules\r\n"
        self.codex.write_bytes(original)
        self.assertTrue(self.center.routing(True, dry_run=True)["ok"])
        self.assertEqual(self.codex.read_bytes(), original)
        self.assertFalse(self.claude.exists())
        self.assertTrue(self.center.routing(True)["ok"])
        self.assertEqual(self.center.routing(True)["rows"][0]["state"], "current")
        for file in (self.codex, self.claude):
            body = file.read_text(encoding="utf-8")
            self.assertIn("agentbase-frontend-design", body)
            self.assertIn("agentbase-security-audit", body)
            self.assertIn("project", body)
        self.assertTrue(self.codex.read_bytes().startswith(original))
        report = inventory(self.center)
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertEqual(report["routing"], "active")
        self.assertTrue(self.center.restore()["ok"])
        self.assertEqual(self.codex.read_bytes(), original)
        self.assertFalse(self.claude.exists())

    def test_routing_disable_preserves_edits_outside_managed_block(self):
        self.claude.write_bytes(b"prior")
        self.assertTrue(self.center.routing(True)["ok"])
        self.claude.write_bytes(self.claude.read_bytes() + b"\r\ncustom")
        self.assertTrue(self.center.routing(False)["ok"])
        self.assertEqual(self.claude.read_bytes(), b"prior\r\ncustom")
        self.assertFalse(self.codex.exists())
        self.assertEqual(inventory(self.center)["routing"], "off")

    def test_override_and_edited_managed_rules_block_writes(self):
        override = self.codex.with_name("AGENTS.override.md")
        override.write_bytes(b"own")
        self.assertFalse(self.center.routing(True)["ok"])
        self.assertFalse(self.claude.exists())
        override.unlink()
        self.assertTrue(self.center.routing(True)["ok"])
        self.claude.write_bytes(self.claude.read_bytes().replace(b"agentbase-plan-tasks", b"edited"))
        before = self.claude.read_bytes()
        self.assertFalse(self.center.apply(False)["ok"])
        self.assertEqual(inventory(self.center)["routing"], "blocked")
        self.assertEqual(self.claude.read_bytes(), before)

    def test_missing_global_role_blocks_shared_discovery_and_routing(self):
        self.assertTrue(self.center.routing(True)["ok"])
        self.center.register(self.root, remove=True)
        (self.home / ".claude/agents/agentbase-architect.md").unlink()
        report = inventory(self.center)
        self.assertEqual(report["routing"], "blocked")
        row, = report["rows"]
        self.assertEqual(row["reason"], "global")
        self.assertEqual(row["access"], {"codex": True, "claude": False})
        self.assertFalse(row["action"])

    def test_new_pin_invalidates_enrollment_after_preview(self):
        from agentbase.office_updates import UpdateActions
        self.center.register(self.root, remove=True)
        actions = UpdateActions(self.center)
        ticket = actions.request("projects", "projects")[1]["rows"][0]["ticket"]
        (self.root / "requirements-agentbase.lock").write_bytes(b"local")
        self.assertEqual(actions.request("enroll", ticket)[0], 409)
        self.assertEqual(self.center.projects(), [])

    def test_unmanaged_marker_and_oversized_global_file_are_preserved(self):
        for body in (b"<!-- agentbase:global:begin -->", b"x" * 32768):
            self.codex.write_bytes(body)
            self.assertFalse(self.center.routing(True)["ok"])
            self.assertFalse(self.claude.exists())
            self.assertEqual(self.codex.read_bytes(), body)

    def test_policy_is_displayed_without_exposing_private_instructions(self):
        path = self.root / "AGENTS.md"
        path.write_bytes(path.read_bytes() + b"\nPRIVATE\nAlt ajan a\xc3\xa7ma; only explicitly approved reviews.")
        row, = inventory(self.center)["rows"]
        self.assertEqual(row["execution"], {"mode": "sequential", "max_concurrency": 1})
        self.assertEqual(row["delegation"], "restricted")
        self.assertEqual(row["cli"], "global")
        self.assertEqual(row["revision"], "a" * 40)
        self.assertEqual(row["compatibility"], "compatible")
        self.assertNotIn("PRIVATE", json.dumps(row))
        self.assertTrue(self.center.apply()["ok"])
        self.assertIn(b"PRIVATE", path.read_bytes())

    def test_pinned_cli_and_invalid_plan_stop_updates_before_writes(self):
        for name, body, reason in (("requirements-agentbase.lock", b"agentbase-toolkit==1", "pinned"),
                                  (".agentbase/tasks.json", b"{}", "tasks")):
            path = self.root / name
            old = path.read_bytes() if path.exists() else None
            path.write_bytes(body)
            before = (self.root / MANIFEST).read_bytes()
            row, = inventory(self.center)["rows"]
            self.assertEqual(row["reason"], reason)
            self.assertEqual(row["compatibility"], "blocked")
            self.assertEqual(self.center.preview()["rows"][1]["reason"], reason)
            self.assertFalse(self.center.apply()["ok"])
            with patch.object(self.center, "_check_runtime"):
                self.assertFalse(self.center.apply(False, release="b"*40)["ok"])
            self.assertEqual(self.center.installed()["release"], "")
            self.assertEqual((self.root / MANIFEST).read_bytes(), before)
            self.assertEqual(path.read_bytes(), body)
            if old is None:
                path.unlink()
            else:
                path.write_bytes(old)

    def test_managed_runtime_status_does_not_claim_a_standalone_build(self):
        with patch.object(Path, "home", return_value=self.home), patch.dict(os.environ, CODEX_HOME=str(self.home/".codex")):
            args = cli.parser().parse_args(["runtime"])
            self.assertEqual(cli.run(args)["cli"], "standalone")
            args.managed = True
            report = cli.run(args)
            self.assertEqual(report["cli"], "global")
            self.assertEqual(report["revision"], "a"*40)
            self.assertNotIn(str(self.home), json.dumps(report))
