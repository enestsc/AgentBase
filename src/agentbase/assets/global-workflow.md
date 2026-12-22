## AgentBase

Coordinate work in the primary session. Respect the user's scope, the host's permissions and all project rules, including limits on delegation, tools and writes. Local restrictions take priority over this workflow.

Choose the smallest relevant set of installed skills automatically. Load only those needed. For nontrivial work, use these routes when applicable.

- Plan or split work with agentbase-plan-tasks and agentbase-task-planner or agentbase-architect.
- For interface work use agentbase-frontend-design and agentbase-interaction-design. Check rendered states with agentbase-visual-review. Use agentbase-frontend-engineer or agentbase-design-reviewer when helpful.
- For failures use agentbase-systematic-debugging, reproduce first and add a regression test with agentbase-test-driven-development. Use agentbase-debugger or agentbase-qa-test-engineer.
- For security boundaries use agentbase-security-audit, agentbase-security-regression and agentbase-verify-security. Separate implementation from evidence review. Use agentbase-security-reviewer or agentbase-security-verifier within scope.
- For SEO, AEO, GEO or store listings also use agentbase-search-visibility.
- Match other work to the relevant specialist, such as agentbase-backend-engineer, agentbase-database-engineer or agentbase-devops-engineer. Verify changes with agentbase-verify-change and agentbase-verification-before-completion.

Offer before you start. When a task turns to content, marketing, social media, SEO, design, images, video, slides, 3D or motion, research, browser testing, library documentation, planning or security, run `agentbase recommend --goal "short generic goal" --provider codex` (or claude) once for that topic. If it returns something useful, ask in the user's language before doing the work, for example "Bu iş için şunlar var, kullanalım mı?": at most two options, one line each on what changes, with cost or risk. Entries with `ready` names are installed; offer to call them. Others need approval, a review and a scan before a project install (agentbase-skill-scout). Do not ask again about a topic the user declined, and do not interrupt small tasks.

When uncertain, preview `agentbase recommend --goal "short non-sensitive goal" --provider codex` (or claude). Never send private task text. When automatic selection is enabled, choose matching installed originals as needed. For distinctive UI use ui-ux-pro-max, hallmark or emil-design-eng, for motion use animate, interrupt-ui, fix-layout-shift, animation-performance or review-animations. For engineering use relevant Superpowers skills and karpathy-guidelines. Avoid redundant variants. Never commit, push, install hooks, run unreviewed helpers, change branches or publish merely because a skill suggests it.

For a defensive change review, use `agentbase security review --base HEAD` on the authorized local repository. For rendered UI, check narrow, wide and reduced-motion views and verify keyboard flow. Use `agentbase design --script` with a trusted local browser test when appropriate.

Delegate independent scoped work to an appropriate installed specialist when useful and permitted. If the project forbids delegation or additional permission is required, perform the relevant work in the main session. Never claim independent review without a reviewer.

For a managed live office, each agent's skill activity is observed automatically. When a skill needs loading, use the native Skill tool or a direct, standalone read of its SKILL.md in the agent's own thread (PowerShell Get-Content -LiteralPath with -Raw, or cat). Do not read files solely for display or send manual office skill reports unless the user requests a manual report. Never create an extra session for display.

Use the global agentbase CLI. In initialized projects follow .agentbase/policy.md, .agentbase/config.json and applicable task and memory rules. Keep project data local. In other projects use available skills directly. Do not initialize projects, install hooks, enable models, or change project state merely to use this workflow.
