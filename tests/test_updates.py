"""Central upgrades on disposable homes and initialized projects only."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentbase.fs import digest, json_text
from agentbase.install import MANIFEST, install


def old_install(path):
    install(path, model_policy="host")
    policy = ".agentbase/policy.md"
    (path / policy).write_bytes(b"old managed policy")
    manifest = json.loads((path / MANIFEST).read_bytes())
    manifest["files"][policy]["sha256"] = digest(b"old managed policy")
    (path / MANIFEST).write_bytes(json_text(manifest).encode())


class CentralTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = self.home / "Atlas"
        self.project.mkdir()
        old_install(self.project)

    def test_global_and_registered_project_update_preserve_local_data(self):
        from agentbase import cli
        from agentbase.updates import UpdateCenter
        center = UpdateCenter(self.home)
        center.enable()
        center.register(self.project)
        keep = [".agentbase/memory/overview.md", ".agentbase/tasks.json", ".agentbase/config.json",
                "AGENTS.md", "CLAUDE.md", ".agentbase/memory/notes.json", "notes.md"]
        for name in ["AGENTS.md", "CLAUDE.md"]:
            f = self.project / name
            f.write_bytes(b"LOCAL\r\n" + f.read_bytes() + b"\nEND RULES")
        for name in [keep[0], *keep[5:]]:
            (self.project / name).write_bytes(b"project-private-data\r\n")
        before = {k: (self.project / k).read_bytes() for k in keep}
        with patch.object(Path, "home", return_value=self.home):
            args = cli.parser().parse_args(["upgrade", "--offline", "--all-projects", "--dry-run"])
            result = cli.run(args)
            self.assertEqual([r["state"] for r in result["rows"]], ["ready", "ready"])
            self.assertNotIn(str(self.home), json.dumps(result))
            self.assertFalse((self.home / ".agents").exists())
            args.dry_run = False
            self.assertTrue(cli.run(args)["ok"])
        self.assertEqual(before, {k: (self.project / k).read_bytes() for k in keep})
        self.assertTrue((self.home / ".agents/skills/agentbase-office/SKILL.md").is_file())
        self.assertTrue((self.home / ".claude/agents/agentbase-architect.md").is_file())
        self.assertEqual(install(self.project, update=True, dry_run=True)["changes"], [])
        self.assertEqual([r["state"] for r in center.preview()["rows"]], ["current", "current"])
        self.assertTrue(center.restore()["ok"])
        self.assertEqual((self.project / ".agentbase/policy.md").read_bytes(), b"old managed policy")

        self.assertEqual(before, {k: (self.project / k).read_bytes() for k in keep})

    def center(self):
        from agentbase.updates import UpdateCenter
        center = UpdateCenter(self.home)
        center.enable()
        center.register(self.project)
        return center

    def test_only_old_instruction_blocks_are_replaced(self):
        from agentbase.install import END, START
        manifest = json.loads((self.project / MANIFEST).read_bytes())
        old = START + "\nold body\n" + END
        keep = b"\xef\xbb\xbfCustom rules\r\n"
        suffix = b"\n\nMore local rules.\r\n"
        for name in ["AGENTS.md", "CLAUDE.md"]:
            (self.project / name).write_bytes(keep + old.encode() + suffix)
            manifest["files"][name]["sha256"] = digest(old)
        (self.project / MANIFEST).write_bytes(json_text(manifest).encode())
        center = self.center()
        self.assertTrue(center.apply()["ok"])
        for name in ["AGENTS.md", "CLAUDE.md"]:
            new = (self.project / name).read_bytes()
            self.assertTrue(new.startswith(keep + START.encode()) and new.endswith(END.encode() + suffix))
            self.assertNotIn(b"old body", new)
        self.assertTrue(center.restore()["ok"])
        self.assertEqual((self.project / "CLAUDE.md").read_bytes(), keep + old.encode() + suffix)

    def test_skip_edited_global_and_project_and_do_not_touch_unregistered_projects(self):
        skill = self.home / ".claude/skills/agentbase-office/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_bytes(b"custom-global")
        center = self.center()
        edited = self.home / "Pusula"
        other = self.home / "Other"
        for folder in [edited, other]:
            folder.mkdir()
            old_install(folder)
        center.register(edited)
        file = edited / ".agentbase/policy.md"
        file.write_bytes(b"custom-project")
        result = center.apply()
        self.assertEqual([r["state"] for r in result["rows"]], ["blocked", "updated", "blocked"])
        self.assertEqual(skill.read_bytes(), b"custom-global")
        self.assertEqual(file.read_bytes(), b"custom-project")
        self.assertEqual((other / ".agentbase/policy.md").read_bytes(), b"old managed policy")
        self.assertFalse((self.home / ".codex").exists())

    def test_no_phantom_backup_or_overwriting_an_edit_after_upgrade(self):
        center = self.center()
        self.assertTrue(center.apply(all_projects=False)["ok"])
        backup = center.latest_backup()
        with patch("agentbase.updates.batch_write", side_effect=OSError("test")):
            self.assertFalse(center.apply()["ok"])
        self.assertEqual(center.latest_backup(), backup)
        self.assertTrue(center.apply()["ok"])
        policy = self.project / ".agentbase/policy.md"
        policy.write_bytes(b"late change")
        manifest = (self.project / MANIFEST).read_bytes()
        self.assertFalse(center.restore()["ok"])
        self.assertEqual(policy.read_bytes(), b"late change")
        self.assertEqual((self.project / MANIFEST).read_bytes(), manifest)

    def test_do_not_reinstall_uninstalled_or_busy_projects(self):
        from agentbase.fs import project_lock
        from agentbase.install import uninstall
        center = self.center()
        with project_lock(self.project):
            self.assertEqual(center.apply()["rows"][1]["reason"], "busy")
        uninstall(self.project)
        self.assertFalse(center.apply()["ok"])
        self.assertFalse((self.project / ".agentbase/policy.md").exists())
        center.register(self.project, remove=True)
        self.assertEqual(center.projects(), [])

    def test_guard_batch_against_mid_write_changes(self):
        from agentbase.fs import AgentBaseError, atomic_write, batch_write
        a, b = self.project / "a", self.project / "b"
        b.write_bytes(b"before")

        def change(path, body):
            atomic_write(path, body)
            b.write_bytes(b"concurrent edit")

        with patch("agentbase.fs.atomic_write", side_effect=change), self.assertRaises(AgentBaseError):
            batch_write(self.project, {"a": "new", "b": "new"}, expected={"a": None, "b": "before"})
        self.assertFalse(a.exists())
        self.assertEqual(b.read_bytes(), b"concurrent edit")

    def test_managed_cli_enrolls_new_projects_and_respects_exclusions(self):
        import io
        from contextlib import redirect_stdout

        from agentbase import cli
        center = self.center()
        self.assertTrue(center.apply(False)["ok"])
        project = self.home / "New"
        project.mkdir()
        with patch.object(Path, "home", return_value=self.home), redirect_stdout(io.StringIO()):
            args = ["--project", str(project)]
            self.assertEqual(cli.main([*args, "init", "--dry-run"], managed=True), 0)
            self.assertNotIn(project, center.projects())
            self.assertEqual(cli.main([*args, "init"], managed=True), 0)
            self.assertIn(project, center.projects())
            self.assertEqual(cli.main([*args, "uninstall"], managed=True), 0)
            self.assertNotIn(project, center.projects())
        result = center.apply(excluded=[1])
        self.assertEqual(result["rows"][1]["state"], "blocked")
        self.assertEqual((self.project / ".agentbase/policy.md").read_bytes(), b"old managed policy")

    def test_preview_eligibility_registry_and_ticket_expiry(self):
        from agentbase.office_updates import UpdateActions
        center = self.center()
        actions = UpdateActions(center)
        ticket = actions.request("preview", "preview")[1]["ticket"]
        center.register(self.project, remove=True)
        self.assertEqual(actions.request("apply", ticket)[0], 409)
        center.register(self.project)
        ticket = actions.request("preview", "preview")[1]["ticket"]
        (self.project / ".agentbase/policy.md").write_bytes(b"custom")
        self.assertEqual(actions.request("apply", ticket)[0], 409)
        self.assertEqual(actions.request("apply", ticket)[0], 403)
        ticket = actions.request("preview", "preview")[1]["ticket"]
        with patch("agentbase.office_updates.time.monotonic", return_value=10**12):
            self.assertEqual(actions.request("apply", ticket)[0], 409)
        self.assertFalse((self.home / ".agents").exists())
        self.assertFalse(center.latest_backup())

    def test_peer_account_check_rejects_mismatch_and_unknown(self):
        from agentbase import office_peer
        with patch.object(office_peer, "_client_pid", return_value=7), \
                patch.object(office_peer, "_owner", side_effect=[b"user", b"user", b"user", b"other", OSError()]):
            self.assertTrue(office_peer.same_user(5, 6))
            self.assertFalse(office_peer.same_user(5, 6))
            self.assertFalse(office_peer.same_user(5, 6))

    def test_only_same_origin_empty_post_and_one_use_preview_can_write(self):
        import threading
        from http.client import HTTPConnection

        from agentbase.office import server
        from agentbase.office_updates import UpdateActions
        center = self.center()
        actions = UpdateActions(center)
        with server(self.home, 0, updates=actions) as http:
            thread = threading.Thread(target=http.serve_forever, args=(0.01,), daemon=True)
            thread.start()

            def request(action, ticket, method="POST", body=b"", **extra):
                headers = {"Origin": "http://127.0.0.1:" + str(http.server_port),
                           "Sec-Fetch-Site": "same-origin", "X-AgentBase": ticket} | extra
                client = HTTPConnection(*http.server_address, timeout=8)
                try:
                    client.request(method, "/updates/" + action, body=body, headers=headers)
                    response = client.getresponse()
                    return response.status, response.read()
                finally:
                    client.close()

            try:
                code, body = request("preview", "preview")
                self.assertEqual(code, 200)
                self.assertNotIn(self.home.name.encode(), body)
                key = json.loads(body)["ticket"]
                self.assertEqual(request("projects", "projects", Origin="null")[0], 403)
                self.assertEqual(request("projects", "projects", method="GET")[0], 404)
                self.assertEqual(request("share", key)[0], 403)
                self.assertEqual(request("enroll", key)[0], 403)
                for headers in [{"Origin": "null"}, {"Host": "other.invalid"}, {"Sec-Fetch-Site": "cross-site"},
                                {"Origin": "https://other.invalid"}, {"Content-Length": "10"}]:
                    self.assertEqual(request("apply", key, **headers)[0], 403)
                try:
                    self.assertEqual(request("apply", key, body=b'{"project":"Other"}')[0], 403)
                except ConnectionResetError:
                    # Windows can reset a rejected connection with unread request bytes.
                    pass
                self.assertEqual(request("apply", key, method="GET")[0], 404)
                self.assertEqual(request("apply", "invalid")[0], 403)
                self.assertFalse((self.home / ".agents").exists())
                self.assertEqual(request("apply", key)[0], 200)
                self.assertTrue((self.home / ".agents").exists())
                self.assertEqual(request("apply", key)[0], 403)
            finally:
                http.shutdown()
                thread.join()


class ReleaseTests(unittest.TestCase):
    def test_ci_identity_history_and_offline(self):
        from agentbase import releases
        current, new = "a" * 40, "b" * 40
        ok = {"head_sha": new, "head_branch": "main", "event": "push", "status": "completed", "conclusion": "success",
              "head_repository": {"full_name": releases.REPO}, "path": ".github/workflows/ci.yml"}
        for change, expected in [({}, "available"), ({"head_branch": "test"}, "offline"),
                                 ({"conclusion": "failure"}, "pending"), ({"event": "pull_request"}, "offline")]:
            with patch.object(releases, "_api", side_effect=[{"workflow_runs": [ok | change]}, {"object": {"sha": new}},
                                                            {"status": "ahead", "merge_base_commit": {"sha": current}}]):
                self.assertEqual(releases.check(current), (expected, new if expected == "available" else ""))
        with patch.object(releases, "_api", side_effect=OSError):
            self.assertEqual(releases.check(current), ("offline", ""))

    def test_stage_only_complete_matching_git_objects(self):
        import hashlib
        import io
        import zipfile

        from agentbase import releases
        from agentbase.updates import UpdateCenter
        sha = "a" * 40
        data = b"fixture"
        expected = hashlib.sha1(b"blob 7\0fixture", usedforsecurity=False).hexdigest()
        tree = [{"path": releases.PACKAGE + n, "mode": "100644", "type": "blob", "sha": expected}
                for n in releases.REQUIRED]
        with tempfile.TemporaryDirectory() as temp:
            center = UpdateCenter(Path(temp))
            center.enable()
            for content in (b"modified", data):
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as archive:
                    for item in tree:
                        archive.writestr(f"AgentBase-{sha}/" + item["path"], content)
                with patch.object(releases, "_api", return_value={"truncated": False, "tree": tree}), \
                        patch.object(releases, "_get", return_value=buf.getvalue()):
                    if content == data:
                        target = releases.stage(center, sha)
                        self.assertEqual((target / "agentbase/cli.py").read_bytes(), data)
                        (target / "extra.py").write_bytes(b"unknown")
                        with self.assertRaises(ValueError):
                            releases.stage(center, sha)
                    else:
                        with self.assertRaises(ValueError):
                            releases.stage(center, sha)
                        self.assertFalse((center.directory / "versions" / sha).exists())

    def test_candidate_runs_from_its_slot_and_launcher_can_revert_without_project_imports(self):
        import os
        import subprocess
        import sys

        from agentbase import releases
        from agentbase.updates import UpdateCenter

        repo = Path(__file__).resolve().parents[1]
        src = repo / "src/agentbase"
        files = {p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*")
                 if p.is_file() and releases.ALLOWED.fullmatch(p.relative_to(src).as_posix())}
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            center = UpdateCenter(home)
            center.enable("a" * 40)
            path = home / "Pusula"
            path.mkdir()
            old_install(path)
            center.register(path)
            sha = "b" * 40
            (path / "agentbase.py").write_text("raise RuntimeError()", encoding="utf-8")
            with patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home)}), \
                    patch.object(releases, "check", return_value=("available", sha)), \
                    patch.object(releases, "_files", return_value=files):
                other = home / "Another"
                other.mkdir()
                install(other, shared=True)
                center.register(other)
                plan = path / ".agentbase/tasks.json"
                good = plan.read_bytes()
                plan.write_bytes(b"{}")
                before = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
                result = releases.execute(center, False, sha, center.signature())
                self.assertEqual([r["reason"] for r in result["rows"]], ["compatibility", "tasks"])
                self.assertEqual(center.installed()["release"], "")
                self.assertFalse((home / ".agents").exists())
                self.assertEqual(before, {p: p.read_bytes() for p in before})
                plan.write_bytes(good)
                self.assertTrue(releases.execute(center, True, sha, center.signature())["ok"])
                self.assertEqual(center.installed()["release"], sha)
                with self.assertRaisesRegex(ValueError, "active build"):
                    center.apply()
                self.assertEqual(install(path, update=True, dry_run=True)["changes"], [])
                command = [sys.executable, "-I", "-B", str(repo / "scripts/office_launcher.py"), "--cli", "upgrade", "--rollback"]
                report = json.loads(subprocess.check_output(command, cwd=path, timeout=30))
                self.assertEqual([r["state"] for r in report["rows"]], ["restored", "restored"])
                self.assertEqual(center.installed()["release"], "")
                self.assertEqual((path / ".agentbase/policy.md").read_bytes(), b"old managed policy")
