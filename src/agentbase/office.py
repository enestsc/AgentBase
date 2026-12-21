"""Opt-in local observer. Native session signals are separate from cooperative task claims."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import observations, quota
from .catalog import asset, roles
from .context import EXCLUDED_DIRS, TEXT_SUFFIXES, sensitive
from .fs import AgentBaseError, batch_write, confined, digest, json_text, project_lock, read_json, relative
from .office_codex import CodexTree, thread_key
from .office_hub import OfficeHub, project_identity
from .tasks import PLAN, load_plan

LOG = ".agentbase/office.json"
PROVIDERS = ("codex", "claude")
STATES = ("working", "review", "blocked", "done", "idle", "stopped")
HOOKS = {"SubagentStart": "working", "SubagentStop": "stopped"}
ROUTES = {"/": ("office.html", "text/html"), "/office.css": ("office.css", "text/css"),
          "/favicon.svg": ("favicon.svg", "image/svg+xml"),
          "/office-insights.js": ("office-insights.js", "text/javascript"),
          "/office-design.js": ("office-design.js", "text/javascript"),
          "/office-updates.js": ("office-updates.js", "text/javascript"),
          "/office-model.js": ("office-model.js", "text/javascript"),
          "/office.js": ("office.js", "text/javascript")}


def register_parser(commands):
    office = commands.add_parser("office", help="Optional loopback workspace for task claims and reported sessions")
    office.add_argument("--port", type=int, default=8765)
    office.add_argument("--current-codex", action="store_true", help="Follow this Codex thread and its workers, including in --all-projects")
    office.add_argument("--all-projects", action="store_true", help="Show recent local Codex and Claude Code projects for this user")
    office.add_argument("--session-names", action="store_true", help="Include local display names in the all-projects dashboard")
    office.add_argument("--quota", choices=(*PROVIDERS, "both"), help="Pair local subscription feeds")
    office.add_argument("--refresh-codex", action="store_true", help="Read Codex subscription limits every minute (default with --quota codex/both)")
    sub = office.add_subparsers(dest="action")
    sub.add_parser("quota-read", help="Read selected Codex limits once over app-server stdio")
    pair = sub.add_parser("quota-pair", help="Create the private pairing file shared by Office and Claude Code")
    pair.add_argument("--rotate", action="store_true", help="Replace the pairing value when switching accounts")
    sub.add_parser("statusline", help="Accept a Claude Code status line on stdin")
    skill = sub.add_parser("skill", help="Report catalog skills actually used in the current host thread")
    skill.add_argument("--provider", choices=("codex",), default="codex")
    skill.add_argument("names", nargs="+")
    for mode in ("signal", "hook", "hooks"):
        child = sub.add_parser(mode, help={"signal": "Record a short manual status", "hook": "Receive one native event via stdin",
                                           "hooks": "Print optional provider settings for review"}[mode])
        child.add_argument("--provider", choices=PROVIDERS, required=True)
        if mode in ("hooks", "hook"):
            child.add_argument("--with-edits", action="store_true", help="Opt in to local project file names from supported edit events")
        if mode == "signal":
            child.add_argument("--this-thread", action="store_true", help="Attach this label to the calling Codex thread")
            child.add_argument("--id", required=True)
            child.add_argument("--role", required=True)
            child.add_argument("--state", choices=STATES, required=True)
            child.add_argument("--task", required=True, help="Short non-sensitive label, never a prompt or log")
            child.add_argument("--file", help="Optional non-sensitive project-relative file you are working on")


def public_name(name: str) -> str:
    name = relative(name)
    if (not name.isprintable() or len(name) > 240 or sensitive(name)
            or any(p.startswith(".") or p.casefold() in EXCLUDED_DIRS for p in name.split("/"))
            or Path(name).suffix.lower() not in TEXT_SUFFIXES | {".css", ".html", ".scss", ".txt"}):
        raise AgentBaseError("Office file reports require a non-sensitive project source path.")
    return name


def checked(event: dict) -> dict:
    if (not isinstance(event, dict) or event.get("provider") not in PROVIDERS or event.get("state") not in STATES
            or type(event.get("at")) is not int or not 0 <= event["at"] <= 253402300799
            or not isinstance(event.get("id"), str) or not re.fullmatch(r"[\w.-]{1,64}", event["id"])
            or event.get("source", "signal") not in ("signal", "hook")):
        raise AgentBaseError("Invalid office event. Use a short alphanumeric agent ID.")
    for key, limit in (("role", 64), ("task", 160)):
        value = event.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > limit or not value.isprintable():
            raise AgentBaseError(f"Use a printable {key} of 1..{limit} characters.")
    # An edited log must never turn the endpoint into a generic file or transcript viewer.
    result = {key: event[key] for key in ("provider", "id", "role", "state", "task", "at")} | {"source": event.get("source", "signal")}
    if event.get("file") is not None:
        result["file"] = public_name(event["file"])
    for field in ("group", "thread"):
        if field in event:
            if not isinstance(event[field], str) or not re.fullmatch("[a-f0-9]{12}", event[field]):
                raise AgentBaseError("Invalid office session reference.")
            result[field] = event[field]
    return result


def read_log(root: Path) -> tuple[list[dict], list[dict]]:
    path = confined(root, LOG)
    if not path.exists():
        return [], []
    data = read_json(path)
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1 or not isinstance(data.get("events"), list):
        raise AgentBaseError("Invalid office history.")
    events = [checked(event) for event in data["events"][-200:]]
    sessions = data.get("sessions", events)
    if not isinstance(sessions, list):
        raise AgentBaseError("Invalid office sessions.")
    return events, [checked(event) for event in sessions[-200:]]


def history(root: Path) -> list[dict]:
    return read_log(root)[0]


def latest(events: list[dict]) -> list[dict]:
    current = {}
    for event in events:
        if event["source"] == "hook" and event["task"] == "PostToolUse":
            continue  # Edit observations are not start events or proof of an active session.
        current[event["provider"], event["source"], event.get("thread"), event["id"]] = event
    if len(current) > 200:
        del current[min(current, key=lambda k: current[k]["at"])]
    return list(current.values())


def record(root: Path, event: dict) -> None:
    # Avoid blocking the task writer or losing simultaneous start/stop events.
    for attempt in range(30):
        try:
            with project_lock(root):
                events, sessions = read_log(root)
                entry = checked(event | {"at": int(time.time())})
                # Keep the roster stable when a busy worker fills the recent activity log.
                data = {"schema_version": 1, "events": [*events[-199:], entry], "sessions": latest([*sessions, entry])}
                batch_write(root, {LOG: json_text(data)})
            return
        except AgentBaseError as exc:
            if attempt == 29 or not isinstance(exc.__cause__, FileExistsError):
                raise
            time.sleep(0.04)


def edit_names(root: Path, provider: str, payload: dict) -> list[str]:
    tool, inputs = payload.get("tool_name"), payload.get("tool_input")
    if not isinstance(inputs, dict):
        return []
    if provider == "claude" and tool in ("Edit", "Write"):
        candidates = [inputs.get("file_path")]
    elif provider == "codex" and tool == "apply_patch" and isinstance(inputs.get("command"), str):
        patch = inputs["command"].strip().replace("\r\n", "\n").split("\n")
        if not patch or patch[0] != "*** Begin Patch" or patch[-1] != "*** End Patch":
            return []
        candidates = [m[1] for line in patch if (m := re.fullmatch(r"\*\*\* (?:(?:Update|Add|Delete) File|Move to): (.+)", line))]
    else:
        return []
    result = []
    for raw in candidates[:8]:
        if not isinstance(raw, str) or not raw or len(raw) > 1024:
            continue
        try:
            # Only keep path metadata. Never open a file mentioned in a tool event.
            path = Path(raw)
            if not path.is_absolute():
                cwd = payload.get("cwd")
                if not isinstance(cwd, str) or not Path(cwd).is_absolute():
                    continue
                path = Path(cwd) / path
            name = public_name(path.relative_to(root).as_posix())
            if name not in result:
                result.append(name)
        except ValueError:
            continue
    return result


def receive(root: Path, provider: str, payload: dict, *, with_edits: bool = False) -> None:
    if not isinstance(payload, dict):
        return
    name = payload.get("hook_event_name")
    edit = with_edits and name == "PostToolUse"
    if not edit and name not in tuple(HOOKS):
        return
    identified = all(isinstance(payload.get(k), str) and payload[k] for k in ("session_id", "agent_id"))
    if not identified and not edit:
        return
    role = payload.get("agent_type")
    if not isinstance(role, str) or not re.fullmatch(r"[\w.:-]{1,64}", role):
        role = "Subagent"
    # Never persist raw session IDs, prompts, tool arguments, transcript paths or model outputs.
    key = digest(json_text([payload["session_id"], payload["agent_id"]]))[:12] if identified else "unknown"
    entry = {"id": key, "provider": provider, "role": role if identified else "Unknown", "task": name, "source": "hook"}
    if isinstance(payload.get("session_id"), str) and payload["session_id"]:
        entry["group"] = digest(json_text([provider, payload["session_id"]]))[:12]
    if edit:
        for file in edit_names(root, provider, payload):
            record(root, entry | {"state": "idle", "file": file})
    else:
        record(root, entry | {"state": HOOKS[name]})


class CombinedOffice(OfficeHub):
    """Union of local activity and the current thread. Never read other projects' labels."""

    def __init__(self, root: Path, *, session_names=False):
        super().__init__(session_names=session_names)
        self.tree = CodexTree(root)

    def snapshot(self) -> dict:
        hub = super().snapshot()
        try:
            local = snapshot(self.tree.root, self.tree)
        except (ValueError, OSError, RecursionError):
            local = {"native": self.tree.snapshot(), "agents": [], "edits": []}
        native = local["native"]
        if not native["ready"]:
            return hub | {"combined": False}
        project_id, name = project_identity(str(self.tree.root))
        group = thread_key(self.tree.thread)
        remaining = {(r["provider"], r["id"]): r for r in hub["agents"]}
        name = next((r["projectName"] for r in hub["agents"] if r["projectId"] == project_id), name)
        labels = {r["thread"]: r for r in sorted(local["agents"], key=lambda r: r["at"])}
        current = []
        for agent in native["agents"]:
            existing = remaining.pop(("codex", agent["id"]), {})
            label = labels.get(agent["id"])
            item = agent | {"source": "recent", "current": True, "group": group,
                            "projectId": project_id, "projectName": name,
                            "last": max(agent["at"], existing.get("last", 0))}
            if existing.get("sessionName"):
                item["sessionName"] = existing["sessionName"]
            if label and label["state"] == agent["state"] == "working" and label["at"] >= agent["at"]:
                item["task"] = label["task"]
            current.append(item)
        return hub | {"combined": True, "agents": [*current, *remaining.values()], "edits": local["edits"]}


