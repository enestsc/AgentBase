"""Validated DAG state, deterministic scheduling and cooperative ownership claims."""

from __future__ import annotations

import re
from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
from itertools import combinations
from pathlib import Path

from .catalog import explainer, roles
from .config import DEFAULT, limits, load_config
from .fs import MAX_JSON_BYTES, AgentBaseError, batch_write, confined, digest, json_text, project_lock, read_json, relative
from .security import acceptance

PLAN = ".agentbase/tasks.json"
ACTIVE = {"running", "review"}
TRANSITIONS = {
    "pending": {"ready", "blocked"}, "ready": {"running", "blocked"},
    "running": {"review", "blocked", "failed"},
    "review": {"completed", "running", "blocked", "failed"},
    "blocked": {"pending"}, "failed": {"pending"}, "completed": set(),
}
TASK_FIELDS = {"id", "description", "role", "dependencies", "inputs", "outputs", "scope",
               "resources", "acceptance", "status", "verification", "blocking_reason"}
HANDOFF_FIELDS = {"schema_version", "task_id", "result", "changed_files", "decisions",
                  "tests", "failures", "risks", "artifacts"}


def string_list(value: object, label: str, *, nonempty: bool = False) -> None:
    if (not isinstance(value, list) or (nonempty and not value) or
            any(not isinstance(s, str) or not s.strip() for s in value)):
        raise AgentBaseError(f"{label} must be {'a nonempty' if nonempty else 'a'} string list.")


def claims(task: dict) -> list[tuple[str, str, str]]:
    return [("file", relative(s["path"], root_scope=True).casefold(), s["access"]) for s in task["scope"]] + [
        ("resource", s["name"].casefold(), s["access"]) for s in task["resources"]]


def overlap(a: str, b: str) -> bool:
    return a == "." or b == "." or a == b or a.startswith(b + "/") or b.startswith(a + "/")


def conflicts(a: dict, b: dict) -> list[str]:
    return sorted({f"{kind}:{left} <> {right}" for kind, left, access in claims(a)
                   for kind2, right, access2 in claims(b)
                   if kind == kind2 and "write" in (access, access2) and
                   (overlap(left, right) if kind == "file" else left == right)})


def is_writer(task: dict) -> bool:
    return any(item["access"] == "write" for group in ("scope", "resources") for item in task[group])


def compatible(a: dict, b: dict) -> bool:
    # All writers serialize. Two readers cannot conflict, so avoid a quadratic path comparison.
    return not is_writer(a) and not is_writer(b)


def validate_handoff(value: dict, task: dict, config: dict | None = None, *, completed: bool = False) -> dict:
    if not isinstance(value, dict) or set(value) != HANDOFF_FIELDS or type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise AgentBaseError("Handoff requires schema_version 1 and fields: " + ", ".join(sorted(HANDOFF_FIELDS)))
    if value["task_id"] != task["id"]:
        raise AgentBaseError("Handoff task_id does not match the target task.")
    if not isinstance(value["result"], str) or not value["result"].strip():
        raise AgentBaseError("Handoff result must describe the observed outcome.")
    for field in ("changed_files", "decisions", "failures", "risks", "artifacts"):
        string_list(value[field], "handoff." + field)
    seen = set()
    for name in value["changed_files"]:
        name = relative(name).casefold()
        if name in seen:
            raise AgentBaseError("Duplicate changed file in handoff.")
        seen.add(name)
        if not any(access == "write" and (scope == "." or name == scope or name.startswith(scope + "/"))
                   for kind, scope, access in claims(task) if kind == "file"):
            raise AgentBaseError("Handoff changed file is outside the task's write scope.")
    if not isinstance(value["tests"], list) or not value["tests"]:
        raise AgentBaseError("Handoff tests must include observations or explicit not-run checks.")
    for check in value["tests"]:
        if (not isinstance(check, dict) or set(check) != {"command", "status", "outcome"}
                or not isinstance(check["status"], str) or check["status"] not in {"passed", "failed", "not-run"}
                or any(not isinstance(check[key], str) or not check[key].strip() for key in ("command", "outcome"))):
            raise AgentBaseError("Each handoff test needs command, status (passed/failed/not-run), and observed outcome or reason.")
    if completed and (value["failures"] or any(check["status"] == "failed" for check in value["tests"])
                      or not any(check["status"] == "passed" for check in value["tests"])):
        raise AgentBaseError("Completion handoff needs an observed passed check and no unresolved failures.")
    if len(json_text(value)) > limits(config or DEFAULT)["max_handoff_chars"]:
        raise AgentBaseError("Handoff exceeds the configured character budget; reference concise artifacts.")
    return deepcopy(value)


