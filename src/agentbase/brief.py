"""Bounded, provider-independent work orders for one task at a time."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path

from .catalog import roles
from .config import limits, load_config
from .context import EXCLUDED_DIRS, retrieve
from .fs import AgentBaseError, confined, json_text, project_lock, relative
from .install import MANIFEST, load_manifest
from .tasks import load_plan, save_plan, validate_plan


def scoped_context(root: Path, task: dict, paths: list[str], config: dict) -> dict:
    scopes = [relative(item["path"], root_scope=True) for item in task["scope"]]
    for path in paths:
        name = relative(path)
        # Compare exact components even on a case-insensitive host. A plan can move between hosts.
        if not any(scope == "." or name == scope or name.startswith(scope + "/") for scope in scopes):
            raise AgentBaseError(f"Outside task scope: {name}")
        if any(part.casefold() in EXCLUDED_DIRS for part in name.split("/")):
            raise AgentBaseError(f"Excluded context path: {name}")
    context = retrieve(root, paths, config)
    for skip in context["skipped"]:
        if skip["reason"] not in ("duplicate path", "duplicate content"):
            raise AgentBaseError(f"Cannot attach {skip['path']}: {skip['reason']}")
    return context


def build_brief(root: Path, task: dict, by_id: dict, config: dict, paths: list[str]) -> dict:
    role = next(item for item in roles() if item["id"] == task["role"])
    budget = limits(config)
    dependencies = []
    for key in task["dependencies"]:
        parent = by_id[key]
        summary = {"id": key, "status": parent["status"]}
        if parent["status"] == "completed":
            summary["verification"] = parent["verification"]
            if "handoff" in parent:
                for field in ("result", "decisions", "risks", "artifacts"):
                    summary[field] = parent["handoff"][field]
            else:
                summary["legacy_without_handoff"] = True
        dependencies.append(summary)
    result = {
        "schema_version": 1,
        "task": {key: value for key, value in task.items() if key not in ("handoff", "dependencies")},
        "agent": "agentbase-" + role["id"],
        "role_file": f".agentbase/roles/{role['id']}.md",
        "skills_on_demand": role["skills"],
        "policy": ".agentbase/policy.md",
        "max_handoff_chars": budget["max_handoff_chars"],
        "launches_workers": False,
        "dependencies": dependencies,
    }
    if confined(root, MANIFEST).is_file() and load_manifest(root).get("layout") == "shared":
        del result["role_file"]
        result["role_command"] = "agentbase roles --role " + role["id"]
        if config["model_policy"] == "role":
            result["model_recommendations"] = {
                p: v for p, v in role["model_recommendations"].items() if p in config["providers"]}
    # Inputs are descriptive, never implicit permission to open a file.
    if paths:
        result["context"] = scoped_context(root, task, paths, config)
    cap = budget["max_document_bytes"]
    if len(json_text(result).encode("utf-8")) > cap:
        # Keep the complete task contract. Never truncate acceptance criteria or source text.
        if dependencies:
            result["dependencies"] = [{"id": dep["id"], "status": dep["status"]} for dep in dependencies]
            result["omitted"] = "Dependency details exceed budget. Retrieve selectively with agentbase tasks show --id ID."
        if len(json_text(result).encode("utf-8")) > cap:
            raise AgentBaseError("Brief exceeds context budget. Request fewer files, split the task or raise the profile.")
    return result


def task_brief(root: Path, task_id: str, *, start: bool = False, paths: list[str] | None = None) -> dict:
    with project_lock(root) if start else nullcontext():
        config = load_config(root)
        plan = load_plan(root, config)
        by_id = {item["id"]: item for item in plan["tasks"]}
        if task_id not in by_id:
            raise AgentBaseError(f"Unknown task: {task_id}")
        task = by_id[task_id]
        if start:
            if task["status"] not in ("pending", "ready"):
                raise AgentBaseError(f"{task_id}: start requires pending or ready, found {task['status']}.")
            # Collapse pending -> ready -> running into one write under the same claim checks.
            task.update(status="running", verification=[], blocking_reason="")
            validate_plan(plan, config)
        result = build_brief(root, task, by_id, config, paths or [])
        if start:
            save_plan(root, plan)
        return result
