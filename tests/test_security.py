import argparse
import io
import json
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from agentbase import security
from agentbase.fs import AgentBaseError

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/security.example.json"


def passing_report():
    value = json.loads(EXAMPLE.read_bytes())
    for stage, result in (
        ("review", "Policy limits preference changes to the editor role."),
        ("regression", "Editor change persisted. Reader update denied and state preserved."),
        ("verification", "Compared fixture snapshots and confirmed assertions for both roles."),
    ):
        value["controls"][0][stage] = {"status": "passed", "evidence": result}
    return value


class SecurityTests(unittest.TestCase):
    def test_example_is_standalone_and_fails_closed_without_running_checks(self):
        parser = argparse.ArgumentParser()
        security.register_parser(parser.add_subparsers(dest="command", required=True))
        args = parser.parse_args(["security", "check", "--file", str(EXAMPLE), "--revision", "fixture-1",
                                  "--require", "PREFS-01", "--require", "MISSING"])
        self.assertEqual(args.command, "security")
        with patch("subprocess.run", side_effect=AssertionError("unexpected command")):
            result = security.run(args)
        self.assertFalse(result["ok"])
        self.assertFalse(result["checks_executed"])
        self.assertFalse(result["revision_mismatch"])
        self.assertEqual(result["missing_required"], 1)
        self.assertEqual(len(result["blockers"]), 3)
        self.assertTrue(all(row["reason"] == "inconclusive" for row in result["blockers"]))

    def test_known_controls_and_revision_are_checked_independently(self):
        report = passing_report()
        self.assertTrue(security.check_report(report, revision="fixture-1", required=["PREFS-01"])["ok"])
        stale = security.check_report(report, revision="fixture-2")
        self.assertFalse(stale["ok"])
        self.assertTrue(stale["revision_mismatch"])
        missing = security.check_report(report, required=["PREFS-01", "OTHER"])
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["missing_required"], 1)

    def test_no_stage_can_override_a_failure_and_evidence_is_not_echoed(self):
        report = passing_report()
        report["controls"].append(deepcopy(report["controls"][0]) | {"id": "PREFS-02"})
        for stage in security.STAGES:
            for status in ("failed", "inconclusive"):
                with self.subTest(stage=stage, status=status):
                    value = deepcopy(report)
                    value["controls"][1][stage] = {"status": status, "evidence": "SYNTHETIC_PRIVATE_VALUE"}
                    result = security.check_report(value)
                    self.assertFalse(result["ok"])
                    self.assertEqual(result["blockers"], [{"index": 1, "stage": stage, "reason": status}])
                    self.assertNotIn("SYNTHETIC_PRIVATE_VALUE", json.dumps(result))

    def test_independent_actor_and_observation_required(self):
        report = passing_report()
        report["actors"]["verification"] = report["actors"]["regression"].upper()
        with self.assertRaisesRegex(AgentBaseError, "distinct"):
            security.check_report(report)
        for source in ("review", "regression"):
            report = passing_report()
            item = report["controls"][0]
            item["verification"]["evidence"] = "   " + item[source]["evidence"].upper().replace(" ", "  ")
            result = security.check_report(report)
            self.assertFalse(result["ok"])
            self.assertEqual(result["blockers"][0]["reason"], "reused_evidence")

    def test_rejects_ambiguous_or_incomplete_controls(self):
        report = passing_report()
        control = report["controls"][0]
        for rows in ([], None, [None], [control, control | {"id": "prefs-01"}],
                     [control | {"extra": 0}], [control | {"id": "../outside"}],
                     [control | {"requirement": "  "}], [control | {"review": {}}],
                     [control | {"review": {"status": [], "evidence": "observation"}}],
                     [control | {"review": {"status": "passed", "evidence": ""}}]):
            with self.subTest(rows=rows), self.assertRaises(AgentBaseError):
                security.check_report(report | {"controls": rows})
        for changes in ({"schema_version": True}, {"scope": None}, {"actors": []}, {"revision": []}, {"unknown": 1}):
            with self.subTest(changes=changes), self.assertRaises(AgentBaseError):
                security.check_report(report | changes)

    def test_invalid_report_bytes_and_duplicate_keys_are_rejected_without_echo(self):
        args = argparse.Namespace(file=EXAMPLE, revision=None, require=None)
        for raw in (b'{"one":{"status":"failed","status":"passed"}}', b'\xff', b'{"PRIVATE":',
                    b'[' * 4000 + b']' * 4000, b' ' * (security.MAX_JSON_BYTES + 1)):
            with patch.object(Path, "open", return_value=io.BytesIO(raw)), self.assertRaises(AgentBaseError) as caught:
                security.run(args)
            self.assertNotIn("PRIVATE", str(caught.exception))
