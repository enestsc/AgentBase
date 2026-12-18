"""Exercise local-only routing, skill observations, measurement and action boundaries."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from agentbase import design, observations, recommend, review
from agentbase.fs import AgentBaseError
from agentbase.office_codex import thread_key
from agentbase.office_updates import UpdateActions


class InsightsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_reports_augment_only_the_matching_working_turn(self):
        home = self.root / observations.LOCATION
        home.mkdir()
        (home / "installed.json").write_bytes(b"{}")
        thread = "synthetic-session-id"
        row = {"provider": "codex", "id": thread_key(thread), "state": "working", "at": 99, "source": "recent"}
        other = [row | delta for delta in ({"at": 101}, {"id": "other"}, {"stale": True},
                                           {"state": "done"}, {"source": "signal"}, {"provider": "claude"})]
        with patch.object(Path, "home", return_value=self.root), patch.dict(os.environ, CODEX_THREAD_ID=thread):
            for provider, name in (("claude", "hallmark"), ("codex", "unknown"), ("codex", "../hallmark")):
                with self.assertRaises(AgentBaseError):
                    observations.report(provider, [name], 100)
            self.assertEqual(observations.report("codex", ["hallmark"] * 2, 100)["reported"], 1)
            signal = home / observations.LOG
            self.assertNotIn(thread, signal.read_text())
            self.assertEqual(observations.merge(other, 150), other)
            self.assertEqual(observations.merge([row], 399)[0]["skills"],
                             [{"name": "hallmark", "source": "reported", "at": 100}])
            self.assertNotIn("skills", row)
            self.assertEqual(observations.merge([row], 400), [row])
            native = row | {"skills": [{"name": "hallmark", "source": "invoked", "at": 99}]}
            self.assertEqual(observations.merge([native], 101), [native])
            signal.write_bytes(b"{")
            self.assertEqual(observations.merge([row], 150), [row])

    def test_design_measurements_require_coverage_and_no_extra_fields(self):
        a, b = self.root / "a", self.root / "b"
        sample = dict(schema=1, width=390, height=844, reduced=False, controls=2, issues={})
        a.write_text(json.dumps(sample))
        self.assertFalse(design.validate([a])["ok"])
        desktop = sample | {"width": 1200, "reduced": True}
        b.write_text(json.dumps(desktop))
        self.assertTrue(design.validate([a, b])["ok"])
        b.write_text(json.dumps(desktop | {"issues": {"target": 1}}))
        self.assertFalse(design.validate([a, b])["ok"])
        for extra in ({"title": "private"}, {"issues": {"other": 1}}, {"controls": False}):
            b.write_text(json.dumps(desktop | extra))
            with self.assertRaises(AgentBaseError):
                design.validate([a, b])

    def test_routing_is_advisory_and_honors_local_rules_and_package_policy(self):
        (self.root / "package.json").write_bytes(b"{}")
        for host in ("codex", "claude"):
            provider = {"auto": "active", "issues": ["agentbase-design-reviewer"]}
            with patch.object(recommend, "inventory", return_value={"providers": {host: provider}}):
                result = recommend.recommend(self.root, self.root, "Arayüz tasarımı secret-sample", host)
                self.assertNotIn("secret-sample", str(result))
                self.assertEqual(result["stack"], ["Web"])
                self.assertEqual(result["specialists"], ["agentbase-frontend-engineer"])
                self.assertIn("hallmark", result["skills"])
                self.assertFalse(result["started"])
                self.assertEqual(recommend.recommend(self.root, self.root, "author city UI", host)["routes"], ["design"])
                with patch.object(recommend, "delegation", return_value="restricted"):
                    self.assertFalse(recommend.recommend(self.root, self.root, "paralel", host)["skills"])
                provider["auto"] = "manual"
                self.assertNotIn("hallmark", recommend.recommend(self.root, self.root, "UI", host)["skills"])
                with patch.object(recommend, "delegation", return_value="restricted"):
                    result = recommend.recommend(self.root, self.root, "güvenlik testi", host)
                    self.assertEqual(result["specialists"], [])
                    self.assertIn("agentbase-security-audit", result["skills"])

    def test_actions_bind_each_review_and_policy_to_a_single_use_ticket(self):
        center = MagicMock(home=self.root)
        center.installed.return_value = {"release": "a" * 40}
        center.projects.return_value = [self.root]
        center.signature.return_value = "one"
        actions = UpdateActions(center)
        with (patch("agentbase.office_updates.skill_updates.inventory", return_value={"auto": "manual"}),
              patch("agentbase.office_updates.identity", return_value="same") as identity,
              patch("agentbase.office_updates.security.overview", return_value=review.UNAVAILABLE | {"path": "hidden"}) as run):
            def load():
                status, body = actions.request("library", "library")
                self.assertEqual(status, 200)
                return body["ticket"], body["projects"][0]["ticket"]
            mode, ticket = load()
            self.assertEqual(actions.request("automatic", ticket)[0], 403)
            self.assertEqual(actions.request("review", mode)[0], 403)
            center.skill_mode.assert_not_called()
            mode, ticket = load()
            identity.return_value = "changed"
            self.assertEqual(actions.request("review", ticket)[0], 409)
            run.assert_not_called()
            mode, ticket = load()
            self.assertEqual(actions.request("review", ticket), (200, review.UNAVAILABLE))
            run.assert_called_once_with(self.root)
            self.assertEqual(actions.request("review", ticket)[0], 403)
            center.signature.return_value = "two"
            self.assertEqual(actions.request("automatic", mode)[0], 409)
            center.skill_mode.assert_not_called()
            mode, _ = load()
            center.skill_mode.return_value = {"ok": True}
            self.assertEqual(actions.request("automatic", mode)[0], 200)
            center.skill_mode.assert_called_once_with(True, signature="two")
            self.assertEqual(actions.request("automatic", mode)[0], 403)

    @unittest.skipUnless(shutil.which("git"), "git is needed for the disposable repository")
    def test_real_git_inventory_includes_staged_untracked_and_removed(self):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

        def git(*args):
            subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.hooksPath=" + os.devnull,
                            "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                           cwd=self.root, check=True, env=env, capture_output=True, timeout=10)
        git("init", "-q")
        auth, ui = self.root / "auth.py", self.root / "view.html"
        auth.write_bytes(b"original")
        ui.write_bytes(b"page")
        (self.root / ".gitignore").write_bytes(b"ignored\n")
        git("add", ".")
        git("commit", "-qm", "baseline")
        (self.root / "ignored").write_bytes(b"skip")
        self.assertEqual(review.overview(self.root)["state"], "clean")
        auth.write_bytes(b"index only")
        git("add", "auth.py")
        auth.write_bytes(b"original")
        staged = review.overview(self.root)
        self.assertEqual(staged["changed"], 1)
        ui.unlink()
        (self.root / "package.json").write_bytes(b"PRIVATE_FIXTURE")
        result = review.overview(self.root)
        self.assertNotEqual(result["revision"], staged["revision"])
        self.assertEqual(result["changed"], 3)
        self.assertEqual({item["id"] for item in result["controls"]}, {"dependencies", "permissions", "ui"})
        self.assertNotIn("PRIVATE_FIXTURE", str(result))
        self.assertNotIn("auth.py", str(result))
