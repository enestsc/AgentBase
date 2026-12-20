"""Generate provider-native discovery files from canonical role/skill content."""

import json

from .catalog import PACKS, asset, explainer, role_prompt, roles, skills
from .fs import AgentBaseError

POLICY_FILES = {"codex": "agents/openai.yaml", "claude": "SKILL.md"}


def selection_policy(provider: str, body: str, enabled: bool) -> str:
    """Change one known discovery flag. Preserve prompts, licenses and line endings."""
    if type(enabled) is not bool or provider not in POLICY_FILES:
        raise AgentBaseError("Invalid skill policy.")
    lines = body.splitlines(keepends=True)
    end = len(lines)
    if provider == "claude":
        if not lines or lines[0].rstrip("\r\n") != "---":
            raise AgentBaseError("Missing skill frontmatter.")
        end = next((i for i, text in enumerate(lines[1:], 1) if text.rstrip("\r\n") == "---"), 0)
        key = "disable-model-invocation: "
        value = "false" if enabled else "true"
    else:
        key = "  allow_implicit_invocation: "
        value = "true" if enabled else "false"
    indices = [i for i, line in enumerate(lines[:end]) if line.startswith(key)]
    if len(indices) != 1:
        raise AgentBaseError("Ambiguous skill policy.")
    index = indices[0]
    old = lines[index].rstrip("\r\n")
    if old not in (key + "true", key + "false"):
        raise AgentBaseError("Invalid skill policy.")
    lines[index] = key + value + lines[index][len(old):]
    return "".join(lines)


def render(providers: list[str], *, packs=(), model_policy: str = "role") -> dict[str, str]:
    result = {".agentbase/policy.md": asset("policy.md"),
              ".agentbase/licenses/superpowers.md": asset("superpowers-license.md")}
    for role in roles() + ([explainer()] if "explainer-video" in packs else []):
        name = "agentbase-" + role["id"]
        body = role_prompt(role)
        recommendations = role["model_recommendations"] if model_policy == "role" else {}
        result[f".agentbase/roles/{role['id']}.md"] = body
        if "codex" in providers:
            # JSON strings are a subset of TOML basic strings (including escapes).
            result[f".codex/agents/{name}.toml"] = "\n".join(
                f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in {
                    "name": name, "description": role["trigger"],
                    **recommendations.get("codex", {}),
                    "developer_instructions": body,
                }.items()) + "\n"
        if "claude" in providers:
            tools = ("Read, Grep, Glob, WebFetch, WebSearch" if role["access"] == "read" else
                     "Read, Grep, Glob, Edit, Write, Bash, PowerShell")
            if role["id"] in {"security-reviewer", "security-verifier", "design-reviewer"}:
                tools = "Read, Grep, Glob"
            result[f".claude/agents/{name}.md"] = (
                f"---\nname: {name}\ndescription: {json.dumps(role['trigger'])}\n"
                f"tools: {tools}\n"
                + "".join(f"{key}: {value}\n" for key, value in recommendations.get("claude", {}).items())
                + f"---\n\n{body}"
            )
    if set(packs).difference(PACKS):
        raise AgentBaseError("Unknown standalone pack.")
    selected = skills()
    for pack in packs:
        selected["agentbase-" + pack] = asset(pack + ".md")
    for name, body in selected.items():
        if "codex" in providers:
            result[f".agents/skills/{name}/SKILL.md"] = body
        if "claude" in providers:
            result[f".claude/skills/{name}/SKILL.md"] = body
    return result


def instruction_bodies(providers: list[str]) -> dict[str, str]:
    # Claude uses native @ imports. Codex receives the same compact bootstrap inline.
    result = {"AGENTS.md": asset("bootstrap.md")} if "codex" in providers else {}
    if "claude" in providers:
        if "codex" in providers:
            result["CLAUDE.md"] = "@AGENTS.md\n"
        else:
            result["CLAUDE.md"] = asset("bootstrap.md")
    return result


NOTICE = """Use the installed AgentBase CLI. If unavailable on Windows, check
`$env:LOCALAPPDATA\\AgentBase\\bin\\agentbase.cmd`. When .agentbase/config.json
is absent, use project tools and provide an in-chat result where possible.
Do not implicitly initialize the project, change shared state or enable local models.

"""


def user_files() -> dict[str, str]:
    """Render user-wide first-party files without project policy or model pins."""
    files = {}
    for path, body in render(["codex", "claude"], model_policy="host").items():
        if path.startswith(".agentbase/"):
            continue
        if "/agents/" in path:
            body = body.replace("Read .agentbase/policy.md for coordination.", "Follow .agentbase/policy.md if present.")
        elif ".agentbase/" in body or "\x60agentbase " in body:
            body = body.replace("\n---\n\n", "\n---\n\n"+NOTICE, 1)
            body = body.replace("role in `.agentbase/roles/`", "role from `agentbase roles --role ROLE`")
        files[path] = body
        if any(f"/agentbase-{name}/" in path for name in ("test-driven-development", "verification-before-completion", "systematic-debugging")):
            files[path.removesuffix("SKILL.md") + "LICENSE.md"] = asset("superpowers-license.md")
    files[".agents/skills/agentbase-office/agents/openai.yaml"] = """interface:
  display_name: "AgentBase Ofis"
  short_description: "Codex ve Claude ekiplerini tek ofiste izle"
  default_prompt: "$agentbase-office ile tüm projelerde çalışan ajanları tek ekranda göster."
"""
    return files
