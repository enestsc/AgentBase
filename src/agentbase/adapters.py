"""Generate provider-native discovery files from canonical role/skill content."""

import json

from .catalog import asset, role_prompt, roles, skills


def render(providers: list[str], *, model_policy: str = "role") -> dict[str, str]:
    result = {".agentbase/policy.md": asset("policy.md"),
              ".agentbase/licenses/superpowers.md": asset("superpowers-license.md")}
    for role in roles():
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
    for name, body in skills().items():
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
