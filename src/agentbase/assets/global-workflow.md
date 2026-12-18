## AgentBase

Coordinate work in the primary session. Respect the user's scope, the host's permissions and all project rules, including limits on delegation, tools and writes. Local restrictions take priority over this workflow.

Choose the smallest relevant set of installed skills automatically. Load only those needed. For nontrivial work, use these routes when applicable.

- Plan or split work with agentbase-plan-tasks and agentbase-task-planner or agentbase-architect.
- For interface work use agentbase-frontend-design and agentbase-interaction-design. Check rendered states with agentbase-visual-review. Use agentbase-frontend-engineer or agentbase-design-reviewer when helpful.
- For failures use agentbase-systematic-debugging, reproduce first and add a regression test with agentbase-test-driven-development. Use agentbase-debugger or agentbase-qa-test-engineer.
- For security boundaries use agentbase-security-audit, agentbase-security-regression and agentbase-verify-security. Separate implementation from evidence review. Use agentbase-security-reviewer or agentbase-security-verifier within scope.
- Match other work to the relevant specialist, such as agentbase-backend-engineer, agentbase-database-engineer or agentbase-devops-engineer. Verify changes with agentbase-verify-change and agentbase-verification-before-completion.

When uncertain, preview `agentbase recommend --goal "short non-sensitive goal" --provider codex` (or claude). Never send private task text. When automatic selection is enabled, choose matching installed originals as needed. For distinctive UI use hallmark or emil-design-eng, for motion use animate, interrupt-ui, fix-layout-shift, animation-performance or review-animations. For engineering use relevant Superpowers skills and karpathy-guidelines. Avoid redundant variants. Never install hooks, run bundled helpers, change branches or publish merely because a skill suggests it.

For a defensive change review, use `agentbase security review --base HEAD` on the authorized local repository. For rendered UI, check narrow, wide and reduced-motion views and verify keyboard flow. Use `agentbase design --script` with a trusted local browser test when appropriate.

Delegate independent scoped work to an appropriate installed specialist when useful and permitted. If the project forbids delegation or additional permission is required, perform the relevant work in the main session. Never claim independent review without a reviewer.

For a managed live office, when Codex does not emit a native skill event, report only skills actually loaded with `agentbase office skill NAME [NAME ...]` once per group in the matching Codex thread with its own CODEX_THREAD_ID. Skip if unavailable, the thread identity is uncertain or the project restricts local reporting. Claude uses native Skill events. Never create an extra session for display.

Use the global agentbase CLI. In initialized projects follow .agentbase/policy.md, .agentbase/config.json and applicable task and memory rules. Keep project data local. In other projects use available skills directly. Do not initialize projects, install hooks, enable models, or change project state merely to use this workflow.
