"""Generate a reviewable plan for common multi-role workflows. Never dispatch a worker."""

from .fs import AgentBaseError, relative
from .tasks import validate_plan

TRACKS = {
    "frontend": (
        ("frontend-engineer", "Build the interface", "Rendered narrow and wide views and interaction evidence",
         "The primary action works, existing flows survive, and the layout reflects real product data."),
        ("design-reviewer", "Check visual and interaction evidence", "Independent visual review",
         "Review viewport captures, keyboard flow and reduced motion. List missing evidence as blockers."),
    ),
    "security": (
        ("security-reviewer", "Review declared controls", "Redacted control observations",
         "Record allowed and denied behavior and expected state for each approved control."),
        ("security-test-engineer", "Test the controls with isolated synthetic fixtures", "Redacted regression evidence",
         "Observe both outcomes and resulting state without external services or real credentials."),
        ("security-verifier", "Independently check control evidence", "Independent control verdicts",
         "Distinct actors, required IDs and current revision pass agentbase security check."),
    ),
    "fix": (
        ("debugger", "Reproduce and repair the failure", "Minimal repair and regression evidence",
         "Observe the original failure, its corrected result and a neighboring working case."),
        ("code-reviewer", "Review the repair", "Review findings and remaining gaps",
         "Check the repair against the original symptom, scope and regression results."),
    ),
}


def propose(track: str, goal: str, inputs: list[str], outputs: list[str]) -> dict:
    if not goal.strip() or not inputs or not outputs:
        raise AgentBaseError("Specify a goal and explicit read and write paths.")
    paths = [relative(name) for name in inputs + outputs]
    if len({path.casefold() for path in paths}) != len(paths):
        raise AgentBaseError("Use distinct read and write paths. A write claim includes reading that path.")
    tasks = []
    for role, action, artifact, criterion in TRACKS[track]:
        writer = role in {"frontend-engineer", "security-test-engineer", "debugger"}
        scope = [{"path": path, "access": "write" if writer and i >= len(inputs) else "read"}
                 for i, path in enumerate(paths)]
        if track == "security" and role == "security-reviewer":
            scope = scope[:len(inputs)]
        tasks.append({"id": role, "role": role, "description": f"{action} — {goal.strip()}",
                      "dependencies": [prev["id"] for prev in tasks],
                      "inputs": inputs + [prev["outputs"][0] for prev in tasks],
                      "outputs": [artifact] + (outputs if writer else []), "scope": scope, "resources": [],
                      "acceptance": [goal.strip(), criterion], "status": "pending", "verification": [], "blocking_reason": ""})
    return validate_plan({"schema_version": 1, "tasks": tasks})
