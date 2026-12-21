"""Public CLI. Structured output is JSON except for human-oriented reports."""

from __future__ import annotations

import argparse
import shutil
import sys
import tomllib
from pathlib import Path

from . import __version__, local, memory, office, orchestrator, security, tasks
from .brief import task_brief
from .catalog import PACKS, asset, explainer, external, role_prompt, roles, skills
from .config import DEFAULT, MODEL_POLICIES, limits, load_config, validate_config
from .context import retrieve
from .explain import project_report, report_changes
from .fs import AgentBaseError, batch_write, confined, json_text, project_lock, read_json
from .install import MANIFEST, install, load_manifest, prepare, selected_packs, uninstall, verify_global


def parser() -> argparse.ArgumentParser:
    app = argparse.ArgumentParser(prog="agentbase", description="Provider-native workflows and safe local coordination.")
    app.add_argument("--version", action="version", version=__version__)
    app.add_argument("--project", type=Path, default=Path.cwd(), help="Existing project root (default: current directory)")
    commands = app.add_subparsers(dest="command", required=True)
    commands.add_parser("runtime", help="Report the running CLI and the active global revision")
    library = commands.add_parser("library", help="Inspect verified optional skill policies and source revisions")
    operation = library.add_mutually_exclusive_group()
    operation.add_argument("--online", action="store_true", help="Check known GitHub sources for updates")
    operation.add_argument("--automatic", action="store_true")
    operation.add_argument("--manual", action="store_true")
    operation.add_argument("--catalog", action="store_true", help="List reviewed third-party skills and tools")
    library.add_argument("--dry-run", action="store_true")
    suggest = commands.add_parser("recommend", help="Preview task-specific installed skills and specialists locally")
    suggest.add_argument("--goal", required=True)
    suggest.add_argument("--provider", choices=("codex", "claude"), default="codex")
    design = commands.add_parser("design", help="Export the offline browser audit or validate saved viewport results")
    design_action = design.add_mutually_exclusive_group(required=True)
    design_action.add_argument("--script", action="store_true")
    design_action.add_argument("--file", type=Path, action="append")
    routing = commands.add_parser("routing", help="Manage user-level Codex and Claude guidance")
    switch = routing.add_mutually_exclusive_group(required=True)
    switch.add_argument("--enable", action="store_true")
    switch.add_argument("--disable", action="store_true")
    routing.add_argument("--dry-run", action="store_true")
    office.register_parser(commands)
    security.register_parser(commands)
    lead = commands.add_parser("orchestrate", help="Preview a specialist task plan without starting workers")
    lead.add_argument("track", choices=list(orchestrator.TRACKS))
    lead.add_argument("--goal", required=True, help="Observable outcome")
    lead.add_argument("--read", action="append", required=True, help="Input path, repeatable")
    lead.add_argument("--write", action="append", required=True, help="Output path (isolated tests for security), repeatable")
    lead.add_argument("--apply", action="store_true", help="Import the plan into an initialized project")
    init = commands.add_parser("init", help="Install minimal project integration; preserve existing instructions")
    init.add_argument("--provider", choices=("codex", "claude", "both"), default="both")
    init.add_argument("--dry-run", action="store_true")
    init.add_argument("--standalone", action="store_true", help="Keep provider files in the project")
    projects = commands.add_parser("projects", help="Discover installed projects or migrate one registered project")
    projects.add_argument("--share", action="store_true", help="Use global skills and agents in --project")
    projects.add_argument("--dry-run", action="store_true")
    update = commands.add_parser("update", help="Regenerate managed files after upgrading the CLI")
    update.add_argument("--dry-run", action="store_true")
    upgrade = commands.add_parser("upgrade", help="Manage this user's global installation and enrolled projects")
    mode = upgrade.add_mutually_exclusive_group()
    for option in ("enable", "register", "unregister", "rollback", "dry-run"):
        mode.add_argument("--" + option, action="store_true")
    upgrade.add_argument("--all-projects", action="store_true", help="Also update enrolled projects")
    upgrade.add_argument("--offline", action="store_true", help="Use the installed build")
    upgrade.add_argument("--installed-commit", default="", help="Record the initial trusted build with --enable")
    update.add_argument("--no-packs", action="store_true", help="Remove standalone packs")
    for command in (init, update):
        command.add_argument("--pack", choices=PACKS, action="append", help="Select standalone packs (repeat for the full selection)")
        command.add_argument("--model-policy", choices=MODEL_POLICIES,
                             help="Use role recommendations or omit model and effort fields for host defaults")
    remove = commands.add_parser("uninstall", help="Remove AgentBase-managed files and blocks; user content is preserved")
    remove.add_argument("--dry-run", action="store_true")
    remove.add_argument("--purge", action="store_true", help="Also delete .agentbase state (config, tasks, memory, reports)")
    commands.add_parser("doctor", help="Offline configuration, ownership and installation diagnostics")
    configure = commands.add_parser("configure", help="Change validated context/execution settings")
    configure.add_argument("--profile", choices=("minimal", "balanced", "deep"))
    configure.add_argument("--mode", choices=("sequential", "safe-parallel"))
    configure.add_argument("--max-concurrency", type=int)
    role = commands.add_parser("roles", help="List roles or show a canonical role")
    role.add_argument("--role", choices=[r["id"] for r in roles()] + ["explainer-video"])
    commands.add_parser("skills", help="List available progressively loaded skills")
    context = commands.add_parser("context", help="Retrieve explicitly selected files within a context budget")
    context.add_argument("paths", nargs="+")
    explain = commands.add_parser("explain", help="Generate an evidence-backed structural map; no model calls")
    explain.add_argument("--write", action="store_true", help="Write the marked .agentbase/reports/project.md")
    task = commands.add_parser("tasks", help="Validate, schedule and transition a dependency DAG")
    tc = task.add_subparsers(dest="task_command", required=True)
    for name in ("validate", "import"):
        sub = tc.add_parser(name)
        sub.add_argument("--file", required=name == "import", type=Path)
    tc.add_parser("sync")
    show = tc.add_parser("show", help="Inspect the plan or a single task including its handoff")
    show.add_argument("--id")
    ready = tc.add_parser("ready", help="Propose a compatible batch, longest downstream chain first")
    ready.add_argument("--explain", action="store_true", help="Explain selections and waiting tasks")
    for name, help_text in (("brief", "Preview one task without changing state"),
                            ("start", "Claim a pending or ready task and return its brief without launching a worker")):
        sub = tc.add_parser(name, help=help_text)
        sub.add_argument("id")
        sub.add_argument("--context", action="append", metavar="PATH", help="Attach one in-scope file, repeatable")
    archive = tc.add_parser("archive", help="Archive a fully completed plan and clear the active task list")
    archive.add_argument("--dry-run", action="store_true")
    hv = tc.add_parser("validate-handoff", help="Validate a worker handoff against its current task scope")
    hv.add_argument("--file", required=True, type=Path)
    trans = tc.add_parser("transition")
    trans.add_argument("id")
    trans.add_argument("status", choices=list(tasks.TRANSITIONS))
    trans.add_argument("--evidence", action="append")
    trans.add_argument("--reason", default="")
    trans.add_argument("--handoff-file", type=Path)
    trans.add_argument("--security-file", type=Path, help="Control report required for security-verifier completion")
    trans.add_argument("--revision", help="Expected security report revision")
    trans.add_argument("--require", action="append", help="Required security control ID, repeatable")
    mem = commands.add_parser("memory", help="Evidence-backed notes, state synchronization and handoff")
    mc = mem.add_subparsers(dest="memory_command", required=True)
    note = mc.add_parser("note")
    note.add_argument("category", choices=memory.CATEGORIES)
    note.add_argument("--text", required=True)
    note.add_argument("--evidence", required=True, help="Project-relative file:line")
    ms = mc.add_parser("sync")
    ms.add_argument("--deep", action="store_true")
    mc.add_parser("handoff")
    mc.add_parser("list", help="List tracked note IDs; manual and legacy notes are preserved")
    for name in ("prune", "supersede"):
        sub = mc.add_parser(name)
        sub.add_argument("--id", required=True, action="append" if name == "prune" else "store")
        sub.add_argument("--reason", required=True)
        sub.add_argument("--dry-run", action="store_true")
        if name == "supersede":
            sub.add_argument("--text", required=True)
            sub.add_argument("--evidence", required=True)
    loc = commands.add_parser("local", help="Explicit opt-in loopback Ollama proposal; no file mutations")
    loc.add_argument("action", choices=("summarize", "classify"))
    loc.add_argument("--input", required=True)
    loc.add_argument("--consent", action="store_true")
    return app


