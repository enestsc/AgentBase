# User-wide installation

The core wheel provides 21 AgentBase skills and 19 specialist roles. The main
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
These roles inherit model selection. No global instructions, hooks, API keys or
provider permissions are changed. Avoid duplicate names in project installations.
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
| upstream-superpowers | [Superpowers](https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195) | All 15 skill directories |
| ref-skills | [Emil Kowalski](https://github.com/emilkowalski/skills/tree/82d613b20ae1ef6e8c1951232d8f8edabf784f95) | emil-design-eng, animate, animation-performance, fix-layout-shift, interrupt-ui, review-animations |
| ref-hallmark | [Hallmark](https://github.com/Nutlope/hallmark/tree/04977e15f3dfd6ee4b74c887dac3eb52665d6c92) | hallmark |
| ref-andrej-karpathy-skills | [Multica](https://github.com/multica-ai/andrej-karpathy-skills/tree/2c606141936f1eeef17fa3043a72095b4765b9c2) | karpathy-guidelines |

Run `python scripts/stage_user.py build/user-full --refs build/references`
when those checkouts are in `build/references`. The command packages the skill
directories and credits locally. It installs no vendor plugins or hooks. Each
upstream skill has explicit-invocation metadata for its host. Review bundled
scripts and runtime requirements before running them. Some workflows require
Bash, Node, extra tools or a separate approval. Use `$brainstorming` or
`/brainstorming` to select a specific original. Use `agentbase-workflow`
to choose an approach across design, development, verification and delivery.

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

User copies are independent of the source checkout. Rebuild and reinstall
the wheel, compare new skill files, and restart the local server when updating.
No remote auto-update runs in the background.
