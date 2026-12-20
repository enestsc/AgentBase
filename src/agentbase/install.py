"""Hash-tracked installation with preflight conflict detection and managed blocks."""

from __future__ import annotations

import os
import re
from copy import deepcopy
from pathlib import Path

from . import __version__
from .adapters import instruction_bodies, render
from .catalog import PACKS
from .config import DEFAULT, load_config, validate_config
from .fs import AgentBaseError, batch_write, confined, digest, json_text, project_lock, read_json
from .integrity import verify

START = "<!-- agentbase:begin -->"
END = "<!-- agentbase:end -->"
MANIFEST = ".agentbase/manifest.json"
LOCAL = {".agentbase/policy.md", ".agentbase/licenses/superpowers.md", "AGENTS.md", "CLAUDE.md"}


def text_at(root: Path, name: str) -> str | None:
    path = confined(root, name)
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 2_000_000:
        raise AgentBaseError(f"Expected text file under 2 MB: {name}")
    return path.read_bytes().decode("utf-8")


def block_parts(text: str) -> tuple[str, str, str] | None:
    if START not in text and END not in text:
        return None
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise AgentBaseError("Malformed/duplicate AgentBase instruction markers; repair manually.")
    start, end = text.index(START), text.index(END) + len(END)
    return text[:start], text[start:end], text[end:]


def owned_path(name: str, kind: str) -> bool:
    if kind == "block":
        return name in ("AGENTS.md", "CLAUDE.md")
    return kind == "file" and bool(re.fullmatch(
        r"(?:\.agentbase/policy\.md|\.agentbase/licenses/superpowers\.md|\.agentbase/roles/[a-z0-9-]+\.md|"
        r"\.codex/agents/agentbase-[a-z0-9-]+\.toml|"
        r"\.(?:agents|claude)/skills/agentbase-[a-z0-9-]+/SKILL\.md|"
        r"\.claude/agents/agentbase-[a-z0-9-]+\.md)", name))


def load_manifest(root: Path) -> dict:
    value = read_json(confined(root, MANIFEST))
    keys = {"schema_version", "version", "files"}
    if value.get("layout") == "shared":
        keys.add("layout")
    if set(value) != keys or value["schema_version"] != 1:
        raise AgentBaseError("Unsupported manifest schema; no automatic migration is available.")
    if not isinstance(value["files"], dict) or not isinstance(value["version"], str):
        raise AgentBaseError("Invalid manifest.")
    for name, record in value["files"].items():
        if "layout" in value and name not in LOCAL:
            raise AgentBaseError("Unexpected shared project entry.")
        if (not isinstance(record, dict) or set(record) != {"kind", "sha256"} or
                not owned_path(name, record.get("kind")) or
                not isinstance(record.get("sha256"), str) or
                not re.fullmatch(r"[a-f0-9]{64}", record["sha256"])):
            raise AgentBaseError(f"Invalid managed manifest entry: {name}")
    return value


def verify_global(home: Path, providers: list[str]):
    if home == Path.home().resolve():
        for p, var in (("codex", "CODEX_HOME"), ("claude", "CLAUDE_CONFIG_DIR")):
            custom = os.environ.get(var)
            if p in providers and custom and Path(custom).absolute() != home / ("." + p):
                raise AgentBaseError(f"Global files cannot be verified with custom {var}.")
    if not verify(home, "both" if len(providers) == 2 else providers[0])["ok"]:
        raise AgentBaseError("Global files missing or edited. Verify the global installation before sharing.")


def selected_packs(files):
    return [pack for pack in PACKS if any(path.endswith(f"/skills/agentbase-{pack}/SKILL.md") for path in files)]


