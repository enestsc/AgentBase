---
name: agentbase-workflow
description: Choose a delivery workflow across project types when the user asks for Superpowers, AgentBase coordination, a design-to-release process or a deliberate multi-stage review.
---

Use the main session as Orchestrator. State the intended outcome and one observable check. Surface assumptions that would change the result. Prefer the smallest implementation that passes that check. Preserve unrelated edits. Use the project's own test runner, language and delivery conventions.

When a named upstream skill is requested and installed, load it by its original name. Check installed resources before referring to scripts. External hooks, worktrees, independent agents and publication require the appropriate host capabilities and authorization. Reuse existing authorization. Missing tools or optional packs do not prevent a focused local implementation.

| Stage | AgentBase | Optional original skills |
|---|---|---|
| Scope and tradeoffs | plan-tasks | karpathy-guidelines, brainstorming, writing-plans |
| Isolated ownership | plan-tasks, session-handoff | using-git-worktrees, executing-plans, dispatching-parallel-agents, subagent-driven-development |
| UI | frontend-design, interaction-design, visual-review | hallmark, emil-design-eng, animate, interrupt-ui, fix-layout-shift, animation-performance, review-animations |
| Change | test-driven-development, systematic-debugging | test-driven-development, systematic-debugging |
| Review | verify-change | requesting-code-review, receiving-code-review |
| Close | verification-before-completion, prepare-release | verification-before-completion, finishing-a-development-branch |
| Workflow maintenance | explain-project | using-superpowers, writing-skills, diagnosing-superpowers |

AgentBase names in the table use the `agentbase-` prefix. For security-sensitive controls use agentbase-security-audit, agentbase-security-regression and agentbase-verify-security with isolated synthetic fixtures and separate review evidence. Keep sensitive inputs out of logs. Distinguish planned actions from observed results and state remaining gaps.