def doctor(root: Path) -> dict:
    issues, warnings = [], []
    config = load_config(root)
    manifest = load_manifest(root)
    layout = manifest.get("layout", "standalone")
    try:
        if layout == "shared":
            verify_global(Path.home(), config["providers"])
        pending = prepare(root, update=True)
        if pending:
            warnings.append("Generated content differs from this CLI; run update --dry-run after reviewing version changes.")
    except AgentBaseError as exc:
        issues.append(str(exc))
    try:
        plan = tasks.load_plan(root)
        legacy = [t["id"] for t in plan["tasks"] if t["status"] == "completed" and "handoff" not in t]
        if legacy:
            warnings.append("Legacy completed tasks lack validated handoffs: " + ", ".join(legacy))
    except AgentBaseError as exc:
        issues.append(str(exc))
    for name, record in manifest["files"].items():
        if name.endswith(".toml") and record["kind"] == "file":
            try:
                tomllib.loads(confined(root, name).read_text(encoding="utf-8"))
            except (OSError, tomllib.TOMLDecodeError) as exc:
                issues.append(f"Invalid native TOML: {name}: {exc}")
    if confined(root, "AGENTS.override.md").exists():
        warnings.append("AGENTS.override.md may shadow the root AGENTS.md bootstrap in Codex.")
    if confined(root, ".agentbase/write.lock").exists():
        warnings.append("A writer lock exists; inspect the PID if no AgentBase command is active.")
    if config["local_model"]["enabled"]:
        local.endpoint_url(config["local_model"]["endpoint"])
        warnings.append("Local model enabled; calls still require --consent. Ollama server locality is user-managed.")
    return {"ok": not issues, "layout": layout, "version": __version__, "installed_version": manifest["version"],
            "issues": issues, "warnings": warnings, "context_limits": limits(config), "model_policy": config["model_policy"],
            "native_executables": {p: bool(shutil.which(p)) for p in config["providers"]},
            "runtime_note": "Discovery/permissions/concurrency must be verified in the host. No native model session was executed."}


