"""Exercise the installed CLI in disposable projects without a model or source imports."""

import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def cli(root: Path, *args: str) -> dict:
    run = subprocess.run([sys.executable, "-I", "-m", "agentbase", *args], cwd=root,
                         check=True, stdout=subprocess.PIPE, timeout=30)
    return json.loads(run.stdout)


def check_provider(root: Path, provider: str) -> None:
    policy = "host" if provider == "both" else "role"
    if provider != "both":
        preview = cli(root, "init", "--standalone", "--provider", provider, "--dry-run",
                      "--pack", "explainer-video", "--pack", "sbom")
        paths = {entry["path"] for entry in preview["changes"]}
        folder, instructions, suffix = ((".agents", "AGENTS.md", "toml") if provider == "codex"
                                         else (".claude", "CLAUDE.md", "md"))
        assert preview["dry_run"] and not list(root.iterdir())
        assert {instructions, ".agentbase/config.json", f".{provider}/agents/agentbase-explainer-video.{suffix}",
                f"{folder}/skills/agentbase-sbom/SKILL.md", f"{folder}/skills/agentbase-explainer-video/SKILL.md"} <= paths
        assert not any("agentbase-secret-audit" in path for path in paths)
    cli(root, "init", "--provider", provider, "--model-policy", policy)
    report = cli(root, "doctor")
    assert report["ok"] and not report["warnings"] and report["model_policy"] == policy, report
    codex = root / ".codex/agents/agentbase-codebase-explorer.toml"
    claude = root / ".claude/agents/agentbase-codebase-explorer.md"
    assert codex.exists() == (provider != "claude")
    assert claude.exists() == (provider != "codex")
    role = (root / ".agentbase/roles/codebase-explorer.md").read_text(encoding="utf-8")
    if codex.exists():
        assert tomllib.loads(codex.read_text(encoding="utf-8"))["developer_instructions"] == role
    if claude.exists():
        assert claude.read_text(encoding="utf-8").endswith(role)
    assert (root / ".agentbase/licenses/superpowers.md").is_file()
    assert (root / ".agentbase/roles/security-verifier.md").is_file()
    for folder in (".agents", ".claude"):
        if (root / folder).exists():
            skill = root / folder / "skills/agentbase-plan-tasks/SKILL.md"
            assert "agentbase tasks start ID" in skill.read_text(encoding="utf-8")
            for name in ("frontend-design", "security-regression", "test-driven-development", "office", "workflow"):
                assert (root / folder / "skills" / ("agentbase-" + name) / "SKILL.md").is_file()
    # Use isolated imports so a missing wheel asset cannot be masked by a source checkout.
    subprocess.run([sys.executable, "-I", "-c", "from agentbase.catalog import asset; "
                    "assert 'agentbase-security-audit' in asset('global-workflow.md'); "
                    "assert asset('skill-catalog.json'); "
                    "assert asset('office-insights.js') and asset('office-design.js'); "
                    "assert asset('office-model.js') and asset('office-updates.js') and all(asset('office.' + ext) for ext in ('html','css','js'))"],
                   cwd=root, check=True, timeout=10)
    if provider != "both":
        hooks = cli(root, "office", "hooks", "--provider", provider)
        assert set(hooks["hooks"]) == {"SubagentStart", "SubagentStop"}

    marker = "İstanbul 🎯"
    (root / "README.md").write_bytes(marker.encode())
    task = {"id": "inspect", "description": "Inspect the UTF-8 fixture", "role": "codebase-explorer",
            "dependencies": [], "inputs": ["README.md"], "outputs": ["Observed marker"],
            "scope": [{"path": "README.md", "access": "read"}], "resources": [],
            "acceptance": ["The exact UTF-8 marker survives retrieval"], "status": "pending",
            "verification": [], "blocking_reason": ""}
    (root / "plan.json").write_text(json.dumps({"schema_version": 1, "tasks": [task]}), encoding="utf-8")
    cli(root, "tasks", "import", "--file", "plan.json")
    assert cli(root, "tasks", "ready")["ready"] == ["inspect"]
    brief = cli(root, "tasks", "start", "inspect", "--context", "README.md")
    observed = brief["context"]["files"][0]["text"]
    assert observed == marker and brief["task"]["status"] == "running"
    handoff = {"schema_version": 1, "task_id": "inspect", "result": observed,
               "changed_files": [], "decisions": [], "failures": [], "risks": [], "artifacts": [],
               "tests": [{"command": "Compare retrieved README text to fixture", "status": "passed", "outcome": observed}]}
    (root / "handoff.json").write_text(json.dumps(handoff), encoding="utf-8")
    cli(root, "tasks", "transition", "inspect", "review", "--handoff-file", "handoff.json")
    cli(root, "tasks", "transition", "inspect", "completed", "--evidence", f"Exact match: {observed}")
    archive = cli(root, "tasks", "archive")
    saved = json.loads((root / archive["archive"]).read_bytes())
    assert saved["tasks"][0]["handoff"] == handoff and cli(root, "tasks", "show")["tasks"] == []
    print(f"{provider} ({policy}) OK")


if __name__ == "__main__":
    for mode in ("codex", "claude", "both"):
        with tempfile.TemporaryDirectory() as directory:
            check_provider(Path(directory), mode)
