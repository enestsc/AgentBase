"""Bounded, explicitly reported skill names. Never synthesize agents or alter provider status."""

import json
import os
import re
from functools import lru_cache
from pathlib import Path

from .catalog import PACKS, asset
from .fs import AgentBaseError, atomic_write, confined, digest, json_text, project_lock, read_json

LOCATION = ".agentbase-updates"
LOG = "skill-signals.json"


@lru_cache(maxsize=2)
def catalog(provider):
    return frozenset(json.loads(asset("skill-lock.json"))[provider]["skills"]).union("agentbase-" + name for name in PACKS)


def _read(directory, now):
    path = confined(directory, LOG)
    if not path.is_file():
        return []
    payload = read_json(path).get("records")
    if not isinstance(payload, list):
        raise AgentBaseError("Invalid skill signals.")
    rows = []
    for item in payload[-256:]:
        if not isinstance(item, dict):
            continue
        provider, key, name, at = (item.get(k) for k in ("provider", "key", "name", "at"))
        if (provider == "codex" and isinstance(key, str) and re.fullmatch("[0-9a-f]{12}", key)
                and isinstance(name, str) and name in catalog(provider) and type(at) is int and 0 <= now - at < 300):
            rows.append(dict(provider=provider, key=key, name=name, at=at))
    return rows


def report(provider, names, now):
    directory = confined(Path.home(), LOCATION)
    if not confined(directory, "installed.json").is_file():
        raise AgentBaseError("Skill reports require the managed office.")
    if provider != "codex":
        raise AgentBaseError("Claude uses native skill events.")
    thread = os.getenv("CODEX_THREAD_ID", "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", thread):
        raise AgentBaseError("No supported local session identifier.")
    if not names or len(names) > 12 or not set(names) <= catalog(provider):
        raise AgentBaseError("Use 1–12 exact AgentBase catalog names.")
    key = digest(f"agentbase.{provider}/" + thread)[:12]
    with project_lock(directory):
        old = [r for r in _read(directory, now)
               if not (r["provider"] == provider and r["key"] == key and r["name"] in names)]
        fresh = [dict(provider=provider, key=key, at=now, name=name) for name in dict.fromkeys(names)]
        atomic_write(confined(directory, LOG), json_text({"records": (old + fresh)[-256:]}).encode())
    return {"reported": len(fresh), "visible_seconds": 300}


def merge(rows, now):
    try:
        records = _read(confined(Path.home(), LOCATION), now)
    except (OSError, ValueError, RuntimeError):
        return rows
    if not records:
        return rows
    result = []
    for row in rows:
        if row["state"] == "working" and not row.get("stale") and row.get("source") in ("recent", "native"):
            skills = {item["name"]: item for item in row.get("skills", [])}
            for rec in records:
                if (row.get("provider") == rec["provider"] and row.get("id") == rec["key"]
                        and rec["at"] >= row["at"] and rec["name"] not in skills):
                    skills[rec["name"]] = {"name": rec["name"], "source": "reported", "at": rec["at"]}
            if skills:
                row = row | {"skills": sorted(skills.values(), key=lambda item: -item["at"])}
        result.append(row)
    return result
