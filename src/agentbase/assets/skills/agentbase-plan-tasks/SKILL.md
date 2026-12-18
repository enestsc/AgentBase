---
name: agentbase-plan-tasks
description: Use when dependent components or justified specialists require a coordinated plan; skip task DAGs for small direct changes.
---

For small work, implement directly. Otherwise read `.agentbase/policy.md` and
`.agentbase/config.json`. The primary host session remains the Orchestrator.

For recurring workflows preview `agentbase orchestrate frontend --goal "..." --read INPUT --write OUTPUT`.
Use `fix` for a regression or `security` for a declared control review with
isolated tests as the sole write target. Tailor the proposed JSON if needed.
Use `--apply` only for a reviewed plan that already matches the request.
Keep the implementer and independent reviewer distinct. Do not invent actors.

Prepare JSON with `schema_version: 1` and `tasks`. Each task needs `id`,
`description`, `role` (an AgentBase role ID), `dependencies` (IDs), `inputs`,
`outputs`, `scope` (`[{"path":"src/service.py","access":"write"}]`),
`resources` (`[{"name":"test-db","access":"write"}]`, or empty),
`acceptance` (checkable criteria), `status: "pending"`, `verification: []`,
and `blocking_reason: ""`. Inputs, outputs and acceptance are nonempty string
lists. Directory scopes include descendants; `.` covers the project. No globs.
Use narrow scopes, including read claims for required input files.
Give shared mutable environments resource claims. Unknown
runtime effects require exclusive write claims.

Separate contracts from implementation when useful. Do not invent dependencies.
Run `agentbase tasks validate --file plan.json`, then the Orchestrator imports it
using `agentbase tasks import --file plan.json`. Import refuses to replace
existing nonempty work. `agentbase tasks ready` suggests a compatible batch,
longest downstream chain first. Use `--explain` to diagnose waiting tasks.

Preview with `agentbase tasks brief ID` when needed. Claim a pending or ready
task with `agentbase tasks start ID` and give the resulting brief to the named
worker. Neither command launches workers. Attach only essential, reviewed
files using repeated `--context PATH`. Read omitted dependency details with
`agentbase tasks show --id ID`. Escalate missing inputs and respect scope.
On interruption inspect existing running claims before resuming.

Use native specialists if available, otherwise apply the appropriate canonical
role in `.agentbase/roles/` sequentially. Do not use recursive delegation. Respect
configured concurrency and actual host permission/runtime limits. This release
allows parallel readers only, with writers serialized against all other work.

Workers return schema-v1 JSON with `schema_version: 1`, `task_id`, `result`,
`changed_files`, `decisions`, `tests`, `failures`, `risks` and `artifacts`.
Use arrays for all fields except version, task_id and result; each tests item
has `command`, `status` (`passed`, `failed`, `not-run`) and `outcome`.
Keep empty arrays explicit. Changed files must fit the task's write scopes;
read-only roles return proposals with changed_files empty. List checks not run
with a reason. The Orchestrator runs `agentbase tasks validate-handoff --file handoff.json`,
then `agentbase tasks transition ID review --handoff-file handoff.json`, verifies
acceptance, and records `completed --evidence "observed check/result"`.
Completion needs a passed observation and no unresolved failures; validation
does not execute checks. Rework via running or a retry discards the old handoff.
Use `blocked --reason "..."` for missing inputs; investigate before retrying via
`pending`. Never complete another task by implication. CLI claims are advisory
to the host; they do not intercept filesystem writes or spawn agents.

When all tasks are complete and a new milestone is requested, preview
`agentbase tasks archive --dry-run`. With authorization, archive the completed
plan before importing the next one. Refresh derived state with `agentbase memory sync`.
