"""Security center checks use temporary project data, without services or model calls."""

import hashlib
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from agentbase import cli, security

PRIVATE = "PRIVATE_FIXTURE"


def ls_tree(files):
    rows = []
    for path, body in sorted(files.items()):
        blob = b"blob %d\x00" % len(body) + body
        git_id = hashlib.sha1(blob, usedforsecurity=False).hexdigest().encode()
        rows.append(b"100644 blob " + git_id + b"\t" + path.encode() + b"\x00")
    return b"".join(rows)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / PRIVATE
        self.root.mkdir()
        self.write(".agentbase/tasks.json", b'{"schema_version":1,"tasks":[]}')
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("Unexpected process")))

    def write(self, name, body):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def baseline(self):
        # A synthetic Git tree, with real temporary working files but no Git processes or configuration.
        (self.root / ".git").mkdir()
        self.tree = ls_tree(self.snapshot())
        self.enterContext(patch("agentbase.review._git", side_effect=self.fake_git))

    def fake_git(self, root, *args):
        self.assertEqual(root.resolve(), self.root)
        if "rev-parse" in args:
            return b"1" * 40 + b"\n"
        if "ls-tree" in args:
            return self.tree
        if "ls-files" in args:
            if "--stage" in args:
                return b"".join(entry.replace(b" blob ", b" ").replace(b"\t", b" 0\t", 1) + b"\0"
                                for entry in self.tree.split(b"\0") if entry)
            return b"".join(name.encode() + b"\x00" for name in sorted(self.snapshot()))
        self.fail("Unexpected Git operation")

    def overview(self):
        before = self.snapshot()
        result = security.overview(self.root)
        self.assertNotIn(PRIVATE, json.dumps(result))
        self.assertEqual(self.snapshot(), before)
        return result

    def test_missing_source_is_unavailable_and_never_a_clean_review(self):
        result = self.overview()
        self.assertEqual(result["state"], "unavailable")
        self.assertEqual(result["changed"], 0)
        self.assertEqual(result["controls"], [])

    def test_changes_are_classified_without_revealing_names_contents_or_paths(self):
        self.write("src/permissions.py", b"initial\n")
        self.write("package.json", b"{}\n")
        self.baseline()
        result = self.overview()
        self.assertEqual(result["state"], "clean")
        self.assertEqual(result["changed"], 0)
        self.assertEqual(result["controls"], [])
        (self.root / "package.json").unlink()
        for name in ("src/permissions.py", ".env", ".github/workflows/ci.yml", "src/telemetry.py", f"{PRIVATE}/page.tsx"):
            self.write(name, PRIVATE.encode() + b"\n")
        result = self.overview()
        self.assertEqual(result["state"], "review")
        self.assertEqual(result["changed"], 6)
        controls = result["controls"]
        ids = {item["id"] for item in controls}
        self.assertTrue({"permissions", "config", "dependencies", "workflow", "privacy", "ui"} <= ids)
        self.assertEqual(len(ids), len(controls))
        for item in controls:
            for field in ("title", "allowed", "denied"):
                self.assertTrue(item[field].strip())
            self.assertNotEqual(item["allowed"], item["denied"])
        self.assertNotIn("src/permissions.py", json.dumps(result))

    def test_unrecognized_changes_are_never_silently_classified_as_clean(self):
        self.baseline()
        self.write(f"{PRIVATE}.custom", b"example")
        result = self.overview()
        self.assertEqual(result["state"], "review")
        self.assertIn("integrity", [item["id"] for item in result["controls"]])

    def test_unreadable_source_is_unavailable_without_error_details(self):
        self.baseline()
        with patch("agentbase.review._git", side_effect=OSError(PRIVATE)):
            result = self.overview()
        self.assertEqual(result["state"], "unavailable")
        self.assertEqual(result["controls"], [])

    def test_unsupported_tree_does_not_look_clean(self):
        self.baseline()
        self.tree += b"160000 commit " + b"2" * 40 + b"\tPRIVATE_FIXTURE\x00"
        self.assertEqual(self.overview()["state"], "unavailable")

    def run_review(self, *args, expected=0):
        before = self.snapshot()
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["--project", str(self.root), "security", "review", "--base", "HEAD", *args])
        self.assertNotIn(PRIVATE, out.getvalue() + err.getvalue())
        self.assertEqual(code, expected)
        self.assertEqual(self.snapshot(), before)
        return json.loads(out.getvalue())

    def test_cli_uses_selected_project_without_exposing_changed_data(self):
        self.baseline()
        self.write("package.json", PRIVATE.encode())
        result = self.run_review()
        self.assertEqual(result["state"], "review")
        self.assertEqual(result["changed"], 1)
        self.assertEqual(["dependencies"], [c["id"] for c in result["controls"]])
        self.assertFalse(result["checks_executed"])

    def test_proof_requires_matching_contents_and_all_selected_controls(self):
        self.baseline()
        self.write("src/permissions.py", b"first")
        self.write("page.tsx", b"view")
        report = self.run_review("--template")
        self.assertEqual({c["id"] for c in report["controls"]}, {"permissions", "ui"})
        for stage in security.STAGES:
            report["actors"][stage] = f"synthetic-{stage}"
            for item in report["controls"]:
                self.assertEqual(item[stage]["status"], "inconclusive")
                item[stage] = {"status": "passed", "evidence": f"{PRIVATE} {stage} {item['id']}"}

        # Evidence is external to the working tree it describes.
        path = self.root.parent / "observations.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        verified = self.run_review("--report", str(path))["evidence"]
        self.assertTrue(verified["ok"])
        self.assertFalse(verified["checks_executed"])

        path.write_text(json.dumps(report | {"controls": report["controls"][:1]}), encoding="utf-8")
        partial = self.run_review("--report", str(path), expected=1)["evidence"]
        self.assertFalse(partial["ok"])
        self.assertEqual(partial["missing_required"], 1)
        original = report["controls"][0]["requirement"]
        report["controls"][0]["requirement"] = "unrelated"
        path.write_text(json.dumps(report), encoding="utf-8")
        mismatch = self.run_review("--report", str(path), expected=1)["evidence"]
        self.assertIn({"reason": "scope_mismatch"}, mismatch["blockers"])
        report["controls"][0]["requirement"] = original
        path.write_text(json.dumps(report), encoding="utf-8")
        self.write("src/permissions.py", b"other")
        stale = self.run_review("--report", str(path), expected=1)["evidence"]
        self.assertFalse(stale["ok"])
        self.assertTrue(stale["revision_mismatch"])
