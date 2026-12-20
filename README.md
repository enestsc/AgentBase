# AgentBase

Provider-native AI development workflows for **OpenAI Codex** and **Claude Code**.
One canonical set of roles, skills and policy; generated native adapters; a small
dependency-free Python CLI for deterministic coordination. Turkish: [README.tr.md](README.tr.md).

AgentBase is not an inference framework. It uses the agent runtimes you already have.

## Live office

Run `agentbase office --all-projects --session-names` once and open the
[live office](http://127.0.0.1:8765/). Follow **project → provider → session → worker**
in the sidebar. Session titles stay in the header. Only active workers sit at
desks. Select a session to see finished workers in the sidebar and history.
Desk count is independent of runtime concurrency. Omit `--session-names` to
keep display names private. The loopback server has no login.
See the [office guide](docs/office.md) for single-project, thread and hook options.

Open **Beceriler** for per-agent skill events, reported usage, local change
review, design checks and pinned GitHub revisions. An observed file read is
distinct from a skill invocation. Missing costs remain unknown. See
[measurement limits](docs/office.md#skills-and-usage) and the [Turkish guide](docs/insights.tr.md).

## Optional packs and subscription limits

From this checkout with Python 3.11+, run two separate previews in a
clean environment. Dry-run leaves project files unchanged.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
mkdir -p demo-codex demo-claude
agentbase --project demo-codex init --standalone --provider codex --pack explainer-video --pack sbom --dry-run
agentbase --project demo-claude init --standalone --provider claude --pack explainer-video --pack sbom --dry-run
```

Remove `--dry-run` from the chosen command to install. Generate a local [Office tour](examples/explainer.py) with synthetic data
using `python examples/explainer.py > tour.html`. Open it without Node. See the
[video specialist, six defensive packs and sources](docs/curated.md).
An update with pack flags replaces the selection. Omitting them preserves it.

[Pair local providers](docs/curated.md#local-subscription-feed) for
five-hour and weekly remaining percentages, reset times and last receipt.
Use `agentbase office --all-projects --quota both --refresh-codex` after pairing for
both cards and four-minute Codex refreshes.
Use `agentbase office quota-read` for Codex or the optional Claude Code status line.
Live readings expire after five minutes. Manual Claude Pro observations remain labeled as historical until reset. No model calls or session token estimates
are used. Codex may contact its account service. Office keeps readings in
memory on loopback. Never forward the port. Stop Office and rotate the
channel when switching accounts. Statusline omits account identity.

## Central updates

The optional Windows launcher adds **Güncellemeler → Tümünü güncelle** for
the global build, first-party skills and roles, and enrolled projects.
Each target has its own conflict checks and backup. See
[user setup](docs/user-setup.md#central-updates) for enrollment and rollback.

**Güncellemeler → Proje yönetimi** discovers installations and offers a
backed-up migration to one global set of adapters per provider. Managed
projects share these by default. Use `agentbase init --standalone` to
keep provider files in a portable project.

Use `agentbase runtime` to check the actual launcher and revision. Preview
`agentbase routing --enable --dry-run`, then run `agentbase routing --enable`
to guide Codex and Claude Code in new sessions across projects. Local rules
and host permissions govern delegation. A new global build must pass the
compatibility checks for every enrolled project before activation.

## Credits and upstream projects

The package ships 21 native skills and 19 specialist roles. The optional
[user setup](docs/user-setup.md) adds 23 upstream skills without installing hooks.
On a verified full installation, preview `agentbase library --automatic --dry-run`
and enable with `agentbase library --automatic`. Restore named invocation with
`agentbase library --manual`. See `agentbase recommend --goal "security review" --provider codex`.

| Original project | Integration |
|---|---|
| [Jesse Vincent and contributors · Superpowers](https://github.com/obra/superpowers) | All 15 upstream skills are optional. Three built-in [adaptations](docs/superpowers.tr.md) cover debugging, testing and verification. |
| [Emil Kowalski · Skills](https://github.com/emilkowalski/skills) | Six selected design, motion and performance skills. |
| [Nutlope · Hallmark](https://github.com/Nutlope/hallmark) | Original design skill and resources alongside AgentBase's own [product design review](docs/design.tr.md). |
| [Multica · Andrej Karpathy Skills](https://github.com/multica-ai/andrej-karpathy-skills) | Original karpathy-guidelines skill. The core workflow also checks scope, assumptions and evidence. |
| [Cloudflare · Security Audit Skill](https://github.com/cloudflare/security-audit-skill) | Method reference. AgentBase implements its own [defensive controls](docs/security-controls.md) with separate review, isolated regression tests and independent verification. |
| [Trail of Bits · Skills](https://github.com/trailofbits/skills), [OpenSSF Scorecard](https://github.com/ossf/scorecard), [OWASP ASVS](https://github.com/OWASP/ASVS) | References for change review, dependency pinning and control requirements. No additional tools are installed. |

Check a [full user installation](docs/user-setup.md) offline with
`agentbase security skills --with-upstream`. Omit the flag for just the core skills and roles.

## Install

Requires Python 3.11+. No runtime dependencies.

```bash
pip install git+https://github.com/enestsc/AgentBase.git
cd your-project
agentbase init --provider both      # codex | claude | both
agentbase doctor
```

`init --dry-run` previews every change. Existing `AGENTS.md` / `CLAUDE.md` content is
preserved byte for byte; AgentBase only owns a marked block. After upgrading the CLI run
`agentbase update`. Updates refuse to overwrite locally edited managed files.

To let the host choose models and effort, use `agentbase init --model-policy host`.
On an existing project preview `agentbase update --model-policy host --dry-run`,
then repeat without `--dry-run`. Switch back with `--model-policy role` (the default).
The setting persists across updates. Inspect it with `agentbase doctor`.

For a complete first milestone, see the [Codex and Claude Code walkthrough](docs/workflow.md).

## What gets installed

| Path | Purpose |
|---|---|
| `AGENTS.md`, `CLAUDE.md` (marked block) | Shared instructions (Claude imports `@AGENTS.md`) |
| `.codex/agents/agentbase-*.toml` | Codex custom agents |
| `.claude/agents/agentbase-*.md` | Claude Code subagents |
| `.agents/skills/…`, `.claude/skills/…` | Progressively loaded skills |
| `.agentbase/` | Policy, roles, config, task DAG, memory, manifest |

## Commands

Project `explain`, `context`, `memory` and `tasks` commands require `agentbase init`
first and report an actionable error otherwise. `tasks validate --file` works independently.

```text
agentbase roles | skills            list canonical roles / skills
agentbase orchestrate frontend --goal "Page works on mobile" --read spec.md --write src/ui
agentbase office                    serve the optional read-only workspace
agentbase security check --file report.json --revision REV --require ID
agentbase security skills [--provider codex|claude|both] [--with-upstream]
agentbase uninstall [--dry-run] [--purge]   remove managed files/blocks; --purge also deletes .agentbase state
agentbase configure --mode sequential|safe-parallel
agentbase context ...              bounded file retrieval with size estimates
agentbase explain [--write]        evidence-based structural map (no model calls)
agentbase tasks ...                validate / schedule / transition a task DAG
agentbase tasks ready --explain    show suggested work and what holds other tasks up
agentbase tasks brief ID           preview a scoped worker brief without claiming work
agentbase tasks start ID           claim one task and return its brief
agentbase tasks show --id ID       inspect one task including its recorded handoff
agentbase tasks archive --dry-run  preview archiving a fully completed plan
agentbase tasks validate-handoff --file handoff.json   validate worker result fields and write scope
agentbase memory ...               evidence-backed notes, sync, handoff
agentbase memory list              show tracked note IDs and edit conflicts
agentbase memory prune --id ID --reason "resolved" --dry-run
agentbase memory supersede --id ID --reason "changed" --text "replacement" --evidence src/app.py:1 --dry-run
agentbase local ...                opt-in loopback Ollama proposals (never mutates files)
```

## Example session

```bash
agentbase init --provider both --dry-run   # preview, writes nothing
agentbase init --provider both
agentbase doctor                           # offline diagnostics
agentbase tasks import --file examples/tasks.example.json
agentbase tasks ready --explain            # recommends work, launches nothing
agentbase tasks start api-design           # claim and pass the brief to the architect
agentbase tasks validate-handoff --file handoff.json  # prepare with actual observations; see examples/handoff.example.json
agentbase tasks transition api-design review --handoff-file handoff.json
agentbase tasks transition api-design completed --evidence "docs/health-contract.md accepted"
agentbase memory handoff                   # compact, evidence-backed handoff
agentbase uninstall --dry-run              # preview a clean removal
```

`tasks.example.json` is validated by the test suite, so it always matches the schema.
Prepare `handoff.json` from the [handoff example](examples/handoff.example.json) using
real observations before review/completion. [Required fields and compatibility](docs/handoffs.md):
validation checks the task ID, fields, write scope and budget; it does not execute checks.
Review requires a handoff. Completion requires a passed observation, no unresolved
failures and fresh `--evidence` on that transition. Rework/retry invalidates the previous handoff.
Memory maintenance archives explicitly selected intact notes and their evidence before
removing/replacing active entries. Omit `--dry-run` after reviewing the preview.
Manual notes and legacy notes without IDs are preserved; archives are outside the active
memory budget and remain on disk. The evidence index upgrades to v2 on a new note or maintenance write.
At the end of every task the host agent reports which role/agent did what (or why none was used).

## Roles and skills

Roles include provider-specific model/effort recommendations. Simple readers use
Luna/Haiku at low effort; architecture/security use Sol/Opus at high effort.
See [verified fields, sources and runtime limits](docs/provider-models.md).
The [prompt audit and proposed diff](docs/prompt-audit.md) document ownership,
read-only checks and skill-trigger corrections; model-session behavior remains untested.

The primary session orchestrates 19 specialist roles and 21 on-demand skills.
Run `agentbase orchestrate frontend|security|fix` with an observable goal and
explicit read and write paths. Preview the JSON before adding `--apply`.
The frontend track pairs implementation with independent visual review.
The security track separates control review, synthetic regression tests and
independent verification. Assign only isolated test paths for its write scope.
See the [security acceptance guide](docs/security-controls.md).
Three [Superpowers adaptations](docs/superpowers.tr.md) cover test-first work,
root-cause analysis and final evidence. Delivery skills prepare reviewable
artifacts; remote publication requires authorization. Existing projects gain new skills via
`agentbase update --dry-run`, then `agentbase update` after review.

## Who enforces what

1. **AgentBase tooling (deterministic):** DAG validation (cycles, transitions, dependencies,
   evidence before completion), cooperative file-claim conflicts, path confinement,
   hash-tracked managed files, atomic writes, context budgets.
2. **Host-agent policy (instructions only):** when to delegate, scope discipline, no commits
   or AI attribution, no nested delegation.
3. **Provider runtime:** actual subagent execution, sandbox and permissions. AgentBase does
   not control these and does not claim to.

Default execution is sequential with concurrency 1. `safe-parallel` is opt-in and allows only
compatible readers. Writers are serialized. The scheduler prefers the longest downstream
chain by task count, breaking ties by ID. This heuristic makes no duration estimates.

## Privacy and safety

The optional office server and opt-in Ollama integration use loopback only.
Keep sensitive data out of task descriptions and office labels. Other local users
can access the listening port. No automatic commits or pushes. Token figures are estimates.

## Development

```bash
python -m unittest discover -s tests   # with PYTHONPATH=src
```

MIT licensed.