def snapshot(root: Path, observer: CodexTree | OfficeHub | None = None) -> dict:
    now = int(time.time())
    catalog = [{k: role[k] for k in ("id", "title", "access", "skills")} for role in roles()]
    if isinstance(observer, OfficeHub):
        snapshot_data = observer.snapshot()
        return snapshot_data | {"at": now, "roles": catalog, "agents": observations.merge(snapshot_data["agents"], now)}
    events, sessions = read_log(root)
    native = observer.snapshot() if observer else None
    if native is not None:
        members = {a["id"] for a in native["agents"]}

        def belongs(row):
            return row["source"] == "signal" and row["provider"] == "codex" and row.get("thread") in members

        events = list(filter(belongs, events))
        sessions = list(filter(belongs, sessions))
    current = latest(sessions)
    for event in current:
        event["stale"] = event["state"] == "working" and not 0 <= now - event["at"] < 300
    claims = []
    if native is None and confined(root, PLAN).is_file():
        for task in load_plan(root)["tasks"]:
            claims.append({"id": task["id"], "role": task["role"], "state": task["status"], "task": task["description"][:160]})
    state = {"project": root.name, "at": now, "agents": current, "events": events[-20:][::-1], "claims": claims,
             "roles": catalog, "edits": [item for item in reversed(events) if "file" in item][:20]}
    if native is not None:
        state["native"] = native | {"agents": observations.merge(native["agents"], now)}
    return state


