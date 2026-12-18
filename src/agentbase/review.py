"""Offline, bounded change inventory. No Git diff drivers, hooks or project interpreters."""

import hashlib
import os
import re
import shutil
import stat
import subprocess
import threading
import time
from pathlib import Path

from .fs import AgentBaseError, confined

# Requirement, positive observation, negative observation. These are review prompts.
CONTROLS = {
    "permissions": ("Yetkilendirme", "Yetkili kullanıcı kendi kaydını görür.",
                    "Yetkisiz istek reddedilir ve kayıt değişmez."),
    "privacy": ("Veri gizliliği", "Yalnız onaylı alanlar görünür.",
                "Örnek gizli değer günlükte ve yanıtta bulunmaz."),
    "config": ("Güvenli ayarlar", "Doğrulanmış yerel ayar kabul edilir.",
               "Eksik izin veya geçersiz ayar erişim açmaz."),
    "dependencies": ("Bağımlılıklar", "Doğrulanmış kaynak ve sürüm kullanılır.",
                     "Parmak izi eşleşmeyen paket etkinleşmez."),
    "workflow": ("Otomasyon izinleri", "Onaylı adım yalnız kendi kapsamına yazar.",
                 "Güvenilmeyen girdi komut çalıştırmaz, sırları okuyamaz."),
    "ui": ("Arayüz ve erişim", "Kullanıcı izinli işlemi klavyeyle tamamlar.",
           "İzin dışı eylem sunucuda da reddedilir."),
    "integrity": ("Veri bütünlüğü", "Geçerli değişiklik bir kez uygulanır.",
                  "Geçersiz değişiklik önceki durumu korur."),
}
BASE = re.compile(r"(?:HEAD|[a-zA-Z0-9][\w./-]{0,100})(?:~\d{1,4})?", re.ASCII)
UNAVAILABLE = {"state": "unavailable", "changed": 0, "controls": []}


def categories(name):
    lower = name.casefold()
    filename = lower.rsplit("/", 1)[-1]
    tags = set()
    if re.search(r"auth|access|permission|credential|session|identity|security|policy|acl", lower):
        tags.add("permissions")
    if re.search(r"log|telemetry|metric|audit|privacy|personal|office|export|token|session", lower):
        tags.add("privacy")
    if re.search(r"(?:^|\.)env(?:\.|$)|config|setting|secret|\.ini$|\.toml$|\.ya?ml$", filename):
        tags.add("config")
    if re.search(r"lock|requirements|package\.json|pyproject\.toml|go\.mod|\.csproj|pom\.xml|cargo\.toml", filename):
        tags.add("dependencies")
    if re.search(r"\.github/|\.gitlab|workflow|dockerfile|jenkins|agents?\.md|skill\.md|\.ps1$|\.sh$", lower):
        tags.add("workflow")
    if lower.endswith((".html", ".htm", ".css", ".scss", ".jsx", ".tsx", ".vue", ".svelte", ".razor", ".xaml")):
        tags.add("ui")
    return tags or {"integrity"}


def _git(root, *args):
    # Resolve executable outside the inspected tree. No shell, no inherited Git overrides.
    paths = [p for p in os.get_exec_path() if Path(p).is_absolute()
             and not Path(p).resolve().is_relative_to(root)]
    binary = shutil.which("git.exe" if os.name == "nt" else "git", path=os.pathsep.join(paths))
    if not binary or not Path(binary).is_absolute() or Path(binary).resolve().is_relative_to(root):
        raise AgentBaseError("Git unavailable.")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS="0",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="")
    command = [binary, "--no-pager", "--no-replace-objects", "-c", "core.fsmonitor=false",
               "-c", "core.hooksPath=" + os.devnull, "--git-dir=" + str(root / ".git"),
               "--work-tree=" + str(root), *args]
    with subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0) as proc:
        timer = threading.Timer(6, proc.kill)
        timer.start()
        try:
            data = proc.stdout.read(4_000_001)
            if len(data) > 4_000_000 or proc.wait() != 0:
                raise AgentBaseError("Review listing unavailable.")
            return data
        finally:
            if proc.poll() is None:
                proc.kill()
            timer.cancel()


def _blob(body, size):
    return hashlib.new("sha256" if size == 64 else "sha1",
                       b"blob %d\0" % len(body) + body, usedforsecurity=False).hexdigest()


def overview(root, base="HEAD"):
    """Return control IDs and totals only. A clean inventory is never a security verdict."""
    if not BASE.fullmatch(base) or ".." in base or "//" in base:
        raise AgentBaseError("Expected a local Git revision.")
    try:
        root = Path(root).resolve()
        if not confined(root, ".git").is_dir():
            return UNAVAILABLE.copy()
        oid = _git(root, "rev-parse", "--verify", base + "^{commit}").strip().decode("ascii")
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", oid):
            raise AgentBaseError("Invalid revision.")
        previous = {}
        for entry in _git(root, "ls-tree", "-r", "-z", oid).split(b"\0"):
            if entry:
                metadata, name = entry.split(b"\t", 1)
                mode, kind, sha = metadata.split()
                if kind != b"blob" or mode not in (b"100644", b"100755"):
                    raise AgentBaseError("Unsupported entry.")
                previous[name.decode()] = (mode, sha.decode("ascii"))
        index = {}
        for entry in _git(root, "ls-files", "--stage", "-z").split(b"\0"):
            if entry:
                metadata, name = entry.split(b"\t", 1)
                mode, sha, stage = metadata.split()
                if stage != b"0" or mode not in (b"100644", b"100755"):
                    raise AgentBaseError("Unsupported index.")
                index[name.decode()] = (mode, sha.decode("ascii"))
        working = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
        names = previous.keys() | index.keys() | {n.decode() for n in working.split(b"\0") if n}
        if len(names) > 16000:
            raise AgentBaseError("Review scope too large.")
        remaining, deadline = 192 * 1024 * 1024, time.monotonic() + 15
        changed, controls = 0, set()
        revision = hashlib.sha256(oid.encode())
        for name in sorted(names):
            if time.monotonic() > deadline:
                raise AgentBaseError("Review timed out.")
            path = confined(root, name)
            new = b"removed"
            if path.exists():
                info = path.stat()
                if not stat.S_ISREG(info.st_mode) or info.st_size > min(remaining, 24 * 1024 * 1024):
                    raise AgentBaseError("Unsupported file.")
                with path.open("rb") as stream:
                    body = stream.read(info.st_size + 1)
                if len(body) != info.st_size or path.stat().st_mtime_ns != info.st_mtime_ns:
                    raise AgentBaseError("Workspace changed.")
                remaining -= len(body)
                mode = index.get(name, (None,))[0] if os.name == "nt" else (
                    b"100755" if info.st_mode & stat.S_IXUSR else b"100644")
                if previous.get(name) == index.get(name) == (mode, _blob(body, len(oid))):
                    continue
                new = (mode or b"-") + hashlib.sha256(body).digest()
            elif name not in previous and name not in index:
                continue
            revision.update(repr(index.get(name)).encode())
            revision.update(name.encode() + b"\0" + new)
            changed += 1
            controls.update(categories(name))
        return {"state": "review" if changed else "clean", "changed": changed, "revision": revision.hexdigest(),
                "controls": [{"id": key, "title": CONTROLS[key][0], "allowed": CONTROLS[key][1],
                              "denied": CONTROLS[key][2]} for key in sorted(controls)]}
    except (OSError, ValueError, subprocess.SubprocessError, RuntimeError):
        return UNAVAILABLE.copy()
