"""User-local AgentBase Office launcher for Windows."""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from agentbase.office import OfficeHub, asset, server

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


def serve():
    with server(Path(__file__).resolve().parent, PORT, OfficeHub(session_names=True)) as http:
        http.serve_forever()


def launch():
    if not running():
        child = subprocess.Popen(
            [str(Path(sys.executable).with_name("pythonw.exe")), "-I", str(Path(__file__).resolve()), "--serve"],
            cwd=Path(__file__).resolve().parent,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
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
    sys.exit(main())
