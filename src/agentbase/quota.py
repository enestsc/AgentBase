"""Explicitly paired Office feeds. Never persist provider messages."""

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory

from .fs import AgentBaseError

WINDOWS = {"five_hour": 300, "seven_day": 10080}


def mapping(value):
    return value if isinstance(value, dict) else {}


def extract(provider, payload):
    """Allowlist only percentages and epoch seconds before loopback transfer."""
    payload = mapping(payload)
    if provider == "codex":
        buckets = mapping(payload.get("rateLimitsByLimitId"))
        limits = mapping(buckets.get("codex") if buckets else payload.get("rateLimits"))
        if limits.get("limitId") not in (None, "codex"):
            return {}
        windows = [mapping(limits.get(k)) for k in ("primary", "secondary")]
        return {key: [w.get("usedPercent"), w.get("resetsAt")]
                for key, minutes in WINDOWS.items() for w in windows if w.get("windowDurationMins") == minutes}
    limits = mapping(payload.get("rate_limits"))
    return {key: [w.get("used_percentage"), w.get("resets_at")]
            for key in WINDOWS if (w := mapping(limits.get(key)))}


def clean(values):
    result = {}
    for key in WINDOWS:
        pair = mapping(values).get(key)
        if isinstance(pair, list) and len(pair) == 2:
            used, reset = pair
            if type(used) in (float, int) and 0 <= used <= 100 and type(reset) is int and 0 < reset < 10**10:
                result[key] = [used, reset]
    return result


class Feed:
    def __init__(self, provider, channel):
        self.provider = provider
        self.channel = channel
        self.sample = ("missing", None, {})

    def receive(self, message):
        state = mapping(message).get("state")
        if self.provider == "claude" and state == "screen":
            # The user supplied a reading from the Pro usage panel, not a status line.
            at = message.get("at")
            if type(at) is not int or not 0 <= int(time.time()) - at < 300:
                raise ValueError("A recent observation time is required.")
            values = clean(message.get("values"))
            if not values or (self.sample[1] is not None and at <= self.sample[1]):
                raise ValueError("Missing or superseded observation.")
            self.sample = ("screen", at, values)
            return
        values = clean(mapping(message).get("values")) if state == "ok" else {}
        # A status line can replay the cached response on every keystroke.
        if self.provider == "claude" and self.sample[0] != "screen" and values and values == self.sample[2]:
            return
        label = state if state in ("offline", "loading") else "missing"
        if values:
            self.sample = (label, int(time.time()), values)
        elif self.sample[0] != "screen":
            # Keep the last good reading and its receipt time; only the status changes.
            self.sample = (label, self.sample[1], self.sample[2])

    def snapshot(self, now):
        state, at, values = self.sample
        live = {key: {"remaining": round(100 - used, 2), "reset": reset}
                for key, (used, reset) in values.items() if reset > now}
        if state == "screen":
            if at > now:
                live = {}
            return {"provider": self.provider, "source": "screen", "at": at, "windows": live,
                    "state": "stale" if now - at >= 300 or not live else "manual"}
        fresh = False
        if at is not None:
            if not 0 <= now - at:
                live = {}
            fresh = now - at < 300 and bool(live)
            if not live or (state not in ("offline", "loading") and not fresh):
                state = "stale"
            elif state not in ("offline", "loading"):
                state = "ok" if len(live) == 2 else "partial"
        return {"provider": self.provider, "state": state, "at": at, "windows": live, "fresh": fresh}


BUNDLED_CODEX = ("/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex",
                 "~/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex")


def windows_store_codex():
    """Codex desktop ships codex.exe inside a versioned, unlistable WindowsApps folder.

    Dizin listelenemediği için glob çalışmaz; paket konumunu Windows'tan isteriz.
    Yol sürümle değiştiği için sabit yazılmaz."""
    if os.name != "nt":
        return ""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1).InstallLocation"],
            capture_output=True, text=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""
    candidate = os.path.join(out, "app", "resources", "codex.exe") if out else ""
    return candidate if candidate and os.path.isfile(candidate) else ""


