"""Offline validation of declared security controls. Never run checks from a report."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from .fs import MAX_JSON_BYTES, AgentBaseError, digest, json_text
from .review import overview

STAGES = ("review", "regression", "verification")
STATUSES = ("passed", "failed", "inconclusive")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")


def register_parser(commands) -> None:
    security = commands.add_parser("security", help="Check recorded defensive evidence offline")
    actions = security.add_subparsers(dest="security_command", required=True)
    skills = actions.add_parser("skills", help="Verify user-wide skills and agents against the packaged SHA-256 lock")
    skills.add_argument("--provider", choices=("codex", "claude", "both"), default="both")
    skills.add_argument("--with-upstream", action="store_true", help="Also require the 23 pinned optional skills")
    review = actions.add_parser("review", help="Map local working tree changes to defensive controls")
    review.add_argument("--base", default="HEAD")
    review.add_argument("--report", type=Path, help="Check independently recorded evidence for this exact scope")
    review.add_argument("--template", action="store_true", help="Return a JSON evidence template for completion")
    check = actions.add_parser("check", help="Validate a control report without executing any checks")
    check.add_argument("--file", type=Path, required=True)
    check.add_argument("--revision", help="Require an exact revision ID from a trusted source")
    check.add_argument("--require", metavar="ID", action="append", help="Require this control ID, repeatable")


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    # A duplicate JSON key could silently replace a failed observation with a pass.
    result = dict(pairs)
    if len(result) != len(pairs):
        raise AgentBaseError("Security report contains duplicate JSON keys.")
    return result


def _read_report(path: Path) -> dict:
    if not path.is_file() or path.is_symlink():
        raise AgentBaseError("Provide a regular security report file.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_JSON_BYTES + 1)
    if len(raw) > MAX_JSON_BYTES:
        raise AgentBaseError("Security report exceeds 4 MB.")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except AgentBaseError:
        raise
    except (ValueError, RecursionError) as exc:
        raise AgentBaseError("Malformed UTF-8 JSON security report.") from exc


def _fields(value: object, fields: set[str], label: str) -> None:
    if not isinstance(value, dict) or set(value) != fields:
        raise AgentBaseError(f"{label} requires exactly these fields: {', '.join(sorted(fields))}.")


def _identifier(value: object, label: str) -> str:
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise AgentBaseError(f"{label} must be a portable ID (1..80 letters, digits, dots, underscores or hyphens).")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2000:
        raise AgentBaseError(f"{label} requires nonempty text of at most 2000 characters.")
    return " ".join(value.casefold().split())


def check_report(report: dict, *, revision: str | None = None, required: list[str] | None = None) -> dict:
    """Validate the record, exposing only positions and fixed labels to keep evidence out of logs."""
    _fields(report, {"schema_version", "scope", "revision", "actors", "controls"}, "Report")
    if type(report["schema_version"]) is not int or report["schema_version"] != 1:
        raise AgentBaseError("Security report requires schema_version 1.")
    _text(report["scope"], "scope")
    recorded = _identifier(report["revision"], "revision")
    stale = revision is not None and _identifier(revision, "--revision") != recorded
    expected = {_identifier(item, "--require") for item in required or []}
    _fields(report["actors"], set(STAGES), "actors")
    actors = [_identifier(report["actors"][stage], f"actors.{stage}").casefold() for stage in STAGES]
    if len(set(actors)) != len(STAGES):
        raise AgentBaseError("Review, regression and independent verification need distinct actor IDs.")

    controls = report["controls"]
    if not isinstance(controls, list) or not 1 <= len(controls) <= 1000:
        raise AgentBaseError("Security report requires 1..1000 controls.")
    seen = set()
    blockers = []
    for index, control in enumerate(controls):
        label = f"controls[{index}]"
        _fields(control, {"id", "requirement", *STAGES}, label)
        key = _identifier(control["id"], f"{label}.id")
        if key.casefold() in seen:
            raise AgentBaseError(f"{label} has a duplicate control ID.")
        seen.add(key.casefold())
        expected.discard(key)
        _text(control["requirement"], f"{label}.requirement")
        observations = {}
        for stage in STAGES:
            item = control[stage]
            _fields(item, {"status", "evidence"}, f"{label}.{stage}")
            if item["status"] not in STATUSES:
                raise AgentBaseError(f"{label}.{stage}.status must be passed, failed or inconclusive.")
            observations[stage] = _text(item["evidence"], f"{label}.{stage}.evidence")
            if item["status"] != "passed":
                blockers.append({"index": index, "stage": stage, "reason": item["status"]})
        if (control["verification"]["status"] == "passed" and
                observations["verification"] in (observations["review"], observations["regression"])):
            blockers.append({"index": index, "stage": "verification", "reason": "reused_evidence"})
    return {
        "ok": not (blockers or expected or stale),
        "controls": len(controls),
        "blockers": blockers,
        "missing_required": len(expected),
        "revision_mismatch": stale,
        "checks_executed": False,
        "limitations": "Only declared evidence was checked. Actor identities, coverage and results are not authenticated.",
    }


def run(args: argparse.Namespace) -> dict:
    if getattr(args, "security_command", None) == "review":
        summary = overview(args.project.resolve(), args.base)
        controls = summary["controls"]
        if args.template:
            if not controls or args.report:
                raise AgentBaseError("Choose a changed scope and supply --template alone.")
            return {"schema_version": 1, "revision": summary["revision"], "scope": "Working tree",
                    "actors": {stage: "" for stage in STAGES},
                    "controls": [{"id": row["id"], "requirement": row["allowed"] + " " + row["denied"],
                                  **{stage: {"status": "inconclusive", "evidence": ""} for stage in STAGES}}
                                 for row in controls]}
        if args.report:
            if not controls:
                raise AgentBaseError("No reviewable changes for this evidence.")
            report = _read_report(args.report)
            proof = check_report(report, revision=summary["revision"],
                                 required=[row["id"] for row in controls])
            requirements = {row["id"]: row["allowed"] + " " + row["denied"] for row in controls}
            if any(row["requirement"] != requirements.get(row["id"]) for row in report["controls"]):
                proof["blockers"].append({"reason": "scope_mismatch"})
                proof["ok"] = False
            summary.update(evidence=proof, ok=proof["ok"])
        return summary | {"checks_executed": False, "ok": summary.get("ok", summary["state"] != "unavailable")}
    if getattr(args, "security_command", None) == "skills":
        from .integrity import verify
        return verify(Path.home(), args.provider, args.with_upstream)
    return check_report(_read_report(args.file), revision=args.revision, required=args.require)


def acceptance(path: Path | None, revision: str | None, required: list[str] | None) -> str:
    if not path or not revision or not required:
        raise AgentBaseError("Security verification requires --security-file, --revision and at least one --require control ID.")
    report = _read_report(path)
    if not check_report(report, revision=revision, required=required)["ok"]:
        raise AgentBaseError("Security evidence blocked. Inspect agentbase security check with the same revision and controls.")
    return f"Security evidence revision {revision}, required {', '.join(required)}, normalized SHA-256 {digest(json_text(report))}"
