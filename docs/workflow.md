# A first milestone with Codex or Claude Code

[Türkçe](workflow.tr.md) · [Example handoff](../examples/handoff.example.json)

Handle small fixes directly. Use a plan when one task supplies inputs for
another. In this example, the architect proposes a contract for `/health`,
the backend engineer implements it and the QA engineer tests it.

## 1. Set up a project

Install AgentBase and enter a sample project with a `README.md` and a `src/`
directory. Copy the [example plan](../examples/tasks.example.json) into that
project as `plan.json`. Adapt paths, outputs and acceptance criteria to the
project. Use the example handoff as a template for `handoff.json`.

```sh
agentbase init --provider both --model-policy host --dry-run
agentbase init --provider both --model-policy host
agentbase doctor
agentbase tasks validate --file plan.json
agentbase tasks import --file plan.json
agentbase tasks ready --explain
```

Choose `codex` or `claude` instead of `both` for a single provider. In an existing
installation skip both init commands and preview upgrades with `agentbase update --dry-run`.
The host policy omits model and effort fields. Use `role` for role recommendations.
Import requires an empty plan and pending tasks with empty evidence and blocking reasons.

## 2. Claim the first task

```sh
agentbase tasks brief api-design
agentbase tasks start api-design --context README.md
```

The preview leaves state unchanged. Start checks dependencies, claims and capacity
and moves a pending or ready task to running in one write. If you ran it yourself,
tell the primary session that the claim exists. A sample request follows.

> I've claimed api-design. Use its brief and acceptance criteria. Use the
> agentbase-architect role if available. Propose the contract without editing
> files. Return a JSON handoff with actual checks and unresolved questions.

AgentBase launches no workers. If the specialist is unavailable, the primary
session can follow `.agentbase/roles/architect.md`. To resume, inspect
`agentbase memory handoff` and `agentbase tasks brief api-design`.

Only repeated, explicit `--context PATH` arguments attach source files. Match
scope spelling and case. Review the contents first. Path filters cannot find
secrets embedded in ordinary files. Unreadable or out-of-scope files and an
oversized brief prevent the claim. If dependency details exceed the budget,
the brief flags `omitted`. Inspect individual tasks with `agentbase tasks show --id api-design`.

## 3. Verify and continue

The example handoff has a `not-run` observation. Review the proposed contract,
have the primary session save the accepted version to `docs/health-contract.md`,
and fill in real observations. Use the sample evidence only if you verified it.

```sh
agentbase tasks validate-handoff --file handoff.json
agentbase tasks transition api-design review --handoff-file handoff.json
agentbase tasks transition api-design completed --evidence "Verified request, response and error cases in contract"
agentbase tasks start api-impl --context docs/health-contract.md
```

Repeat review and completion for each remaining task with a separate handoff
and its own checks. Once implementation is complete, claim the test task with
`agentbase tasks start api-tests --context src/api/health.py`. Return a task
from review to running for rework and collect new evidence. If a prerequisite
is missing, record it with `agentbase tasks transition api-impl blocked --reason "Missing contract"`.
After resolving the issue, transition to pending before starting again.

## 4. Archive the completed plan

After all three tasks are complete, review the preview. Run the last two commands
when ready to clear the active plan and refresh derived memory.

```sh
agentbase tasks archive --dry-run
agentbase tasks archive
agentbase memory sync
```

The archive preserves the original plan bytes and handoffs under
`.agentbase/archive/tasks-<sha256>.json`. An identical archive is reused.
Conflicting content stops the operation. Notes stay in place. Keep a separate
backup before `uninstall --purge`, which removes archives too.
