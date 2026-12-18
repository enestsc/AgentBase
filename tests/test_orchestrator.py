import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from test_security import passing_report
from test_tasks import worker_handoff

from agentbase.adapters import render
from agentbase.brief import task_brief
from agentbase.catalog import roles, skills
from agentbase.cli import main
from agentbase.config import DEFAULT
from agentbase.fs import AgentBaseError, json_text
from agentbase.orchestrator import TRACKS, propose
from agentbase.tasks import PLAN, import_plan, is_writer, load_plan, schedule, transition


class OrchestratorTests(unittest.TestCase):
    def test_each_plan_has_one_writer_and_a_separate_read_only_reviewer(self):
        role_map = {r["id"]: r for r in roles()}
        for mode in TRACKS:
            with self.subTest(mode=mode):
                plan = propose(mode, "A concrete observable result", ["spec.md"], ["output"])
                self.assertEqual(schedule(plan, DEFAULT), [plan["tasks"][0]["id"]])
                writers = [task for task in plan["tasks"] if is_writer(task)]
                self.assertEqual(len(writers), 1)
                self.assertEqual([s["path"] for s in writers[0]["scope"] if s["access"] == "write"], ["output"])
                reviewer = plan["tasks"][-1]
                self.assertEqual(role_map[reviewer["role"]]["access"], "read")
                self.assertIn(writers[0]["id"], reviewer["dependencies"])

    def test_invalid_scopes_and_empty_goals(self):
        for goal, target in ((" ", "tests"), ("Test", "../test"), ("Test", "RULES.md"), ("Test", ".")):
            with self.subTest(target=target), self.assertRaises(AgentBaseError):
                propose("security", goal, ["rules.md"], [target])

    def test_skill_mappings_survive_both_adapters(self):
        generated = render(["codex", "claude"])
        catalog = skills()
        for role, skill in (("frontend-engineer", "frontend-design"), ("frontend-engineer", "interaction-design"),
                            ("design-reviewer", "visual-review"), ("security-reviewer", "security-audit"),
                            ("security-verifier", "verify-security"), ("security-test-engineer", "security-regression"),
                            ("debugger", "systematic-debugging"), ("qa-test-engineer", "test-driven-development"),
                            ("code-reviewer", "verification-before-completion")):
            name = f"agentbase-{skill}"
            for prefix in (".agents", ".claude"):
                self.assertEqual(generated[f"{prefix}/skills/{name}/SKILL.md"], catalog[name])
            self.assertIn(name, generated[f".codex/agents/agentbase-{role}.toml"])
            self.assertIn(name, generated[f".claude/agents/agentbase-{role}.md"])
        self.assertIn("Jesse Vincent", generated[".agentbase/licenses/superpowers.md"])

    def test_preview_cli_and_apply_preserve_nonempty_work(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            root = Path(folder)
            args = ["--project", folder, "orchestrate", "frontend", "--goal", "Readable on mobile",
                    "--read", "spec.md", "--write", "src"]
            self.assertEqual(main(args), 0)
            expected = json.loads(out.getvalue())
            self.assertEqual(list(root.iterdir()), [])
            self.assertEqual(main([*args, "--apply"]), 2)
            self.assertEqual(list(root.iterdir()), [])
            self.assertEqual(main(["--project", folder, "init"]), 0)
            self.assertEqual(main([*args, "--apply"]), 0)
            self.assertEqual(main([*args, "--apply"]), 2)
            self.assertEqual(load_plan(root), expected)

    def test_verifier_cannot_complete_without_successful_matching_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".agentbase").mkdir()
            (root / ".agentbase/config.json").write_text(json_text(DEFAULT), encoding="utf-8")
            active = root / PLAN
            active.write_text(json_text({"schema_version": 1, "tasks": []}), encoding="utf-8")
            import_plan(root, propose("security", "Verify PREFS-01", ["spec.md"], ["tests"]))
            for key in ("security-reviewer", "security-test-engineer", "security-verifier"):
                task_brief(root, key, start=True)
                transition(root, key, "review", handoff=worker_handoff(key))
                if key != "security-verifier":
                    transition(root, key, "completed", evidence=["Fixture checked"])
            before = active.read_bytes()
            path = root / "report.json"
            path.write_text(json_text(passing_report()), encoding="utf-8")
            args = ["--project", folder, "tasks", "transition", "security-verifier", "completed", "--evidence", "Checked fixture"]
            report = ["--security-file", str(path), "--revision", "fixture-1", "--require", "PREFS-01"]
            for flags in ([], report[:-2], [*report, "--require", "OTHER"], [*report, "--revision", "wrong"]):
                with self.subTest(flags=flags), redirect_stderr(io.StringIO()):
                    self.assertEqual(main(args + flags), 2)
                    self.assertEqual(active.read_bytes(), before)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(args + report), 0)
            stored = load_plan(root)["tasks"][-1]
            self.assertEqual(stored["status"], "completed")
            self.assertIn("SHA-256", stored["verification"][-1])
            self.assertNotIn("Editor change persisted", json_text(stored))