def run(args: argparse.Namespace) -> dict | str:
    root = args.project.resolve()
    if args.command == "recommend":
        from .recommend import recommend
        return recommend(root, Path.home().resolve(), args.goal, args.provider)
    if args.command == "design":
        from .design import validate
        return ("(" + asset("office-design.js") + ")()") if args.script else validate(args.file)
    if args.command == "library" and args.catalog:
        return external()
    if args.command == "library":
        from .skill_updates import inventory
        from .updates import UpdateCenter
        center = UpdateCenter(Path.home())
        if args.automatic or args.manual:
            if not center.enabled:
                raise AgentBaseError("Enable the managed installation first.")
            return center.skill_mode(args.automatic, dry_run=args.dry_run)
        return inventory(center.home, args.online)
    if args.command == "office":
        return office.run(args, root)
    if args.command in ("upgrade", "projects", "runtime", "routing"):
        from . import routing
        from .updates import UpdateCenter
        if args.command == "runtime" and not getattr(args, "managed", False):
            return {"cli": "standalone", "version": __version__, "revision": ""}
        center = UpdateCenter(Path.home())
        if args.command == "upgrade" and args.enable:
            return center.enable(args.installed_commit)
        if not center.enabled:
            raise AgentBaseError("Enable first with agentbase upgrade --enable.")
        if args.command == "runtime":
            center._check_runtime()
            state = center.installed()
            return {"cli": "global", "version": __version__, "revision": state["release"] or state["base"],
                    "routing": routing.status(center.home, state)}
        if args.command == "routing":
            return center.routing(args.enable, dry_run=args.dry_run)
        if args.command == "projects":
            from .projects import inventory
            if args.share:
                return center.share(args.project, dry_run=args.dry_run)
            return inventory(center)
        if args.register or args.unregister:
            return center.register(args.project, remove=args.unregister)
        if args.rollback:
            return center.restore()
        if args.offline:
            return center.preview(args.all_projects) if args.dry_run else center.apply(args.all_projects)
        from .releases import upgrade
        return upgrade(center, args.all_projects, args.dry_run)
    if args.command == "security":
        return security.run(args)
    if args.command == "orchestrate":
        plan = orchestrator.propose(args.track, args.goal, args.read, args.write)
        if args.apply:
            if not confined(root, ".agentbase/config.json").is_file():
                raise AgentBaseError("Project is not initialized. Run agentbase init first.")
            return tasks.import_plan(root, plan)
        return plan
    # Harici plan doğrulaması bağımsızdır; proje işlemleri önce kurulum ister.
    standalone_plan = args.command == "tasks" and args.task_command == "validate" and args.file
    if args.command in {"explain", "context", "memory", "tasks"} and not standalone_plan:
        if not confined(root, ".agentbase/config.json").is_file():
            raise AgentBaseError("Project is not initialized; first run `agentbase init` (önce `agentbase init` çalıştır).")
    if args.command == "init":
        providers = ["codex", "claude"] if args.provider == "both" else [args.provider]
        from .updates import UpdateCenter
        shared = getattr(args, "managed", False) and not args.standalone and UpdateCenter(Path.home()).enabled
        if shared:
            verify_global(Path.home(), providers)
        return install(root, packs=args.pack, providers=providers, dry_run=args.dry_run, model_policy=args.model_policy, shared=shared)
    if args.command == "update":
        if getattr(args, "managed", False):
            from .compatibility import check_project
            check_project(root)
        if args.no_packs and args.pack:
            raise AgentBaseError("Choose --pack or --no-packs.")
        return install(root, packs=[] if args.no_packs else args.pack, update=True, dry_run=args.dry_run, model_policy=args.model_policy)
    if args.command == "uninstall":
        return uninstall(root, purge=args.purge, dry_run=args.dry_run)
    if args.command == "doctor":
        return doctor(root)
    if args.command in ("roles", "skills"):
        packs = selected_packs(load_manifest(root)["files"]) if confined(root, MANIFEST).is_file() else []
        if args.command == "skills":
            return {"skills": list(skills()) + ["agentbase-" + pack for pack in packs]}
        available = roles()
        if "explainer-video" in packs or args.role == "explainer-video":
            available.append(explainer())
        return role_prompt(next(r for r in available if r["id"] == args.role)) if args.role else {
            "orchestrator": "The primary host session", "roles": available}
    if args.command == "configure":
        with project_lock(root):
            config = load_config(root)
            if args.profile:
                config["context_profile"] = args.profile
            if args.mode:
                config["execution"]["mode"] = args.mode
            if args.max_concurrency is not None:
                config["execution"]["max_concurrency"] = args.max_concurrency
            validate_config(config)
            tasks.validate_plan(read_json(confined(root, tasks.PLAN)), config)
            batch_write(root, {".agentbase/config.json": json_text(config)})
        return config
    if args.command == "tasks":
        if args.task_command in ("brief", "start"):
            return task_brief(root, args.id, start=args.task_command == "start", paths=args.context)
        if args.task_command == "archive":
            return tasks.archive(root, dry_run=args.dry_run)
        if args.task_command == "validate-handoff":
            value = read_json(args.file)
            target = next((t for t in tasks.load_plan(root)["tasks"] if t["id"] == value.get("task_id")), None)
            if target is None:
                raise AgentBaseError("Unknown handoff task_id.")
            tasks.validate_handoff(value, target, load_config(root))
            return {"valid": True, "task_id": target["id"], "checks_executed": False}
        if args.task_command == "validate":
            config = load_config(root) if confined(root, ".agentbase/config.json").exists() else DEFAULT
            plan = tasks.validate_plan(read_json(args.file), config) if args.file else tasks.load_plan(root)
            return {"valid": True, "tasks": len(plan["tasks"]), "legacy_completed_without_handoff":
                    [t["id"] for t in plan["tasks"] if t["status"] == "completed" and "handoff" not in t]}
        if args.task_command == "import":
            return tasks.import_plan(root, read_json(args.file))
        if args.task_command == "sync":
            return tasks.sync(root)
        if args.task_command == "transition":
            return tasks.transition(root, args.id, args.status, evidence=args.evidence, reason=args.reason,
                                    security_file=args.security_file, revision=args.revision, required=args.require,
                                    handoff=read_json(args.handoff_file) if args.handoff_file else None)
        if args.task_command == "ready":
            config = load_config(root)
            return tasks.schedule_report(read_json(confined(root, tasks.PLAN)), config, explain=args.explain)
        plan = tasks.load_plan(root)
        if args.id is not None:
            for task in plan["tasks"]:
                if task["id"] == args.id:
                    return task
            raise AgentBaseError(f"Unknown task: {args.id}")
        return plan
    if args.command == "context":
        return retrieve(root, args.paths, load_config(root))
    if args.command == "explain":
        if args.write:
            with project_lock(root):
                report, _ = project_report(root, load_config(root))
                batch_write(root, report_changes(root, report))
            return {"written": ".agentbase/reports/project.md"}
        return project_report(root, load_config(root))[0]
    if args.command == "memory":
        if args.memory_command == "list":
            return memory.list_notes(root)
        if args.memory_command in {"prune", "supersede"}:
            replace = args.memory_command == "supersede"
            return memory.maintain(root, [args.id] if replace else args.id, args.reason,
                                   text=args.text if replace else None,
                                   evidence=args.evidence if replace else None, dry_run=args.dry_run)
        if args.memory_command == "sync":
            return memory.sync_memory(root, deep=args.deep)
        if args.memory_command == "note":
            return memory.note(root, args.category, args.text, args.evidence)
        return memory.handoff(root)
    if args.command == "local":
        config = load_config(root)
        url, payload = local.prepare_request(root, config, args.action, args.input, consent=args.consent)
        print(f"Sending reviewed input {args.input!r} to {url}, model {payload['model']!r} (proposal only).", file=sys.stderr)
        return local.request(url, payload, config["local_model"]["timeout_seconds"])
    raise AgentBaseError("Unknown command.")


def main(argv: list[str] | None = None, *, managed=False) -> int:
    # Windows pipes may otherwise fail to encode a brief after its task has been claimed.
    if argv is None:
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", newline="\n")
    args = parser().parse_args(argv)
    args.managed = managed
    try:
        result = run(args)
        if managed and args.command in ("init", "uninstall") and not args.dry_run:
            from .updates import UpdateCenter
            center = UpdateCenter(Path.home())
            if center.enabled:
                try:
                    center.register(args.project, remove=args.command == "uninstall")
                    result["registered"] = args.command == "init"
                except (OSError, ValueError):
                    result["registry_warning"] = "Could not update enrollment. Check agentbase upgrade --help."
        output = result if isinstance(result, str) else json_text(result)
        print(output, end="" if output.endswith("\n") else "\n")
        return 1 if isinstance(result, dict) and result.get("ok") is False else 0
    except (AgentBaseError, OSError, UnicodeError) as exc:
        print(json_text({"error": str(exc)}), file=sys.stderr, end="")
        return 2
    except KeyboardInterrupt:
        print("Interrupted; inspect doctor and task state before resuming.", file=sys.stderr)
        return 130
