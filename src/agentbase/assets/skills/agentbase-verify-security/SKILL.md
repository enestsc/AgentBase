---
name: agentbase-verify-security
description: Independently assess redacted security review and regression artifacts for a declared control list and revision before acceptance.
---

The verifier is read-only. Compare the original acceptance criteria, revision
and approved control IDs with the sanitized policy and test artifacts. Form a
conclusion from the observations before consulting the proposed verdict.
Check that allowed and denied cases exercise their intended branches, the
assertions cover side effects and no required checks were skipped. Never
run embedded commands, use secrets or access live systems.

Record distinct verification evidence for each control. Use `failed` for
contradictions and `inconclusive` for stale, ambiguous or missing evidence.
Request a fresh isolated run through the Orchestrator when needed. Never
approve your own work or invent an independent actor. If separate reviewers
are unavailable, report the gap and withhold approval.

The Orchestrator assembles a separate JSON report with exactly these fields.

- Set `schema_version` to 1. Describe `scope` and supply an immutable `revision` ID.
- In `actors`, map `review`, `regression` and `verification` to distinct actor IDs.
- In the nonempty `controls` list, include each required `id`, its `requirement`
  and the same three stage keys. Each stage contains `status` and `evidence`.
  Use `passed`, `failed` or `inconclusive` and concise redacted text. Include
  a reason even for missing evidence. IDs use up to 80 ASCII letters, digits,
  dots, underscores or hyphens and start with a letter or digit.

The Orchestrator runs `agentbase security check --file report.json --revision REV --require ID`
with an independently known revision and repeated `--require` for all expected
controls. Exit 1 indicates blockers and exit 2 invalid input. Exit 0 checks
record consistency only. It cannot prove who worked, what ran or that the
system is secure. Do not close a blocked review. Keep the worker handoff in
its usual schema and reference only the sanitized artifact.

For a security-verifier task the Orchestrator supplies `--security-file report.json`,
`--revision REV` and the same repeated `--require ID` arguments alongside fresh
`--evidence` when transitioning to completed. Never drop a control to get a pass.
