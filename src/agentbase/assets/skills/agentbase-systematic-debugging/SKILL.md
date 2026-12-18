---
name: agentbase-systematic-debugging
description: Trace an observed failure, flaky test or regression to its first incorrect state before attempting a repair. Use when the cause is uncertain.
---

1. **Reproduce.** Capture the expected result, smallest safe input, observed
   result and first relevant error. Record versions or configuration differences
   only when material. Use synthetic data and redact secrets. If intermittent,
   count failures over bounded attempts and record the relevant event order.
2. **Locate the divergence.** Compare a working neighbor with the failing
   case. Trace backwards from the symptom through the actual call path until
   the expected invariant first breaks. Across components compare sanitized
   input and output at each boundary. Prefer existing traces. Instrument only
   within authorized write scope and never dump private payloads.
3. **Discriminate.** Pick a cause that explains the difference. Predict one
   observable result that would rule it out. Vary one factor in isolation.
   If contradicted, revisit the trace before trying another change. Repeated
   failures across different boundaries warrant revisiting the shared contract
   with the Orchestrator.
4. **Repair and verify.** Where authorized, preserve the reproduction as a
   regression test, repair the first broken invariant and recheck both cases.
   For timing issues observe the actual readiness condition before considering
   timeout changes. Preserve unrelated changes.

Read-only workers inspect available evidence and propose the next experiment.
If the issue cannot be reproduced within scope, report the strongest supported
observation, unanswered question and smallest missing input. Distinguish
confirmed cause, tentative hypothesis and checks marked `not-run` in the
handoff. Only the Orchestrator updates shared state.
