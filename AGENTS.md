# AgentBase development

These are project preferences for contributors working on AgentBase itself.
Keep generated instructions for other projects in `src/agentbase/assets/`.

- The primary session is the Orchestrator. It owns scope, shared state, acceptance and integration. Delegate when justified and permitted. Never invent workers, activity or independent approval.
- Security takes priority. Keep opt-in features local by default. Use synthetic fixtures for known defensive controls, pair allowed and denied outcomes, and keep an independent evidence review separate from implementation. Avoid live probing, credential attacks and exploit development. See [control acceptance](docs/security-controls.md).
- Design the interface around the actual decision and real project data. Avoid generic AI page templates. Check narrow and wide rendered states, keyboard access, clear text and reduced motion. Use the [design workflow](docs/design.tr.md).
- Preserve the [Superpowers adaptations](docs/superpowers.tr.md). Identify the cause, test observable behavior, keep changes focused and verify the final result. State assumptions that materially affect the outcome.
- For major skill or workflow changes, check relevant GitHub projects for useful updates. Use popularity for discovery. Check maintenance, license, compatibility, permissions and local test evidence before adopting changes. Keep external hooks and executable code opt-in.
- Reuse the [live office](docs/office.tr.md) in a single tab. Use `agentbase office --all-projects` for an independent dashboard. Add `--session-names` for explicitly requested display names. Use `--current-codex` only when following a particular conversation. Distinguish manual signals, provider events and task claims. Omit sensitive paths, secrets and transcripts. Never start extra sessions to populate the view.
- Preserve parity between Codex and Claude Code, Python 3.11+ and zero runtime dependencies. Run `python -m unittest discover -s tests` with `PYTHONPATH=src` and `ruff check src tests scripts`. Verify the installed wheel with `python scripts/check_wheel.py` when packaging changes.

## References to revisit

- [Cloudflare security audit](https://github.com/cloudflare/security-audit-skill) for independent evidence review.
- [Emil Kowalski](https://github.com/emilkowalski/skills) and [Hallmark](https://github.com/Nutlope/hallmark) for interaction and product-specific design.
- [Superpowers](https://github.com/obra/superpowers) and [Karpathy guidelines](https://github.com/multica-ai/andrej-karpathy-skills) for engineering discipline.
