"""Reduce provider metadata to known skill names and reported counters only."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .observations import catalog

# Leave room to add up to 400 visible agents without losing integer precision in JS.
_MAX = (2**53 - 1) // 400
_READ = re.compile(r"""(?:cat(?: --)?|Get-Content(?: -(?:Path|LiteralPath))?)[ \t]+(["']?)([^"'|;<>&\x60\r\n]+)\1""", re.I)


def _known(provider, name):
    return isinstance(name, str) and name in catalog(provider)


def _read_name(provider, path):
    """Compare the complete argument locally. Never resolve, open or return a logged path."""
    if not isinstance(path, str) or len(path) > 1024:
        return None
    parts = path.replace("\\", "/").split("/")
    directory = ".agents" if provider == "codex" else ".claude"
    if len(parts) < 4 or parts[-4:-2] != [directory, "skills"] or parts[-1] != "SKILL.md":
        return None
    prefix = "/".join(parts[:-4])
    if len(parts) > 4 and prefix not in (".", "~", "$HOME", "$env:USERPROFILE", Path.home().as_posix()):
        return None
    return parts[-2] if _known(provider, parts[-2]) else None


def _tool(provider, name, args):
    if not isinstance(args, dict):
        return None
    if name in ("Skill", "skill"):
        skill = args.get("skill")
        return (skill, "invoked") if _known(provider, skill) else None
    path = None
    if name in ("Read", "read_file"):
        path = args.get("file_path", args.get("path"))
    elif name in ("exec_command", "shell_command", "Bash"):
        command = args.get("cmd" if name == "exec_command" else "command")
        # Only recognize a single exact read request. No general shell parsing,
        # wrappers, multi-command lines, or matching text inside arbitrary commands.
        if isinstance(command, str) and len(command) <= 1100 and (match := _READ.fullmatch(command)):
            path = match[2]
            if match[1] == "'" and path.startswith("$"):
                return None
    if skill := _read_name(provider, path):
        return skill, "read"
    return None


def codex_skill(payload):
    if payload.get("type") in ("skill_invoked", "skill_used"):
        name = payload.get("skill", payload.get("name"))
        if isinstance(name, dict):
            name = name.get("name")
        return (name, "invoked") if _known("codex", name) else None
    if payload.get("namespace") not in (None, "functions"):
        return None
    name = payload.get("name")
    if name not in ("skill", "Skill", "read_file", "exec_command", "shell_command"):
        return None
    args = payload.get("arguments")
    if isinstance(args, str):
        if len(args) > 4096:
            return None
        try:
            args = json.loads(args)
        except (ValueError, RecursionError):
            return None
    return _tool("codex", name, args)


_ARG = re.compile(r"""'([^'\r\n]+)'|"([^"\r\n]+)"|([^\s'",]+)|[ \t]+|,""")


def _read_paths(script, powershell):
    """Static, bounded skill-file reads only. Never evaluate shell or tool output."""
    if not script or len(script) > 4096 or any(c in script for c in "|;&`\r\n<>(){}"):
        return []
    tokens, pos = [], 0
    while pos < len(script):
        match = _ARG.match(script, pos)
        if not match:
            return []
        pos = match.end()
        raw = match[0]
        if raw.isspace():
            continue
        if not match[1] and not match[2] and raw.startswith("-"):
            raw = raw.lower()
        tokens.append((raw, match[1] or match[2] or raw))
    if not tokens or len(tokens) > 32:
        return []
    tool = tokens.pop(0)[0].lower()
    if tool not in (("get-content", "cat") if powershell else ("cat",)):
        return []
    if not powershell and tokens and tokens[0][0] == "--":
        tokens.pop(0)
    names = []
    pending = False
    while tokens:
        raw, value = tokens.pop(0)
        if powershell and raw in ("-literalpath", "-path", "-raw", "-encoding"):
            if pending or (names and raw in ("-literalpath", "-path")):
                return []
            if raw == "-encoding" and (not tokens or tokens.pop(0)[0].lower() not in ("utf8", "utf-8")):
                return []
            continue
        if raw == "," and powershell and names and not pending:
            pending = True
            continue
        if (names and powershell and not pending) or (raw.startswith("'") and value.startswith("$")):
            return []
        if value.startswith("~") and raw != value or not powershell and value.startswith("$env:"):
            return []
        name = _read_name("codex", value)
        if not name:
            return []
        names.append(name)
        pending = False
    return [] if pending else names


def completed_reads(payload, thread):
    """Codex Desktop reports the actual shell argv separately from functions.exec."""
    if payload.get("type") != "item_completed" or payload.get("thread_id") != thread:
        return []
    item = payload.get("item")
    if (not isinstance(item, dict) or item.get("type") != "CommandExecution"
            or item.get("status") != "completed" or type(item.get("exit_code")) is not int
            or item["exit_code"] != 0):
        return []
    command = item.get("command")
    if (not isinstance(command, list) or not 2 <= len(command) <= 5
            or not all(isinstance(arg, str) and 0 < len(arg) <= 4096 for arg in command)):
        return []
    executable = command[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    options = [arg.lower() for arg in command[1:-1]]
    if executable in ("pwsh", "pwsh.exe", "powershell", "powershell.exe"):
        if (options and options[-1] in ("-command", "-c")
                and all(opt in ("-noprofile", "-noninteractive") for opt in options[:-1])):
            return _read_paths(command[-1], True)
    elif executable in ("bash", "sh", "zsh") and command[1:-1] in (["-lc"], ["-c"]):
        return _read_paths(command[-1], False)
    elif executable == "cat":
        return [name] if (len(command) == 2 or command[1:-1] == ["--"]) and (
            name := _read_name("codex", command[-1])) else []
    return []


def _count(value):
    return type(value) is int and 0 <= value <= _MAX


def _usage(total, cost=None, *, partial=False):
    if not _count(total):
        return None
    result = {"totalTokens": total, "partial": partial}
    if type(cost) in (int, float) and 0 <= cost <= _MAX and math.isfinite(cost):
        result["costUsd"] = cost
    return result


def codex_usage(payload):
    # Both providers of Codex counters are cumulative. Never add per-response,
    # per-turn, cached or reasoning token counts on top of the thread total.
    usage = payload.get("thread_token_usage")
    if usage is None and payload.get("type") == "token_count" and isinstance(payload.get("info"), dict):
        usage = payload["info"].get("total_token_usage")
    if isinstance(usage, dict):
        return _usage(usage.get("total_tokens"), usage.get("cost_usd"))
    return None


def _claude_usage(row):
    usage = row["message"].get("usage")
    if not isinstance(usage, dict):
        return None
    total = usage.get("total_tokens")
    if total is None:
        # Anthropic separates cache reads/writes from uncached input. Nested
        # cache breakdowns are subsets of these fields, never additional tokens.
        counts = (usage.get("input_tokens"), usage.get("output_tokens"),
                  usage.get("cache_read_input_tokens", 0), usage.get("cache_creation_input_tokens", 0))
        if not all(_count(n) for n in counts):
            return None
        total = sum(counts)
    return _usage(total, row.get("costUSD", row.get("cost_usd", usage.get("cost_usd"))))


class ClaudeMetrics:
    """One backwards pass over the bounded tail. IDs never leave this reduction."""

    def __init__(self, partial):
        self.partial = partial
        self.skills = {}
        self._messages = {}
        self._current = True
        self._latest = 0

    def observe(self, row, state, at):
        message = row["message"]
        content = message.get("content")
        if row["type"] == "user":
            # Returning a tool result continues its turn. A new prompt resets it.
            if not isinstance(content, list) or not content or not all(
                isinstance(item, dict) and item.get("type") == "tool_result" for item in content
            ):
                self._current = False
            return
        if state != "working":
            self._current = False
        if self._current and isinstance(content, list):
            for block in reversed(content):
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    if hit := _tool("claude", block.get("name"), block.get("input")):
                        self.skills.setdefault(hit[0], (at, hit[1]))
        key = message.get("id") or row.get("requestId")
        if not isinstance(key, str) or not 0 < len(key) <= 256:
            self.partial = True
        elif key not in self._messages:
            if usage := _claude_usage(row):
                self._messages[key] = usage
                self._latest = max(self._latest, at)
            else:
                self.partial = True

    def summary(self):
        messages = self._messages.values()
        if not messages:
            return None
        cost = None
        if all("costUsd" in m for m in messages):
            cost = math.fsum(m["costUsd"] for m in messages)
        total = _usage(sum(m["totalTokens"] for m in messages), cost, partial=self.partial)
        return (self._latest, total) if total else None


def attach(agent, skills, usage, now, *, since=0):
    """Only show live skill observations on their own turn. Usage survives turn end."""
    if usage and 0 < usage[0] <= now:
        agent["usage"] = usage[1].copy()
    if agent["state"] != "working" or agent["stale"]:
        return
    current = [{"name": name, "at": at, "source": source}
               for name, (at, source) in skills.items() if since <= at <= now and 0 <= now - at < 300]
    if current:
        agent["skills"] = sorted(current, key=lambda s: -s["at"])
