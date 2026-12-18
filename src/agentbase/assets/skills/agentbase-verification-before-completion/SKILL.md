---
name: agentbase-verification-before-completion
description: Check a proposed completion claim against fresh results after the final edit. Use at worker handoff or final acceptance when deciding what can be reported as verified.
---

Map each material claim to evidence at the current revision. Recheck the diff
against the accepted scope, including new files. Treat worker reports as leads
and inspect the relevant outputs independently before accepting them.

| Claim | Evidence to inspect |
|---|---|
| A defect is fixed | The original reproduction and a neighboring working case |
| The suite passes | The intended suite, collected count, exit code, failures and skips |
| A package works | Build result and an isolated check of the installed artifact |
| A UI works | Observed interaction at the required viewport and state |

Use the smallest authorized check supporting each claim. Review commands
before execution. A change since the check invalidates affected results.
Read-only roles inspect evidence without running mutating checks. Record
missing checks as `not-run` with reasons, and distinguish prior observations
from fresh results. A passing subset supports a claim about that subset only.

Workers return the schema-v1 handoff required by the project policy. Record
each current check as `command`, `status` and `outcome`. Include failures and
residual risks. Never convert a missing required check into an acceptance.

The Orchestrator alone validates the handoff, reviews the actual changes
against every criterion and supplies fresh `--evidence` at completion. If
required evidence is missing, keep the task open and identify the missing
check. Rework requires a new handoff. Schema validation cannot establish
that the reported checks ran.
