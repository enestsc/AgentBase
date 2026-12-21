"""Skill selection and upstream metadata use only disposable trees and fake responses."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentbase import integrity, skill_updates
from agentbase.fs import AgentBaseError
from agentbase.updates import UpdateCenter
from scripts import stage_user


class OptionalSkillsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.center = UpdateCenter(self.home)
        self.center.enable("a" * 40)
        self.assertTrue(self.center.apply(False)["ok"])
        self.optional = [n for n in json.loads(integrity.asset("skill-lock.json"))["codex"]["skills"]
                         if not n.startswith("agentbase-")]
        self.assertEqual(len(self.optional), 23)
        self.policies = {}
        for name in self.optional:
            for provider in ("codex", "claude"):
                folder = self.home / integrity.DESTINATIONS[provider]["skills"] / name
                folder.mkdir(parents=True)
                (folder / "UPSTREAM.txt").write_bytes(b"Attribution and license\n")
                body = f"---\nname: {name}\ndescription: example\n"
                if provider == "claude":
                    body += "disable-model-invocation: true\n"
                (folder / "SKILL.md").write_bytes((body + "---\n# Example\n").replace("\n", "\r\n").encode())
                if provider == "codex":
                    path = folder / "agents/openai.yaml"
                    path.parent.mkdir()
                    path.write_bytes(b"interface:\n  display_name: Example\npolicy:\n  allow_implicit_invocation: false\n")
                else:
                    path = folder / "SKILL.md"
                self.policies[path] = path.read_bytes()
        stage_user.write_lock(self.home)
        baseline = (self.home / "skill-lock.json").read_text(encoding="utf-8")
        lock = patch.object(integrity, "asset", return_value=baseline)
        lock.start()
        self.addCleanup(lock.stop)

    def test_auto_mode_is_explicit_reversible_and_verified(self):
        first = self.center.skill_mode(True, dry_run=True)
        self.assertEqual(first["rows"][0]["count"], 46)
        self.assertEqual(self.policies, {p: p.read_bytes() for p in self.policies})
        self.assertTrue(self.center.skill_mode(True)["ok"])
        for path, body in self.policies.items():
            expected = body.replace(b": false", b": true") if path.suffix == ".yaml" else body.replace(b": true", b": false")
            self.assertEqual(path.read_bytes(), expected)
        self.assertTrue(integrity.verify(self.home, with_upstream=True)["ok"])
        self.assertEqual(self.center.skill_mode(True)["rows"][0]["state"], "current")
        self.assertTrue(self.center.restore()["ok"])
        self.assertEqual(self.policies, {p: p.read_bytes() for p in self.policies})
        self.assertTrue(integrity.verify(self.home, with_upstream=True)["ok"])

    def test_inventory_counts_separate_optional_source_activity_from_installation(self):
        with patch.object(skill_updates, "_get", side_effect=AssertionError("unexpected request")):
            data = skill_updates.inventory(self.home)
            self.assertEqual(data["auto"], "manual")
            self.assertTrue(all(row["status"] == "unchecked" for row in data["sources"]))
            self.assertEqual([row["count"] for row in data["sources"]], [14, 1, 6, 1, 1, 0])
            self.assertTrue(data["sources"][-1]["reference"])
            self.assertNotIn(str(self.home), str(data))
            for host in data["providers"].values():
                self.assertEqual(host["skills"], 46)
                self.assertEqual(host["agents"], 19)
                self.assertEqual(host["optionalSkills"], 23)
                self.assertEqual(host["nativeSkills"], 23)
            self.assertTrue(self.center.skill_mode(True)["ok"])
            self.assertEqual(skill_updates.inventory(self.home)["auto"], "active")
            first = next(iter(self.policies))
            first.write_bytes(self.policies[first])
            self.assertEqual(skill_updates.inventory(self.home)["auto"], "mixed")
            self.assertEqual(self.center.skill_mode(False)["rows"][0]["count"], 45)
            self.assertEqual(skill_updates.inventory(self.home)["auto"], "manual")
            self.assertEqual(self.policies, {p: p.read_bytes() for p in self.policies})

    def test_unexpected_helpers_and_missing_policies_prevent_all_writes(self):
        missing = next(iter(self.policies))
        missing.unlink()
        self.assertFalse(self.center.skill_mode(True)["ok"])
        self.assertEqual(skill_updates.inventory(self.home)["auto"], "missing")
        missing.write_bytes(self.policies[missing])
        extra = self.home / ".claude/skills/writing-skills/private-name.md"
        extra.write_bytes(b"private secret")
        self.assertFalse(self.center.skill_mode(True)["ok"])
        data = skill_updates.inventory(self.home)
        self.assertEqual(data["auto"], "blocked")
        self.assertEqual(data["providers"]["claude"]["issues"], ["writing-skills"])
        self.assertEqual(data["providers"]["claude"]["skills"], 45)
        self.assertNotIn("private", str(data))
        self.assertEqual(self.policies, {p: p.read_bytes() for p in self.policies})
        extra.unlink()
        with patch.object(Path, "home", return_value=self.home), \
                patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(self.home / "other")}):
            self.assertEqual(skill_updates.inventory(self.home)["auto"], "blocked")
            self.assertFalse(self.center.skill_mode(True)["ok"])

    def test_restore_refuses_edited_optional_file_or_forged_backup(self):
        sig = self.center.signature()
        batch = self.center.skill_mode(True, signature=sig)["backup"]
        with self.assertRaisesRegex(AgentBaseError, "expired"):
            self.center.skill_mode(False, signature=sig)
        first = next(iter(self.policies))
        after = {p: p.read_bytes() for p in self.policies}
        first.write_bytes(b"edited")
        self.assertFalse(self.center.restore()["ok"])
        self.assertEqual(first.read_bytes(), b"edited")
        first.write_bytes(after[first])
        backup = self.center._backup(batch, self.home)
        content = json.loads(backup.read_bytes())
        content["before"][first.relative_to(self.home).as_posix()] = "forged policy"
        backup.write_bytes(json.dumps(content).encode())
        self.assertFalse(self.center.restore()["ok"])
        self.assertEqual(after, {p: p.read_bytes() for p in self.policies})

    def test_linked_optional_helper_refused_before_mutation(self):
        import stat

        unsafe = self.home / ".claude/skills/hallmark/UPSTREAM.txt"
        original = Path.lstat

        def redirected(path):
            if path == unsafe:
                return unittest.mock.Mock(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return original(path)
        with patch.object(Path, "lstat", redirected):
            self.assertFalse(self.center.skill_mode(True)["ok"])
            self.assertEqual(skill_updates.inventory(self.home)["auto"], "blocked")
        self.assertEqual(self.policies, {p: p.read_bytes() for p in self.policies})

    def test_cli_and_dashboard_only_allow_previewed_mode(self):
        from agentbase import cli
        from agentbase.office_updates import UpdateActions

        host = {"CODEX_HOME": str(self.home / ".codex"), "CLAUDE_CONFIG_DIR": str(self.home / ".claude")}
        with patch.object(Path, "home", return_value=self.home), patch.dict("os.environ", host):
            preview = cli.run(cli.parser().parse_args(["library", "--dry-run", "--automatic"]))
            self.assertEqual(preview["rows"][0]["count"], 46)
            api = UpdateActions(self.center)
            listing = api.request("library", "library")[1]
            self.assertEqual(listing["mode"], "automatic")
            self.assertEqual(api.request("manual", listing["ticket"])[0], 403)
            self.assertEqual(self.policies, {p: p.read_bytes() for p in self.policies})
            ticket = api.request("library", "library")[1]["ticket"]
            self.assertEqual(api.request("automatic", ticket)[0], 200)
            self.assertEqual(api.request("automatic", ticket)[0], 403)
            self.assertEqual(cli.run(cli.parser().parse_args(["library"]))["auto"], "active")
            ticket = api.request("library", "library")[1]["ticket"]
            first = next(iter(self.policies))
            first.write_bytes(b"edited")
            self.assertEqual(api.request("manual", ticket)[0], 409)
            self.assertEqual(first.read_bytes(), b"edited")
            self.assertNotIn("ticket", api.request("library", "library")[1])


class SourceChecks(unittest.TestCase):
    def test_metadata_only_compare_ignores_untrusted_fields(self):
        row = skill_updates._sources(False)[0]
        with patch.object(skill_updates, "_get", return_value=row["revision"].encode()):
            self.assertEqual(skill_updates._check(row)["status"], "current")
        files = [{"filename": "skills/example/SKILL.md", "patch": "private"},
                 {"filename": "../../private-name"}, {"filename": "</script>"}]
        body = {"files": files, "base_commit": {"sha": row["revision"]}, "private": "text"}
        with patch.object(skill_updates, "_get", side_effect=[b"d" * 40, json.dumps(body).encode()]):
            checked = skill_updates._check(row)
        self.assertEqual(checked["status"], "available")
        self.assertEqual(checked["changedFiles"], ["skills/example/SKILL.md"])
        self.assertTrue(checked["truncated"])
        self.assertNotIn("private", str(checked))
        self.assertTrue(checked["compare"].startswith("https://github.com/obra/superpowers/compare/"))

    def test_offline_and_untrusted_revision_never_produce_links(self):
        with patch.object(skill_updates, "_get", side_effect=OSError("private failure")):
            report = skill_updates._sources(True)
        self.assertEqual(len(report), 6)
        self.assertTrue(all(row["status"] == "offline" for row in report))
        self.assertNotIn("private failure", str(report))
        with patch.object(skill_updates, "_get", return_value=b"file:///private") as get:
            self.assertEqual(skill_updates._check(report[0])["compare"], "")
            get.assert_called_once()
        with patch.object(skill_updates, "_get", side_effect=[b"d" * 40, TimeoutError()]):
            partial = skill_updates._check(report[0])
        self.assertTrue(partial["truncated"])
        self.assertEqual(partial["changedFiles"], [])
