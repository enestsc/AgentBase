---
name: agentbase-security-audit
description: Review declared security controls against an approved change, policy and sanitized evidence. Use for defensive assurance of a named boundary.
---

The security reviewer is read-only. Start with the authorized change, its
revision and the expected control list. Ask the Orchestrator to resolve missing
requirements or scope. Never expand into target discovery, live probing,
credential use or exploit development.

For each requirement, describe the actor, allowed operation, denied operation
and state that must remain unchanged. Read the assigned policy and implementation
references. Compare them against the acceptance criteria. For example, a
read-only preference setting should retain its original value after a refused
update. Distinguish an observed mismatch from a missing piece of evidence.

Return a proposed review observation for each control ID. Use `passed` only
when the assigned review supports the requirement, `failed` for an observed
contradiction and `inconclusive` when the evidence is incomplete. Include a
sanitized location, expected behavior, observation and corrective action if
needed. Never quote secrets, user records, full logs or sensitive input values.
Report an exposed secret by location only through the approved private channel.

The Orchestrator records the observations separately from the worker handoff
and assigns regression testing and independent verification to distinct actors.
Use `not-run` with a reason in the task handoff for unexecuted checks.
