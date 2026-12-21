# User-wide installation

The core wheel provides 23 AgentBase skills and 19 specialist roles. The main
session owns coordination. A role definition does not consume a worker slot.
The host sets actual concurrency. AgentBase task scheduling defaults to one
worker, and safe parallel mode accepts a limit between 1 and 32 for compatible
readers. The dashboard observes existing sessions independently.

## Prepare the files

With AgentBase installed, run `python scripts/stage_user.py build/user-preview`
from this checkout. The command requires a new output directory. Inspect the
result before copying the intended folders to your home directory.

| Target under the home directory | Purpose |
|---|---|
| [`.agents/skills`](https://developers.openai.com/codex/skills/) | Codex user skills |
| [`.codex/agents`](https://developers.openai.com/codex/subagents/) | Codex user agents |
| [`.claude/skills`](https://code.claude.com/docs/en/skills) | Claude Code personal skills |
| [`.claude/agents`](https://code.claude.com/docs/en/sub-agents) | Claude Code personal subagents |

Keep unrelated files intact and compare existing entries before replacing them.
These roles inherit model selection. Copying the adapters leaves global instructions,
hooks, API keys and provider permissions unchanged. Avoid duplicate names in project installations.
Use `$agentbase-office` in Codex and `/agentbase-office` in Claude Code.

## Optional upstream originals

The preparation script reads pinned Git objects from local checkouts. To
include the originals, provide these folders under a single reference directory.
The [revision lock](../scripts/stage_user.py) contains full commit hashes. A
shallow clone must contain the referenced commit.

### Check installed files

Use `agentbase security skills` for the core user install. Add `--provider codex`
or `--provider claude` to check one host. Add `--with-upstream` for the full set.
The offline check covers only the default user folders above. Other skill names,
custom homes, project overrides, host permissions and the wheel itself are outside
its scope. A mismatch exits with code 1. Inspect the diff before running that skill.

Full staging with `--refs` writes a candidate `skill-lock.json` inside the new
preview. Maintainers should review source revisions, licenses and changes to
helpers and permissions before updating the packaged lock. Never generate the
reference from a live installation. Each fingerprint covers relative entries and
SHA-256 file digests with CRLF normalized to LF in UTF-8 text. Linked paths,
special files and oversized trees are rejected. The per-entry limits are 512
entries, depth 12, 4 MB per file and 20 MB total.

### Pinned sources

| Checkout folder | Project | Selection |
|---|---|---|
| upstream-superpowers | [Superpowers](https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195) | 14 of 15; `using-superpowers` is left out ([review](skill-review.md)) |
| ref-ui-ux-pro-max | [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/80b938ed) | ui-ux-pro-max, from `.claude/skills` |
| ref-skills | [Emil Kowalski](https://github.com/emilkowalski/skills/tree/82d613b20ae1ef6e8c1951232d8f8edabf784f95) | emil-design-eng, animate, animation-performance, fix-layout-shift, interrupt-ui, review-animations |
| ref-hallmark | [Hallmark](https://github.com/Nutlope/hallmark/tree/04977e15f3dfd6ee4b74c887dac3eb52665d6c92) | hallmark |
| ref-andrej-karpathy-skills | [Multica](https://github.com/multica-ai/andrej-karpathy-skills/tree/2c606141936f1eeef17fa3043a72095b4765b9c2) | karpathy-guidelines |

Run `python scripts/stage_user.py build/user-full --refs build/references`
when those checkouts are in `build/references`. The command packages the skill
directories and credits locally. It installs no vendor plugins or hooks. Each
upstream skill initially requires explicit invocation. Review bundled
scripts and runtime requirements before running them. Some workflows require
Bash, Node, extra tools or a separate approval. Use `$brainstorming` or
`/brainstorming` to select a specific original. Use `agentbase-workflow`
to choose an approach across design, development, verification and delivery.

With the managed launcher and the complete verified pack, preview
`agentbase library --automatic --dry-run`, then use `agentbase library --automatic`.
The launcher backs up 23 Codex policy files and 23 Claude frontmatter files
when switching both providers from the initial mode. It accepts only the
packaged fingerprints. `agentbase library --manual` reverses this choice.
Start new sessions to reload discovery. The host still decides what to load.
The equivalent control is **Beceriler → Kaynaklar**. This setting is separate
from the managed routing instructions. `agentbase library --online` checks the
five public sources and the Cloudflare reference on GitHub. It does not install
or execute upstream changes. New source revisions require a reviewed package.

[Cloudflare's audit workflow](https://github.com/cloudflare/security-audit-skill/tree/ff8913ca900023b4b50b7d0db54fb9c321d7d29f)
informed the separation of evidence collection and verification. AgentBase
uses its own [defensive workflow](security-controls.md) with isolated checks.
No Cloudflare executables, prompts or credentials are installed.

## Windows office

Run `python scripts/office_launcher.py --no-open` using an interpreter with
the AgentBase wheel installed. It checks port 8765 on loopback, reuses a
compatible dashboard or launches a hidden background server. Omitting
`--no-open` opens the system browser. The Windows launcher includes local
session display names. Use `agentbase office --all-projects` in a terminal
for a version without names. Do not expose the port to a network.

For login startup, a per-user Startup shortcut can target that environment's
`pythonw.exe` with arguments `-I "ABSOLUTE_PATH_TO_LAUNCHER" --no-open`.
The server persists after the browser closes. Disable the shortcut in Startup
Apps to prevent future login launches. To stop a running instance, verify the
port owner and the command ending in `office_launcher.py --serve` in Task Manager
before ending that specific process. The next explicit launch starts it again.

## Central updates

The optional update center uses a dedicated Windows launcher and a private
registry under `~/.agentbase-updates`. Use the wheel and `scripts/office_launcher.py`
from the same trusted build. The stable CLI wrapper must invoke
`runtime\Scripts\python.exe -I office_launcher.py --cli %*` with absolute
paths to the runtime and launcher. Run `agentbase upgrade --enable` once
for offline synchronization. To opt into the GitHub channel, include
`--installed-commit FULL_SHA` at enablement, using the exact installed main
commit. Start the launcher after setup. Ordinary `agentbase office` servers
do not expose update actions.

Existing projects join with `agentbase --project PATH upgrade --register`
and leave with `--unregister`. Subsequent successful `init` and `uninstall`
through the managed launcher maintain enrollment. No project is selected
by session metadata. **Güncellemeler** opens the preview. **Tümünü güncelle**
applies the global and registered project changes. The CLI equivalents are
`agentbase upgrade --all-projects --dry-run`, `agentbase upgrade --all-projects`
and `agentbase upgrade --rollback`. Add `--offline` to avoid GitHub checks.

**Güncellemeler → Proje yönetimi** and `agentbase projects` list registered
and discovered installations. Discovery checks Desktop, Documents, Projects,
source/repos, repos, code and dev under the user home, up to three levels,
1,000 entries and 64 discoveries. It skips links and additional Git worktrees.
Use **Güncellemelere ekle** to enroll a current installation. Paths stay on the
server. Each project action requires its own short-lived ticket.

Run `agentbase runtime` from the shell or wrapper in question to confirm the
active managed CLI and Git revision. Project inventory reports the central build
and flags known local pins. It cannot inspect every shell or custom wrapper.
Before activation, a candidate must understand the enrolled configurations,
manifests, managed files and task graphs. A local `requirements-agentbase.lock`
or `.venv-agentbase` CLI blocks migration. Review consumers of the pin, point
their wrappers at the managed launcher and retire the local CLI separately.

After verifying both providers with `agentbase security skills`, preview
`agentbase routing --enable --dry-run` and run `agentbase routing --enable`.
The managed block in `~/.codex/AGENTS.md` and `~/.claude/CLAUDE.md` asks the
primary session to select relevant installed skills and permitted specialists.
Start new sessions to load it. This works outside initialized projects too.
Local restrictions and host permissions still apply. The host decides what to
invoke. No hooks or model calls are added. `agentbase routing --disable` removes
only the managed blocks. An edited block or a conflicting override blocks writes.
Backups under `~/.agentbase-updates` may include private instructions.

The managed launcher uses shared adapters by default. Portable installs
retain their local adapters with `init --standalone`. For an enrolled
project, preview `agentbase --project PATH projects --share --dry-run` and
drop `--dry-run` to migrate, or use **Globale geç** in the panel. Only
tracked files matching the packaged templates can be removed. The backup
includes the original manifest. Keep the global installation and compatible
CLI versions available on every machine. Review Git changes and project
checks that expect local adapters. Shared roles use host model selection,
with role recommendations in the task brief when configured. Ordinary
updates preserve the layout and never initiate a migration.

The online channel trusts the enestsc/AgentBase repository and GitHub.
Opening the panel requests public CI metadata. On explicit installation,
a passing main push ahead of the installed revision is checked again, and
the package files in a fixed commit archive are compared with Git object IDs
from GitHub's tree API. There is no separate publisher signature. The new
Python package runs with the user's privileges in a version directory.
The managed CLI and launcher select that directory and retain the base
wheel for fallback. The bootstrap, Python environment, pinned third-party
tools, and source checkout remain separate. No unattended upgrades run.

The Windows endpoint checks the local peer account, origin, request metadata
and short-lived, single-use preview. Programs running under the same account
remain trusted. The office status endpoint still has no login. Keep the
service on loopback. Backups can contain local instructions. Keep the registry
private. Each target is checked and written separately, with ordinary I/O
rollback and drift checks. A crash or power loss can leave incomplete work
and a pending backup. Inspect the affected files before retrying. See the
[Turkish guide](updates.tr.md) for details.
