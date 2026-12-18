import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_tasks import plan, task, worker_handoff

from agentbase.brief import task_brief
from agentbase.config import DEFAULT
from agentbase.fs import AgentBaseError, digest, json_text, project_lock
from agentbase.memory import handoff
from agentbase.tasks import PLAN, archive, import_plan, load_plan, schedule_report, transition


def completed(key):
    return task(key) | {"status": "completed", "verification": ["Inspected " + key], "handoff": worker_handoff(key)}


class SchedulingTests(unittest.TestCase):
    def test_longest_chain_first_then_id_with_reasons(self):
        graph = plan(task("a"), task("z"), task("b", ["z"]), task("c", ["b"]), task("d", ["z"]))
        result = schedule_report(graph, DEFAULT, explain=True)
        self.assertEqual(result["ready"], ["z"])
        rows = {row["id"]: row for row in result["decisions"]}
        self.assertEqual(rows["z"]["chain_length"], 3)
        self.assertEqual(rows["a"]["reason"], "capacity")
        self.assertEqual(rows["a"]["waiting_for"], ["z"])
        self.assertEqual(rows["c"]["waiting_for"], ["b"])
        graph["tasks"].reverse()
        self.assertEqual(result, schedule_report(graph, DEFAULT, explain=True))

    def test_writer_waits_for_active_review_and_readers_can_fill_slots(self):
        config = DEFAULT | {"execution": {"mode": "safe-parallel", "max_concurrency": 2}}
        graph = plan(task("review") | {"status": "review", "handoff": worker_handoff("review")},
                     task("a", access="write", role="backend-engineer"), task("b"),
                     task("c") | {"status": "blocked", "blocking_reason": "Missing API key"})
        result = schedule_report(graph, config, explain=True)
        rows = {row["id"]: row for row in result["decisions"]}
        self.assertEqual(result["ready"], ["b"])
        self.assertEqual(rows["a"]["reason"], "writer_exclusion")
        self.assertEqual(rows["review"]["reason"], "holding_claim")
        self.assertEqual(rows["c"]["detail"], "Missing API key")

    def test_deep_chain_is_iterative(self):
        graph = plan(*(task(str(i), [str(i + 1)] if i < 999 else []) for i in range(1000)))
        result = schedule_report(graph, DEFAULT, explain=True)
        self.assertEqual(result["ready"], ["999"])
        self.assertEqual(result["decisions"][0]["chain_length"], 1000)


class BriefTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / PLAN
        self.path.parent.mkdir()
        self.configure()
        self.write(task(path="src"))
        (self.root / "src").mkdir()
        (self.root / "src/api.py").write_text("print('🎯 doğru')", encoding="utf-8")

    def configure(self, **overrides):
        config = DEFAULT | {"context_overrides": overrides}
        (self.path.parent / "config.json").write_text(json_text(config), encoding="utf-8")

    def write(self, *items):
        self.path.write_bytes(json_text(plan(*items)).encode())

    def test_brief_is_read_only_and_only_includes_direct_dependencies(self):
        self.write(completed("unrelated"), completed("parent"), task(deps=["parent"], path="src") | {"inputs": ["src/api.py"]})
        before = self.path.read_bytes()
        result = task_brief(self.root, "contract")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(result["agent"], "agentbase-architect")
        self.assertFalse(result["launches_workers"])
        self.assertNotIn("unrelated", json_text(result))
        self.assertNotIn("context", result)
        parent, = result["dependencies"]
        self.assertEqual(parent["verification"], ["Inspected parent"])
        self.assertEqual(parent["artifacts"], worker_handoff()["artifacts"])
        self.assertNotIn("tests", parent)

    def test_start_claims_only_target_and_never_persists_source(self):
        self.write(task(path="src"), task("other"))
        result = task_brief(self.root, "contract", start=True, paths=["src/api.py", "src/api.py"])
        self.assertEqual(result["task"]["status"], "running")
        self.assertEqual(len(result["context"]["files"]), 1)
        self.assertIn("🎯", result["context"]["files"][0]["text"])
        self.assertNotIn("🎯", self.path.read_text(encoding="utf-8"))
        self.assertEqual(load_plan(self.root)["tasks"][1]["status"], "pending")
        for key in ("contract", "other", "unknown"):
            with self.subTest(key=key), self.assertRaises(AgentBaseError):
                task_brief(self.root, key, start=True)

    def test_lock_and_unmet_dependencies_keep_state(self):
        self.write(task("first"), task(deps=["first"]))
        before = self.path.read_bytes()
        with project_lock(self.root), self.assertRaisesRegex(AgentBaseError, "writer active"):
            task_brief(self.root, "first", start=True)
        with self.assertRaisesRegex(AgentBaseError, "dependencies"):
            task_brief(self.root, "contract", start=True)
        self.assertEqual(self.path.read_bytes(), before)

    def test_unsafe_missing_or_excluded_context_never_claims(self):
        (self.root / "src/.env").write_bytes(b"secret")
        before = self.path.read_bytes()
        for name in ("../app", "SRC/api.py", "src2/api.py", "src/missing.py", "src/.env", "src/.Git/config"):
            with self.subTest(name=name), self.assertRaises(AgentBaseError):
                task_brief(self.root, "contract", start=True, paths=[name])
            self.assertEqual(self.path.read_bytes(), before)

    def test_brief_budget_counts_serialized_utf8_and_never_truncates_contract(self):
        before = self.path.read_bytes()
        result = task_brief(self.root, "contract", paths=["src/api.py"])
        cap = len(json_text(result).encode())
        self.configure(max_document_bytes=cap)
        self.assertEqual(task_brief(self.root, "contract", paths=["src/api.py"]), result)
        self.configure(max_document_bytes=cap - 1)
        with self.assertRaisesRegex(AgentBaseError, "budget"):
            task_brief(self.root, "contract", start=True, paths=["src/api.py"])
        self.assertEqual(self.path.read_bytes(), before)

    def test_dependency_overflow_keeps_ids_and_marks_omissions(self):
        parent = completed("older")
        del parent["handoff"]
        self.write(parent, task(deps=["older"]))
        self.assertTrue(task_brief(self.root, "contract")["dependencies"][0]["legacy_without_handoff"])
        self.configure(max_document_bytes=1800)
        self.write(parent | {"verification": ["x" * 2500]}, task(deps=["older"]))
        result = task_brief(self.root, "contract")
        self.assertIn("tasks show --id", result["omitted"])
        self.assertEqual(result["dependencies"], [{"id": "older", "status": "completed"}])
        self.assertLessEqual(len(json_text(result).encode()), 1800)

    def test_reject_imported_evidence_and_require_fresh_completion(self):
        self.write()
        with self.assertRaisesRegex(AgentBaseError, "verification"):
            import_plan(self.root, plan(task() | {"verification": ["Pre-filled"]}))
        import_plan(self.root, plan(task()))
        task_brief(self.root, "contract", start=True)
        transition(self.root, "contract", "review", handoff=worker_handoff(), evidence=["Earlier"])
        with self.assertRaisesRegex(AgentBaseError, "fresh"):
            transition(self.root, "contract", "completed")
        self.assertEqual(load_plan(self.root)["tasks"][0]["status"], "review")

    def test_resume_prioritizes_live_claims_and_blockers_before_history(self):
        self.configure(max_handoff_chars=800)
        self.write(completed("old") | {"verification": ["x" * 2000]},
                   task("waiting"), task("live") | {"status": "running"},
                   task("stuck") | {"status": "blocked", "blocking_reason": "Missing contract"})
        result = handoff(self.root)
        self.assertIn("Active claims: live", result)
        self.assertIn("Missing contract", result)
        self.assertIn("omitted material", result)
        self.assertLessEqual(len(result), 800)
        self.write(task("a"), task("z"), task("b", ["z"]))
        self.assertIn("Suggested batch: z", handoff(self.root))

    def test_plan_size_guard_before_write(self):
        before = self.path.read_bytes()
        with patch("agentbase.tasks.MAX_JSON_BYTES", len(before)), self.assertRaisesRegex(AgentBaseError, "4 MB"):
            transition(self.root, "contract", "blocked", reason="x" * 100)
        self.assertEqual(self.path.read_bytes(), before)

    def test_archive_preserves_bytes_and_allows_new_milestone(self):
        self.path.write_bytes(json.dumps(plan(completed("done"))).encode() + b"\r\n")
        before = self.path.read_bytes()
        preview = archive(self.root, dry_run=True)
        dest = self.root / preview["archive"]
        self.assertFalse(dest.exists())
        self.assertEqual(self.path.read_bytes(), before)
        self.assertIn(digest(before), dest.name)
        self.assertEqual(archive(self.root)["archive"], preview["archive"])
        self.assertEqual(dest.read_bytes(), before)
        self.assertEqual(load_plan(self.root), plan())
        import_plan(self.root, plan(task("next")))
        self.assertEqual(load_plan(self.root)["tasks"][0]["id"], "next")

    def test_archive_refuses_incomplete_empty_or_conflicting_plans(self):
        for items in ((), (task(),), (completed("done"), task())):
            self.write(*items)
            with self.assertRaisesRegex(AgentBaseError, "fully completed"):
                archive(self.root)
        self.write(completed("done"))
        before = self.path.read_bytes()
        dest = self.root / archive(self.root, dry_run=True)["archive"]
        dest.parent.mkdir()
        dest.write_bytes(b"preserve")
        with self.assertRaisesRegex(AgentBaseError, "collision"):
            archive(self.root)
        self.assertEqual(dest.read_bytes(), b"preserve")
        self.assertEqual(self.path.read_bytes(), before)
        dest.write_bytes(before)
        archive(self.root)
        self.assertEqual(dest.read_bytes(), before)
        self.assertEqual(load_plan(self.root), plan())
