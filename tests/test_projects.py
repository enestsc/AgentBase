"""Migration tests use only disposable homes, never the user's projects."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentbase import cli
from agentbase.brief import build_brief
from agentbase.config import load_config
from agentbase.fs import digest, json_text
from agentbase.install import MANIFEST, install, load_manifest
from agentbase.office_updates import UpdateActions
from agentbase.updates import UpdateCenter


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class SharedProjects(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.center = UpdateCenter(self.home)
        self.center.enable()
        self.assertTrue(self.center.apply(False)["ok"])
        self.root = self.home / "Desktop/Atlas"
        self.root.mkdir(parents=True)
        install(self.root)
        self.actions = UpdateActions(self.center)

    def test_round_trip_and_updates_never_regenerate_agents(self):
        self.center.register(self.root)
        for name in ("AGENTS.md", "CLAUDE.md"):
            path = self.root / name
            path.write_bytes(b"local\r\n" + path.read_bytes().replace(b"\n", b"\r\n") + b"\r\ntrailer")
        (self.root / ".agentbase/memory/private.md").write_bytes(b"private\r\n")
        (self.root / ".agents/skills/agentbase-office/notes.md").write_bytes(b"custom")
        original = snapshot(self.root)
        preview = self.center.share(self.root, dry_run=True)
        self.assertEqual(preview["rows"][0]["count"], 104)
        self.assertEqual(snapshot(self.root), original)
        self.assertTrue(self.center.share(self.root)["ok"])
        after = snapshot(self.root)
        self.assertEqual(len(original.keys() - after.keys()), 103)
        self.assertEqual([k for k in after if original[k] != after[k]], [MANIFEST])
        self.assertEqual(install(self.root, update=True, dry_run=True)["changes"], [])
        self.assertTrue(self.center.apply()["ok"])
        self.assertEqual(snapshot(self.root), after)
        self.assertEqual(self.center.share(self.root)["rows"][0]["state"], "current")
        with patch.object(Path, "home", return_value=self.home):
            self.assertTrue(cli.doctor(self.root)["ok"])
        brief = build_brief(self.root, {"role": "architect", "dependencies": []}, {}, load_config(self.root), [])
        self.assertNotIn("role_file", brief)
        self.assertEqual(brief["role_command"], "agentbase roles --role architect")
        self.assertIn("codex", brief["model_recommendations"])
        self.assertTrue(self.center.restore()["ok"])
        self.assertEqual(snapshot(self.root), original)

    def test_global_missing_or_forged_manifest_is_not_cleanup_authority(self):
        self.center.register(self.root)
        agent = self.home / ".codex/agents/agentbase-architect.toml"
        body = agent.read_bytes()
        agent.unlink()
        original = snapshot(self.root)
        self.assertFalse(self.center.share(self.root)["ok"])
        self.assertEqual(snapshot(self.root), original)
        agent.write_bytes(body)
        path = ".agentbase/roles/architect.md"
        (self.root / path).write_bytes(b"private")
        manifest = load_manifest(self.root)
        manifest["files"][path]["sha256"] = digest(b"private")
        (self.root / MANIFEST).write_bytes(json_text(manifest).encode())
        original = snapshot(self.root)
        self.assertFalse(self.center.share(self.root)["ok"])
        self.assertEqual(snapshot(self.root), original)

    def test_discovery_is_local_read_only_and_requires_explicit_consent(self):
        for name in ("Desktop/.hidden", "Desktop/node_modules/Other", "Desktop/Other", "Documents/Bogus"):
            path = self.home / name
            path.mkdir(parents=True)
            if name.endswith("Bogus"):
                (path / ".agentbase").mkdir()
                (path / MANIFEST).write_text("{}")
            else:
                install(path)
        (self.home / "Desktop/Other/.git").write_text("gitdir: ignored")
        original = snapshot(self.home)
        status, listing = self.actions.request("projects", "projects")
        self.assertEqual(status, 200)
        self.assertEqual([r["name"] for r in listing["rows"]], ["Atlas"])
        self.assertNotIn(str(self.home), json.dumps(listing, ensure_ascii=False))
        self.assertEqual(snapshot(self.home), original)
        row = listing["rows"][0]
        self.assertEqual(row["action"], "enroll")
        self.assertEqual(self.actions.request("share", str(self.root))[0], 403)
        self.assertEqual(self.actions.request("share", row["ticket"])[0], 403)
        ticket = self.actions.request("projects", "projects")[1]["rows"][0]["ticket"]
        self.assertEqual(self.actions.request("enroll", ticket)[0], 200)
        self.assertEqual(self.actions.request("enroll", ticket)[0], 403)
        self.assertEqual(self.center.projects(), [self.root])
        row = self.actions.request("projects", "projects")[1]["rows"][0]
        self.assertEqual((row["action"], row["copies"]), ("share", 103))
        (self.root / ".agentbase/roles/architect.md").write_bytes(b"edit")
        self.assertNotEqual(self.actions.request("share", row["ticket"])[0], 200)
        self.assertEqual((self.root / ".agentbase/roles/architect.md").read_bytes(), b"edit")
        self.assertNotIn("ticket", self.actions.request("projects", "projects")[1]["rows"][0])

    def test_managed_init_shared_and_standalone_opt_out(self):
        import contextlib
        import io
        with patch.object(Path, "home", return_value=self.home), contextlib.redirect_stdout(io.StringIO()):
            for layout, options in (("shared", []), ("standalone", ["--standalone"])):
                project = self.home / layout
                project.mkdir()
                self.assertEqual(cli.main(["--project", str(project), "init", "--provider", "codex", *options],
                                          managed=True), 0)
                self.assertEqual(cli.doctor(project)["layout"], layout)
                self.assertEqual(len(load_manifest(project)["files"]), 3 if not options else 64)
            (self.home / ".agents/skills/agentbase-office/SKILL.md").unlink()
            self.assertFalse(cli.doctor(self.home / "shared")["ok"])
            self.assertTrue(cli.doctor(self.home / "standalone")["ok"])

    def test_no_deletion_when_backup_cannot_be_published(self):
        self.center.register(self.root)
        original = snapshot(self.root)
        previous = self.center.latest_backup()
        with patch.object(Path, "rename", side_effect=PermissionError("busy")):
            self.assertFalse(self.center.share(self.root)["ok"])
        self.assertEqual(self.center.latest_backup(), previous)
        self.assertEqual(snapshot(self.root), original)

    def test_expired_ticket_and_duplicate_names_require_new_selection(self):
        self.center.register(self.root)
        original = snapshot(self.root)
        key = self.actions.request("projects", "projects")[1]["rows"][0]["ticket"]
        with patch("agentbase.office_updates.time.monotonic", return_value=10**12):
            self.assertEqual(self.actions.request("share", key)[0], 409)
        another = self.home / "Documents/Atlas"
        another.mkdir(parents=True)
        install(another)
        listing = self.actions.request("projects", "projects")[1]["rows"]
        self.assertEqual([r["reason"] for r in listing], ["ambiguous", "ambiguous"])
        self.assertTrue(all(r["compatibility"] == "blocked" for r in listing))
        self.assertTrue(all("ticket" not in row for row in listing))
        self.assertEqual(snapshot(self.root), original)

    def test_missing_global_blocks_managed_init_before_writing(self):
        import contextlib
        import io
        new = self.home / "Empty"
        new.mkdir()
        (self.home / ".claude/agents/agentbase-architect.md").unlink()
        with patch.object(Path, "home", return_value=self.home), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["--project", str(new), "init"], managed=True), 2)
        self.assertFalse(list(new.iterdir()))

    def test_custom_provider_and_shadowing_are_reported(self):
        self.center.register(self.root)
        with patch.object(Path, "home", return_value=self.home):
            with patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(self.home / "custom")):
                self.assertFalse(self.center.share(self.root)["ok"])
            self.assertTrue(self.center.share(self.root)["ok"])
            (self.root / ".claude/agents/agentbase-architect.md").write_bytes(b"override")
            self.assertFalse(cli.doctor(self.root)["ok"])
            self.assertFalse(self.center.restore()["ok"])

    def test_discovery_ignores_links_and_uninstalled_projects(self):
        from agentbase.install import uninstall
        from agentbase.projects import inventory
        self.assertEqual(len(inventory(self.center)["rows"]), 1)
        uninstall(self.root)
        self.assertEqual(inventory(self.center)["rows"], [])
        outside = self.home / "external"
        outside.mkdir()
        install(outside)
        try:
            (self.home / "Desktop/redirect").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("Creating symlinks is not permitted")
        self.assertEqual(inventory(self.center)["rows"], [])