def chain_lengths(by_id: dict) -> dict[str, int]:
    """Longest downstream chain including each task, counting tasks, not time."""
    graph = {key: task["dependencies"] for key, task in by_id.items()}
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise AgentBaseError("Circular task dependencies detected.") from exc
    lengths = dict.fromkeys(by_id, 1)
    for key in reversed(order):
        for dependency in graph[key]:
            lengths[dependency] = max(lengths[dependency], lengths[key] + 1)
    return lengths


def _validate_graph(value: dict, config: dict | None) -> dict[str, int]:
    if (not isinstance(value, dict) or set(value) != {"schema_version", "tasks"} or type(value["schema_version"]) is not int
            or value["schema_version"] != 1 or not isinstance(value["tasks"], list)):
        raise AgentBaseError("Task plan requires schema_version 1 and tasks array.")
    tasks = value["tasks"]
    if len(tasks) > 1000:
        raise AgentBaseError("Task plan exceeds 1000 tasks; archive a completed milestone first.")
    role_map = {r["id"]: r for r in roles() + [explainer()]}
    by_id = {}
    for task in tasks:
        if not isinstance(task, dict) or set(task) not in (TASK_FIELDS, TASK_FIELDS | {"handoff"}):
            raise AgentBaseError(f"Each task needs exactly these fields: {', '.join(sorted(TASK_FIELDS))}")
        task_id = task["id"]
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", task_id):
            raise AgentBaseError("Task ID must be a portable identifier (1..64 characters).")
        if task_id in by_id:
            raise AgentBaseError(f"Duplicate task ID: {task_id}")
        by_id[task_id] = task
        if not isinstance(task["description"], str) or not task["description"].strip():
            raise AgentBaseError(f"{task_id}: description required.")
        if not isinstance(task["role"], str) or task["role"] not in role_map:
            raise AgentBaseError(f"{task_id}: unknown role.")
        if not isinstance(task["status"], str) or task["status"] not in TRANSITIONS:
            raise AgentBaseError(f"{task_id}: invalid status.")
        for field in ("dependencies", "inputs", "outputs", "acceptance", "verification"):
            string_list(task[field], f"{task_id}.{field}", nonempty=field in ("inputs", "outputs", "acceptance"))
        if len(set(task["dependencies"])) != len(task["dependencies"]):
            raise AgentBaseError(f"{task_id}: duplicate dependency.")
        if not isinstance(task["blocking_reason"], str):
            raise AgentBaseError(f"{task_id}: blocking_reason must be a string.")
        if task["status"] in ("blocked", "failed") and not task["blocking_reason"].strip():
            raise AgentBaseError(f"{task_id}: blocked/failed state requires a reason.")
        if task["status"] == "completed" and not task["verification"]:
            raise AgentBaseError(f"{task_id}: completion requires observed verification evidence.")
        for field, key in (("scope", "path"), ("resources", "name")):
            if not isinstance(task[field], list) or (field == "scope" and not task[field]):
                raise AgentBaseError(f"{task_id}: scope must be nonempty; resources must be an array.")
            seen = set()
            for claim in task[field]:
                if (not isinstance(claim, dict) or set(claim) != {key, "access"} or
                        claim["access"] not in ("read", "write") or
                        not isinstance(claim[key], str) or not claim[key].strip()):
                    raise AgentBaseError(f"{task_id}: invalid {field} claim.")
                name = relative(claim[key], root_scope=True) if key == "path" else claim[key]
                if name.casefold() in seen:
                    raise AgentBaseError(f"{task_id}: duplicate {field} claim.")
                seen.add(name.casefold())
        if role_map[task["role"]]["access"] == "read" and is_writer(task):
            raise AgentBaseError(f"{task_id}: read-only role cannot own write claims.")
        if "handoff" in task:
            if task["status"] not in {"review", "completed"}:
                raise AgentBaseError("Stored handoffs belong only to review/completed tasks.")
            validate_handoff(task["handoff"], task, config, completed=task["status"] == "completed")
    for task in tasks:
        if any(dep not in by_id for dep in task["dependencies"]):
            raise AgentBaseError(f"{task['id']}: dependency does not exist.")
    lengths = chain_lengths(by_id)
    for task in tasks:
        if task["status"] in {"ready", "running", "review", "completed"} and not dependencies_done(task, by_id):
            raise AgentBaseError(f"{task['id']}: dependencies are not completed.")
    active = [task for task in tasks if task["status"] in ACTIVE]
    if config and len(active) > config["execution"]["max_concurrency"]:
        raise AgentBaseError("Active tasks exceed configured concurrency.")
    for a, b in combinations(active, 2):
        if not compatible(a, b):
            raise AgentBaseError(f"Incompatible active claims: {a['id']} and {b['id']} ({conflicts(a, b) or 'writers are serialized'}).")
    return lengths