def _local_request(headers, port: int) -> bool:
    host = f"127.0.0.1:{port}"
    return (headers.get_all("Host") == [host]
            and headers.get_all("Origin") in (None, ["http://" + host])
            and headers.get_all("Sec-Fetch-Site") in (None, ["none"], ["same-origin"]))


def server(root: Path, port: int, observer: CodexTree | OfficeHub | None = None, *, updates=None, feed=None) -> ThreadingHTTPServer:
    if not 0 <= port <= 65535 or not root.is_dir():
        raise AgentBaseError("Use an existing project and a port in 0..65535.")

    feeds = {item.provider: item for item in (feed if isinstance(feed, list) else [feed]) if item}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            target = feeds.get(self.path.removeprefix("/quota/")) if self.path.startswith("/quota/") else None
            if target:
                lengths = self.headers.get_all("Content-Length", [])
                if (not _local_request(self.headers, self.server.server_port)
                        or "Origin" in self.headers or "Sec-Fetch-Site" in self.headers
                        or self.headers.get_all("X-AgentBase-Channel") != [target.channel]
                        or "Transfer-Encoding" in self.headers or len(lengths) != 1
                        or not re.fullmatch("[1-9][0-9]{0,2}", lengths[0])):
                    return self.send_error(403)
                self.connection.settimeout(2)
                try:
                    target.receive(json.loads(self.rfile.read(int(lengths[0]))))
                except (ValueError, OSError, RecursionError):
                    return self.send_error(400)
                return self.respond(204, "application/json", b"")
            if updates is None or self.path not in ("/updates/preview", "/updates/apply", "/updates/undo",
                                                    "/updates/projects", "/updates/enroll", "/updates/share",
                                                    "/updates/library", "/updates/sources", "/updates/review",
                                                    "/updates/automatic", "/updates/manual"):
                return self.send_error(404)
            port = self.server.server_port
            keys = self.headers.get_all("X-AgentBase", [])
            if (not _local_request(self.headers, port)
                    or self.headers.get_all("Origin") != [f"http://127.0.0.1:{port}"]
                    or self.headers.get_all("Sec-Fetch-Site") != ["same-origin"]
                    or self.headers.get_all("Content-Length") != ["0"] or "Transfer-Encoding" in self.headers
                    or len(keys) != 1 or len(keys[0]) > 64):
                return self.send_error(403)
            if os.name == "nt":
                from .office_peer import same_user
                if not same_user(self.client_address[1], port):
                    return self.respond(403, "application/json", b'{"error":"account"}')
            status, result = updates.request(self.path.split("/")[-1], keys[0])
            self.respond(status, "application/json", json_text(result).encode("utf-8"))

        def do_GET(self):
            if not _local_request(self.headers, self.server.server_port):
                return self.send_error(403)
            try:
                if self.path == "/state":
                    state = snapshot(root, observer)
                    if feeds and self.headers.get_all("X-AgentBase-Office") == ["1"]:
                        readings = [item.snapshot(state["at"]) for item in feeds.values()]
                        state["quota"] = readings[0] if len(readings) == 1 else readings
                    if updates is not None:
                        state["updates"] = True
                        state["build"] = updates.build
                    content, media = json_text(state), "application/json"
                elif self.path in ROUTES:
                    file, media = ROUTES[self.path]
                    content = asset(file)
                else:
                    return self.send_error(404)
                body = content.encode("utf-8")
            except (OSError, ValueError, RecursionError):
                return self.send_error(503, "Workspace data unavailable")
            self.respond(200, media, body)

        def respond(self, status, media, body):
            self.send_response(status)
            self.send_header("Content-Type", media + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=(), fullscreen=(self)")
            self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def run(args: argparse.Namespace, root: Path) -> dict:
    if args.action == "quota-pair":
        return quota.pair(args.rotate)
    if args.action in ("statusline", "quota-read"):
        return quota.publish("claude" if args.action == "statusline" else "codex", args.port)
    if args.action == "skill":
        return observations.report(args.provider, args.names, int(time.time()))
    if args.action == "hooks":
        command = f"agentbase office hook --provider {args.provider}"
        hooks = {name: [{"hooks": [{"type": "command", "command": command}]}] for name in HOOKS}
        if args.with_edits:
            matcher = "^apply_patch$" if args.provider == "codex" else "^(Edit|Write)$"
            hooks["PostToolUse"] = [{"matcher": matcher, "hooks": [{"type": "command", "command": command + " --with-edits"}]}]
        return {"hooks": hooks}
    if args.action == "hook":
        # A broken dashboard must never block the host agent.
        try:
            raw = sys.stdin.buffer.read(1_000_001)
            if len(raw) <= 1_000_000 and (confined(root, LOG).exists() or confined(root, ".agentbase/config.json").exists()):
                receive(root, args.provider, json.loads(raw), with_edits=getattr(args, "with_edits", False))
        except (ValueError, OSError, RecursionError):
            pass
        return {}
    if args.action == "signal":
        event = {k: getattr(args, k) for k in ("provider", "id", "role", "state", "task", "file")}
        if getattr(args, "this_thread", False):
            thread = os.getenv("CODEX_THREAD_ID")
            if not thread or args.provider != "codex":
                raise AgentBaseError("--this-thread requires a Codex thread.")
            event["thread"] = thread_key(thread)
        record(root, event)
        return {"recorded": True}
    if args.all_projects:
        observer = CombinedOffice(root, session_names=args.session_names) if args.current_codex else OfficeHub(session_names=args.session_names)
    elif args.session_names:
        raise AgentBaseError("--session-names requires --all-projects.")
    else:
        observer = CodexTree(root) if args.current_codex else None
    provider = getattr(args, "quota", None)
    providers = PROVIDERS if provider == "both" else [provider] if provider else []
    feed = [quota.Feed(name, quota.channel()) for name in providers]
    # Codex limits refresh every minute by default whenever the Codex feed is paired.
    refresh = "codex" in providers
    if getattr(args, "refresh_codex", False) and not refresh:
        raise AgentBaseError("--refresh-codex requires --quota codex or --quota both.")
    with server(root, args.port, observer, feed=feed) as http:
        stop = threading.Event()
        if refresh:
            codex_feed = next(item for item in feed if item.provider == "codex")
            threading.Thread(target=quota.refresh_codex, args=(codex_feed, stop), daemon=True).start()
        print(f"AgentBase Office  http://127.0.0.1:{http.server_port}/  (Ctrl+C to stop)", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
    return {"stopped": True}