def prepare(root: Path, *, update: bool, packs=None, providers: list[str] | None = None, shared: bool = False,
            model_policy: str | None = None, before: dict | None = None) -> dict[str, str | None]:
    manifest_exists = confined(root, MANIFEST).exists()
    if update != manifest_exists:
        raise AgentBaseError("Already initialized; use update." if manifest_exists else "Not initialized; use init.")
    previous_manifest = text_at(root, MANIFEST)
    manifest = load_manifest(root) if update else {}
    old = manifest.get("files", {})
    if update:
        shared = manifest.get("layout") == "shared"
    if update and before is not None and not old:
        raise AgentBaseError("Installation removed.")
    config = load_config(root) if update else deepcopy(DEFAULT)
    if providers:
        config["providers"] = providers
    change_policy = model_policy is not None and model_policy != config["model_policy"]
    if change_policy:
        config = validate_config(config | {"model_policy": model_policy})
    if packs is None:
        packs = selected_packs(old)
    if shared and packs:
        raise AgentBaseError("Optional packs require a standalone project.")
    generated = render(config["providers"], packs=packs, model_policy=config["model_policy"])
    if shared:
        for name in generated.keys() - LOCAL:
            if confined(root, name).exists():
                raise AgentBaseError(f"Local adapter collision: {name}")
        generated = {k: v for k, v in generated.items() if k in LOCAL}
    blocks = instruction_bodies(config["providers"])
    desired = {name: ("file", body) for name, body in generated.items()}
    desired.update({name: ("block", f"{START}\n{body.rstrip()}\n{END}") for name, body in blocks.items()})
    current = {name: text_at(root, name) for name in sorted(set(desired) | set(old))}
    # Verify every old managed item before planning any writes or removals.
    for name, record in old.items():
        content = current[name]
        if content is None:
            raise AgentBaseError(f"Managed file missing: {name}; restore it before update.")
        if record["kind"] == "block":
            parts = block_parts(content)
            content = parts[1] if parts else ""
        # Tolerate CRLF conversion (Windows editors, git autocrlf).
        if digest(content.replace("\r\n", "\n")) != record["sha256"]:
            raise AgentBaseError(f"Local managed edit detected: {name}. Preserve/move the edit and restore the generated version before updating.")
    changes = {}
    records = {}
    for name, (kind, body) in desired.items():
        existing = current[name]
        if name not in old and existing is not None:
            if kind == "file" or block_parts(existing):
                raise AgentBaseError(f"Unmanaged file/marker collision: {name}")
        if kind == "block":
            parts = block_parts(existing) if existing is not None else None
            if parts:
                replacement = body.replace("\n", "\r\n") if "\r\n" in parts[1] else body
                content = parts[0] + replacement + parts[2]
            else:
                content = (existing or "") + ("\n\n" if existing else "") + body + "\n"
        else:
            content = body
        records[name] = {"kind": kind, "sha256": digest(body)}
        if content != existing:
            changes[name] = content
    for name, record in old.items():
        if name in desired:
            continue
        if record["kind"] == "block":
            parts = block_parts(current[name])
            changes[name] = parts[0] + parts[2]
        else:
            changes[name] = None
    if update and change_policy:
        changes[".agentbase/config.json"] = json_text(config)
    if not update:
        seeds = {
            ".agentbase/config.json": json_text(config),
            ".agentbase/tasks.json": json_text({"schema_version": 1, "tasks": []}),
            ".agentbase/memory/overview.md": "# Project overview\n\nNo project-specific overview recorded yet.\n",
        }
        for name, body in seeds.items():
            if confined(root, name).exists():
                raise AgentBaseError(f"Existing project state would be overwritten: {name}")
            changes[name] = body
    data = {"schema_version": 1, "version": __version__, "files": records}
    if shared:
        data["layout"] = "shared"
    manifest_body = json_text(data)
    if before is not None:
        before.update(current)
        before[MANIFEST] = previous_manifest
    if previous_manifest != manifest_body:
        changes[MANIFEST] = manifest_body  # Must be last: crash drift remains detectable.
    return changes


def check_inventory(root, manifest):
    config = load_config(root)
    generated = render(config["providers"], packs=selected_packs(manifest["files"]), model_policy=config["model_policy"])
    expected = set(generated) | set(instruction_bodies(config["providers"]))
    if manifest.get("layout") == "shared":
        expected &= LOCAL
    if set(manifest["files"]) != expected:
        raise AgentBaseError("Unexpected project inventory. Review project updates first.")
    return generated


def prepare_share(root: Path, before: dict) -> dict[str, str | None]:
    """Check tracking and packaged bytes independently. Never rewrite project state."""
    manifest = load_manifest(root)
    if selected_packs(manifest["files"]):
        raise AgentBaseError("Review update --no-packs before switching to shared adapters.")
    generated = check_inventory(root, manifest)
    prepare(root, update=True, before=before)
    if manifest.get("layout") == "shared":
        return {}
    changes = {}
    for name, body in generated.items():
        if name in LOCAL:
            continue
        if before[name].replace("\r\n", "\n") != body:
            raise AgentBaseError("Template changed. Review project updates first.")
        changes[name] = None
        del manifest["files"][name]
    changes[MANIFEST] = json_text(manifest | {"layout": "shared"})
    return changes


