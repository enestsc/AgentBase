"""Opt-in, reversible instructions for the two user-level host locations."""

from .catalog import asset
from .fs import AgentBaseError, digest
from .install import text_at, verify_global

PATHS = (".codex/AGENTS.md", ".claude/CLAUDE.md")
START = "<!-- agentbase:global:begin -->"
END = "<!-- agentbase:global:end -->"


def plan(home, state, before, enabled):
    previous = state.get("routing", {})
    if previous and set(previous) != set(PATHS):
        raise AgentBaseError("Invalid global routing state.")
    if not enabled and not previous:
        return {}, {}
    if enabled and (text_at(home, ".codex/AGENTS.override.md") or "").strip():
        raise AgentBaseError("Global override collision.")
    changes, records = {}, {}
    for path in PATHS:
        current = before[path] = text_at(home, path)
        text = current or ""
        if not previous:
            if START in text or END in text:
                raise AgentBaseError("Unmanaged routing collision.")
            prefix, suffix = text, ""
            newline = "\r\n" if "\r\n" in text else "\n"
            gap = newline * 2 if text else ""
            created = current is None
        else:
            record = previous[path]
            if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
                raise AgentBaseError("Global instructions edited.")
            gap, newline, created = record["gap"], record["newline"], record["created"]
            if newline not in ("\n", "\r\n") or gap not in ("", newline*2) or type(created) is not bool:
                raise AgentBaseError("Invalid global routing record.")
            left = text.index(START) - len(gap)
            right = text.index(END) + len(END) + len(newline)
            if left < 0 or digest(text[left:right]) != record["hash"]:
                raise AgentBaseError("Global instructions edited.")
            prefix, suffix = text[:left], text[right:]
        if enabled:
            body = asset("global-workflow.md").strip().replace("\n", newline)
            block = gap + START + newline + body + newline + END + newline
            new = prefix + block + suffix
            if len(new.encode("utf-8")) > 32 * 1024:
                raise AgentBaseError("Global instruction file too large.")
            records[path] = {"gap": gap, "newline": newline, "created": created, "hash": digest(block)}
        else:
            new = prefix + suffix
            if created and not new:
                new = None
        if current != new:
            changes[path] = new
    return changes, records


def status(home, state, access=None):
    if not state.get("routing"):
        return "off"
    try:
        if access is None:
            verify_global(home, ["codex", "claude"])
        elif not all(access.values()):
            return "blocked"
        changes, _ = plan(home, state, {}, True)
        return "pending" if changes else "active"
    except (OSError, ValueError, KeyError, TypeError):
        return "blocked"
