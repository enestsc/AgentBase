"""User-local AgentBase Office launcher for Windows."""
import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path


def active_release():
    settings = Path.home() / ".agentbase-updates/installed.json"
    if not settings.is_file():
        return ""
    release = json.loads(settings.read_text(encoding="utf-8"))["release"]
    if release and not re.fullmatch("[0-9a-f]{40}", release):
        raise ValueError("Invalid release.")
    return release


def bootstrap():
    # The stable entry point lives outside every version. Import only the selected package.
    sys.dont_write_bytecode = True
    sha = active_release()
    if sha:
        slot = Path.home().resolve() / ".agentbase-updates" / "versions" / sha
        package = slot / "agentbase/__init__.py"
        if not package.is_file() or package.resolve() != package or set(slot.iterdir()) != {slot / "agentbase"}:
            raise ValueError("Invalid update slot.")
        sys.path.insert(0, str(slot))
    return sha


if __name__ == "__main__":
    ACTIVE = bootstrap()

from agentbase import quota  # noqa: E402
from agentbase.fs import AgentBaseError  # noqa: E402
from agentbase.office import OfficeHub, asset, server  # noqa: E402
from agentbase.office_updates import UpdateActions  # noqa: E402
from agentbase.updates import UpdateCenter  # noqa: E402

HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}/"


def running():
    conn = HTTPConnection(HOST, PORT, timeout=5)
    try:
        conn.request("GET", "/")
        response = conn.getresponse()
        expected = asset("office.html").encode()
        if response.status != 200 or response.read(len(expected) + 1) != expected:
            raise RuntimeError
    except ConnectionRefusedError:
        return False
    finally:
        conn.close()
    conn = HTTPConnection(HOST, PORT, timeout=5)
    try:
        conn.request("GET", "/state")
        response = conn.getresponse()
        if response.status == 200:
            state = json.loads(response.read(8_000_000))
            if isinstance(state, dict) and isinstance(state.get("hub"), dict) and "agents" in state:
                return True
        raise RuntimeError
    finally:
        conn.close()


def quota_feeds():
    """Opt-in: only when a valid AGENTBASE_QUOTA_CHANNEL is set for this user."""
    try:
        quota.channel()
    except AgentBaseError:
        return []
    # Claude Desktop does not run the status line, so only Codex is paired for now.
    return [quota.Feed("codex", quota.channel())]


def serve():
    center = UpdateCenter(Path.home())
    actions = UpdateActions(center) if center.enabled else None
    feeds = quota_feeds()
    stop = threading.Event()
    if feeds:
        threading.Thread(target=quota.refresh_codex, args=(feeds[0], stop), daemon=True).start()
    with server(Path(__file__).resolve().parent, PORT, OfficeHub(session_names=True), updates=actions,
                feed=feeds or None) as http:
        http.timeout = 0.75
        while True:
            http.handle_request()
            if (actions and not actions.lock.locked() and not (center.directory / ".agentbase/write.lock").exists()
                    and active_release() != ACTIVE):
                break
    stop.set()
    start_server()


def start_server():
    return subprocess.Popen(
        [str(Path(sys.executable).with_name("pythonw.exe")), "-I", str(Path(__file__).resolve()), "--serve"],
        cwd=Path(__file__).resolve().parent,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def launch():
    if not running():
        child = start_server()
        for _ in range(20):
            time.sleep(.2)
            if running():
                break
            if child.poll() is not None:
                raise RuntimeError
        else:
            raise RuntimeError


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    mode.add_argument("--no-open", action="store_true", help="Print the local address without opening a tab.")
    args = parser.parse_args()
    try:
        if args.serve:
            serve()
            return 0
        launch()
        if not args.no_open:
            os.startfile(URL)
        if sys.stdout:
            print(URL)
        return 0
    except (OSError, HTTPException, ValueError, RuntimeError):
        msg = "AgentBase Ofis açılamadı. 127.0.0.1:8765 adresini ve kurulumunuzu kontrol edin."
        if sys.stderr:
            print(msg, file=sys.stderr)
        elif not args.serve:
            ctypes.windll.user32.MessageBoxW(None, msg, "AgentBase", 16)
        return 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--cli"]:
        from agentbase.cli import main as cli
        del sys.argv[1]
        sys.exit(cli(managed=True))
    sys.exit(main())
