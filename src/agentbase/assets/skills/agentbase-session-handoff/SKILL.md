---
name: agentbase-session-handoff
description: Use when pausing, resuming or transferring a session requires a concise resume guide; this does not complete tasks or replace worker verification.
---

Run `agentbase memory handoff` to collect bounded memory and current task state.
Check `agentbase tasks ready --explain` for active claims, blockers and next work.
Use `agentbase tasks brief ID` to resume a specific task and `agentbase tasks
show --id ID` for its recorded handoff. Never start a second copy of running work.
This is a session resume guide; recorded task evidence does not prove checks ran.
Review the relevant source and recent verified handoffs. Explain what the project
does, what works and how it was checked, recent changes, incomplete work,
important code locations and the next files to read. State unknowns explicitly.

Keep within the configured handoff character budget. Remove repetitive history
before dropping accepted decisions, blocking reasons or essential artifacts.
The CLI marks omitted material; retrieve missing critical notes selectively.
Do not infer completed work from task descriptions. Only recorded evidence and
observed implementation establish results. The Orchestrator may save the final
reviewed resume guide in an assigned project document; the CLI never silently
replaces an authoritative decision or forwards a full conversation.