def codex_binary():
    """PATH first, then the CLI bundled in the ChatGPT/Codex desktop app (macOS, Windows)."""
    found = shutil.which("codex")
    if found:
        return found
    for candidate in map(os.path.expanduser, BUNDLED_CODEX):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return windows_store_codex() or "codex"


def codex_limits():
    """Initialize stdio before reading limits. No thread, turn or account details."""
    with TemporaryDirectory() as cwd, subprocess.Popen(
        [codex_binary(), "app-server", "--listen", "stdio://", "-c", "analytics.enabled=false",
         "-c", 'otel.exporter="none"', "-c", 'otel.trace_exporter="none"'],
        cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as proc:
        timer = threading.Timer(12, proc.kill)
        timer.start()

        def send(message):
            proc.stdin.write(json.dumps(message).encode() + b"\n")
            proc.stdin.flush()

        def response(request_id):
            for _ in range(64):
                line = proc.stdout.readline(1_000_001)
                if not line or len(line) > 1_000_000:
                    break
                row = mapping(json.loads(line))
                if row.get("id") == request_id and "method" not in row:
                    if "result" in row:
                        return row["result"]
                    break
            raise ValueError("Quota unavailable")

        try:
            send({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "agentbase", "version": "1"}}})
            response(1)
            send({"method": "initialized"})
            send({"id": 2, "method": "account/rateLimits/read"})
            return response(2)
        finally:
            timer.cancel()
            proc.kill()


def refresh_codex(feed, stop):
    """Opt-in reads from the selected CLI account, independent of HTTP requests."""
    while not stop.is_set():
        try:
            values = clean(extract("codex", codex_limits()))
            feed.receive({"state": "ok", "values": values})
        except (ValueError, OSError, RecursionError, subprocess.SubprocessError):
            feed.receive({"state": "offline"})
        stop.wait(60)


PAIR_FILE = ".agentbase-quota-channel"


def pair_path():
    return Path.home() / PAIR_FILE


def stored_channel():
    """Read the per-user pairing file. Reject links, other owners and shared access."""
    path = pair_path()
    try:
        info = path.lstat()
        if (not path.is_file() or path.is_symlink() or info.st_size > 64
                or (os.name != "nt" and (info.st_uid != os.getuid() or info.st_mode & 0o077))):
            return ""
        return path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return ""


def channel():
    """Environment value first, then the private per-user file."""
    value = os.getenv("AGENTBASE_QUOTA_CHANNEL", "") or stored_channel()
    if not re.fullmatch("[a-f0-9]{32}", value):
        raise AgentBaseError("Run `agentbase office quota-pair` or set AGENTBASE_QUOTA_CHANNEL.")
    return value


def pair(rotate=False):
    """Create the pairing file once. Rotate it when switching accounts."""
    path = pair_path()
    if stored_channel() and not rotate:
        return "Quota pairing already exists"
    path.unlink(missing_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="ascii") as handle:
        handle.write(secrets.token_hex(16))
    return "Quota pairing created" if not rotate else "Quota pairing rotated"


def publish(provider, port):
    def post(state, values=None):
        client = HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            client.request("POST", "/quota/" + provider, json.dumps({"state": state, "values": values}),
                           {"X-AgentBase-Channel": channel()})
            if client.getresponse().status != 204:
                raise OSError
        finally:
            client.close()

    try:
        try:
            if provider == "codex":
                post("loading")
                data = codex_limits()
            else:
                data = json.loads(sys.stdin.buffer.read(1_000_001))
            values = clean(extract(provider, data))
        except (ValueError, OSError, RecursionError, subprocess.SubprocessError):
            post("offline")
            return "Quota unavailable"
        post("ok", values)
        return "Quota received" if values else "Quota missing"
    except (OSError, HTTPException):
        return "Office offline or unpaired"