def validate_plan(value: dict, config: dict | None = None) -> dict:
    _validate_graph(value, config)
    return deepcopy(value)


def dependencies_done(task: dict, by_id: dict) -> bool:
    return all(by_id[dep]["status"] == "completed" for dep in task["dependencies"])


def load_plan(root: Path, config: dict | None = None) -> dict:
    plan = read_json(confined(root, PLAN))
    _validate_graph(plan, config or load_config(root))
    return plan


def schedule_report(plan: dict, config: dict, *, explain: bool = False) -> dict:
    lengths = _validate_graph(plan, config)
    tasks = plan["tasks"]
    by_id = {task["id"]: task for task in tasks}
    selected = sorted(task["id"] for task in tasks if task["status"] in ACTIVE)
    capacity = config["execution"]["max_concurrency"]
    ready, decisions = [], []
    for key in sorted(by_id, key=lambda k: (-lengths[k], k)):
        task = by_id[key]
        status = task["status"]
        if status == "completed":
            continue
        row = {"id": key, "status": status, "chain_length": lengths[key]}
        if status in ACTIVE:
            row.update(reason="holding_claim")
        elif status in ("blocked", "failed"):
            row.update(reason="needs_retry", detail=task["blocking_reason"])
        elif waiting := [dep for dep in task["dependencies"] if by_id[dep]["status"] != "completed"]:
            row.update(reason="dependencies", waiting_for=waiting)
        elif len(selected) >= capacity:
            row.update(reason="capacity", waiting_for=selected.copy())
        elif busy := [other for other in selected if not compatible(task, by_id[other])]:
            row.update(reason="writer_exclusion", waiting_for=busy)
        else:
            ready.append(key)
            selected.append(key)
            row.update(reason="selected")
        if explain:
            decisions.append(row)
        elif len(selected) >= capacity:
            break
    result = {"ready": ready, "launches_workers": False}
    if explain:
        result.update(max_concurrency=capacity, decisions=decisions)
    return result


def schedule(plan: dict, config: dict) -> list[str]:
    return schedule_report(plan, config)["ready"]


def save_plan(root: Path, plan: dict) -> None:
    # Pretty printing and new evidence can make an otherwise readable plan impossible to reopen.
    body = json_text(plan)
    if len(body.encode("utf-8")) > MAX_JSON_BYTES:
        raise AgentBaseError("Task plan would exceed 4 MB. Use shorter artifact references or smaller milestones.")
    batch_write(root, {PLAN: body})