def prepare_uninstall(root: Path, *, purge: bool) -> dict[str, str | None]:
    """Yalnızca manifestteki yönetilen öğeleri geri alır; kullanıcı içeriğine dokunmaz."""
    if not confined(root, MANIFEST).exists():
        raise AgentBaseError("Not initialized; nothing to uninstall.")
    old = load_manifest(root)["files"]
    changes: dict[str, str | None] = {}
    for name, record in old.items():
        content = text_at(root, name)
        if content is None:
            continue  # Zaten yok; geri alınacak bir şey kalmadı.
        if record["kind"] == "file":
            # Yerel düzenlenmiş yönetilen dosya silinirse kullanıcı emeği kaybolur; update ile aynı koruma.
            if digest(content.replace("\r\n", "\n")) != record["sha256"]:
                raise AgentBaseError(f"Local managed edit detected: {name}. Preserve/move the edit before uninstalling.")
            changes[name] = None
            continue
        parts = block_parts(content)
        if not parts:
            continue
        before, block, after = parts
        if digest(block.replace("\r\n", "\n")) != record["sha256"]:
            raise AgentBaseError(f"Local managed edit detected: {name}. Preserve/move the edit before uninstalling.")
        # install() boş dosyada "blok\n", dolu dosyada "\n\nblok\n" ekler; bunu birebir geri al.
        if before == "" and after.strip() == "":
            changes[name] = None  # Dosyayı AgentBase yaratmıştı ve başka içerik yok.
        elif before.endswith("\n\n") and after == "\n":
            changes[name] = before[:-2]
        else:
            changes[name] = before + after
    if purge:
        base = confined(root, ".agentbase")
        if base.is_dir():
            for path in sorted(base.rglob("*")):
                if path.is_symlink():
                    raise AgentBaseError(f"Refusing linked project path: {path.name}")
                if path.is_file() and path.name != "write.lock":
                    changes[path.relative_to(root).as_posix()] = None
    else:
        # Durum (config/tasks/memory) korunur; boş manifest sonraki `update` ile yeniden kurulumu mümkün kılar.
        changes[MANIFEST] = json_text(load_manifest(root) | {"version": __version__, "files": {}})
    return changes


def uninstall(root: Path, *, purge: bool = False, dry_run: bool = False) -> dict:
    root = root.resolve()
    if not root.is_dir():
        raise AgentBaseError("Project directory must already exist.")
    if dry_run:
        changes = prepare_uninstall(root, purge=purge)
    else:
        with project_lock(root):
            changes = prepare_uninstall(root, purge=purge)
            batch_write(root, changes)
            # Boşalan dizinleri temizle (yalnızca boş olanlar; rmdir doluysa hata verir, biz yutarız).
            for name in sorted((n for n, b in changes.items() if b is None), reverse=True):
                parent = confined(root, name).parent
                while parent != root and parent.is_dir():
                    try:
                        parent.rmdir()
                    except OSError:
                        break
                    parent = parent.parent
        if purge:
            # write.lock kilidin içinde silinemediği için .agentbase en son, kilit kalkınca kaldırılır.
            try:
                confined(root, ".agentbase").rmdir()
            except OSError:
                pass
    return {"dry_run": dry_run, "purge": purge,
            "changes": [{"path": name, "action": "remove" if body is None else "write"}
                        for name, body in changes.items()]}


def install(root: Path, *, update: bool = False, packs=None, providers: list[str] | None = None, shared: bool = False,
            dry_run: bool = False, model_policy: str | None = None) -> dict:
    root = root.resolve()
    if not root.is_dir():
        raise AgentBaseError("Project directory must already exist.")
    if dry_run:
        changes = prepare(root, packs=packs, update=update, providers=providers, model_policy=model_policy, shared=shared)
    else:
        with project_lock(root):
            changes = prepare(root, packs=packs, update=update, providers=providers, model_policy=model_policy, shared=shared)
            batch_write(root, changes)
    return {"dry_run": dry_run, "version": __version__,
            "changes": [{"path": name, "action": "remove" if body is None else "write"}
                        for name, body in changes.items()]}
