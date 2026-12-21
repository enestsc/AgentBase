"""Load the packaged canonical definitions, never the target project's versions."""

import json
from importlib.resources import files

PACKS = ("explainer-video", "code-review", "secret-audit", "sbom", "secure-config", "threat-model", "fix-verification")


def explainer():
    return json.loads(asset("explainer.json"))


def asset(name: str) -> str:
    return files("agentbase").joinpath("assets", name).read_text(encoding="utf-8")


def external() -> dict:
    """Reviewed third-party references. Data only: nothing here is installed or fetched."""
    return json.loads(asset("skill-catalog.json"))


def roles() -> list[dict]:
    return json.loads(asset("roles.json"))


def skills() -> dict[str, str]:
    directory = files("agentbase").joinpath("assets", "skills")
    return {item.name: item.joinpath("SKILL.md").read_text(encoding="utf-8")
            for item in sorted(directory.iterdir(), key=lambda item: item.name) if item.is_dir()}


def role_prompt(role: dict) -> str:
    return (
        f"# {role['title']} (Level {role['level']})\n\n"
        + "\n\n".join(f"{label}: {role[key]}" for label, key in (
            ("Primary responsibility", "responsibility"), ("Trigger", "trigger"),
            ("Non-responsibilities", "excludes"), ("Required inputs", "inputs"),
            ("Expected outputs", "outputs")))
        + f"\n\nRelevant skills (load only as needed): {', '.join(role['skills'])}.\n"
        + "\nAllowed tools: " + ("repository search/read and approved documentation lookup. "
            "No edits or commands with side effects." if role["access"] == "read" else
            "repository search/read, scoped edits and authorized checks. No external mutation without authorization.")
        + "\n\nOwnership: use only the assigned task scope. Read .agentbase/policy.md for coordination. "
        "Shared task state, contracts and memory belong to the Orchestrator; return proposals. "
        "Read-only roles never edit files, even when a task requests it; escalate the conflict. "
        "Do not delegate. Provider permissions may be broader than this policy.\n"
        + "\nHandoff: return schema_version 1 JSON with task_id, result, changed_files, decisions, tests, "
        "failures, risks and artifacts; use explicit empty arrays where appropriate. Each test has command, "
        "status (passed/failed/not-run), and outcome (observation or reason). The Orchestrator validates it "
        "with tasks validate-handoff and records review using --handoff-file. Do not forward full history.\n"
        + "\nValidation: check the task acceptance criteria using repository evidence. "
        "Mark unexecuted checks and uncertainties explicitly. Escalate scope conflicts, missing inputs, "
        "failed checks and authorization needs to the Orchestrator.\n"
    )
