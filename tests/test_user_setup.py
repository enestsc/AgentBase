import io
import tempfile
import tomllib
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from agentbase.catalog import roles, skills
from scripts import office_launcher, stage_user


class UserSetupTests(unittest.TestCase):
    def test_global_roles_and_skills_do_not_pin_models_or_overwrite(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            target = Path(temp) / "preview"
            stage_user.stage(target)
            for provider in [".agents", ".claude"]:
                installed = {file.parent.name for file in (target/provider/"skills").glob("*/SKILL.md")}
                self.assertEqual(installed, set(skills()))
            for role in roles():
                name = "agentbase-" + role["id"]
                config = tomllib.loads((target/".codex/agents"/(name+".toml")).read_text(encoding="utf-8"))
                self.assertNotIn("model", config)
                body = (target/".claude/agents"/(name+".md")).read_text(encoding="utf-8")
                self.assertNotIn("\nmodel:", body)
            self.assertFalse((target/".agentbase").exists())
            with self.assertRaises(FileExistsError):
                stage_user.stage(target)

    def test_upstream_is_explicit_only_and_keeps_license(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("skills/example/SKILL.md", "---\r\nname: example\r\n---\r\nExample")
            archive.writestr("skills/example/references/use.md", "Example")
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            root = Path(temp)
            with patch("subprocess.check_output", side_effect=[stream.getvalue(), b"MIT example"]):
                stage_user.upstream(root, root, "test/example", "123", {"example"})
            codex = root/".agents/skills/example"
            self.assertIn("allow_implicit_invocation: false", (codex/"agents/openai.yaml").read_text())
            self.assertIn("MIT example", (codex/"UPSTREAM.txt").read_text())
            self.assertIn("disable-model-invocation: true", (root/".claude/skills/example/SKILL.md").read_text())
            self.assertEqual((codex/"references/use.md").read_text(), "Example")

    def test_launcher_reuses_existing_server_and_rejects_wrong_content(self):
        with patch.object(office_launcher, "running", return_value=True), patch("subprocess.Popen") as spawn:
            office_launcher.launch()
            spawn.assert_not_called()
        with patch.object(office_launcher, "HTTPConnection") as connect, patch("subprocess.Popen") as spawn:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b"other application"
            with self.assertRaises(RuntimeError):
                office_launcher.launch()
            spawn.assert_not_called()