def archive(root: Path, *, dry_run: bool = False) -> dict:
    with project_lock(root):
        plan = load_plan(root)
        if not plan["tasks"] or any(task["status"] != "completed" for task in plan["tasks"]):
            raise AgentBaseError("Only a nonempty, fully completed plan can be archived.")
        # Preserve the original bytes. Write the archive before clearing the active plan.
        body = confined(root, PLAN).read_bytes()
        name = f".agentbase/archive/tasks-{digest(body)}.json"
        path = confined(root, name)
        changes = {}
        if path.exists():
            if not path.is_file() or path.stat().st_size != len(body) or path.read_bytes() != body:
                raise AgentBaseError("Archive collision. Preserving both the archive and the current plan.")
        else:
            changes[name] = body.decode("utf-8")
        changes[PLAN] = json_text({"schema_version": 1, "tasks": []})
        if not dry_run:
            batch_write(root, changes)
        return {"dry_run": dry_run, "archive": name, "completed": len(plan["tasks"])}


def import_plan(root: Path, plan: dict) -> dict:
    with project_lock(root):
        if load_plan(root)["tasks"]:
            raise AgentBaseError("Existing nonempty task plan is preserved. After completion use tasks archive --dry-run.")
        checked = validate_plan(plan, load_config(root))
        if any(task["status"] != "pending" for task in checked["tasks"]):
            raise AgentBaseError("Import only pending tasks; record transitions through the CLI.")
        if any(task["verification"] or task["blocking_reason"] for task in checked["tasks"]):
            raise AgentBaseError("Imported tasks must start with empty verification and blocking_reason.")
        save_plan(root, checked)
    return checked


def sync(root: Path) -> dict:
    with project_lock(root):
        plan = load_plan(root)
        by_id = {task["id"]: task for task in plan["tasks"]}
        for task in plan["tasks"]:
            if task["status"] == "pending" and dependencies_done(task, by_id):
                task["status"] = "ready"
        save_plan(root, plan)
    return plan


def transition(root: Path, task_id: str, status: str, *, evidence: list[str] | None = None,
               reason: str = "", handoff: dict | None = None, security_file: Path | None = None,
               revision: str | None = None, required: list[str] | None = None) -> dict:
    with project_lock(root):
        config = load_config(root)
        plan = load_plan(root, config)
        by_id = {task["id"]: task for task in plan["tasks"]}
        if task_id not in by_id:
            raise AgentBaseError(f"Unknown task: {task_id}")
        task = by_id[task_id]
        if status not in TRANSITIONS[task["status"]]:
            raise AgentBaseError(f"Invalid transition: {task['status']} -> {status}; use tasks sync to promote pending tasks.")
        if handoff is not None:
            if status not in {"review", "completed"}:
                raise AgentBaseError("Supply a handoff only for review/completed transitions.")
            task["handoff"] = validate_handoff(handoff, task, config, completed=status == "completed")
        if status in {"review", "completed"}:
            if "handoff" not in task:
                raise AgentBaseError("Review/completion requires a validated handoff; supply --handoff-file FILE.")
            validate_handoff(task["handoff"], task, config, completed=status == "completed")
        else:
            # Yeniden çalışma eski devirle tamamlanamasın; yeni gözlem kaydedilmelidir.
            task.pop("handoff", None)
        if status == "running":
            task["verification"] = []
        if status == "completed" and not evidence:
            raise AgentBaseError("Completion requires fresh verification evidence via --evidence.")
        if status == "completed" and task["role"] == "security-verifier":
            evidence = [*evidence, acceptance(security_file, revision, required)]
        elif any(item is not None for item in (security_file, revision, required)):
            raise AgentBaseError("Security report arguments apply only when completing a security-verifier task.")
        if evidence:
            if sum(map(len, task["verification"] + evidence)) > limits(config)["max_handoff_chars"]:
                raise AgentBaseError("Evidence exceeds the handoff budget; reference an artifact instead.")
            task["verification"].extend(evidence)
        task["status"] = status
        task["blocking_reason"] = reason if status in ("blocked", "failed") else ""
        if status == "pending":
            task["verification"] = []  # A retry needs fresh evidence.
        _validate_graph(plan, config)
        save_plan(root, plan)
    return task
