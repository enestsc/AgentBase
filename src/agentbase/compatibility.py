"""Local compatibility checks never execute project code or expose rule text."""

import re

from .config import load_config
from .fs import AgentBaseError, confined
from .install import text_at
from .tasks import load_plan

RESTRICTED = re.compile(
    r"\b(?:alt\s*ajan(?:ları?)?\s+(?:açma|kullanma|başlatma|yasak)|"
    r"(?:do not|never|don't|no)\s+(?:delegate|(?:(?:use|spawn|launch|start)\s+)?sub[- ]?agents?))\b", re.I)


class Incompatible(AgentBaseError):
    pass


def local_cli(root):
    return any(confined(root, name).exists() for name in (
        "requirements-agentbase.lock", ".venv-agentbase/Scripts/agentbase.exe", ".venv-agentbase/bin/agentbase"))


def delegation(root):
    # Hints flag explicit restrictions only. Silence never grants permission.
    for name in ("AGENTS.md", "AGENTS.override.md", "CLAUDE.md", ".claude/CLAUDE.md"):
        if RESTRICTED.search(text_at(root, name) or ""):
            return "restricted"
    return "conditional"


def check_project(root):
    config = load_config(root)
    if local_cli(root):
        raise Incompatible("pinned")
    try:
        load_plan(root, config)
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        raise Incompatible("tasks") from error
    return config
