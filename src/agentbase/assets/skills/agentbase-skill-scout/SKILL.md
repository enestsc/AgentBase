---
name: agentbase-skill-scout
description: Use when a task would benefit from a capability that is not installed, such as video, slides, 3D animation styles, marketing, search visibility, browser checks or research, or when the user asks which external skill or tool fits.
---

AgentBase keeps a local catalog of reviewed third-party skills and tools. It is
a list of references. Nothing in it is installed, executed or fetched.

1. Run `agentbase recommend --goal "short non-sensitive goal" --provider claude`
   (or codex) and read `external`. `agentbase library --catalog` lists everything.
2. Propose at most two entries. Say what each would change for this task, its
   license, cost and risk note, and the date the data was checked. Entries with
   verdict `hold` may be shown with their warning; do not recommend them first.
3. Prefer a skill that is already installed. Do not add a second one for the
   same job.
4. Install, clone, enable a hook or MCP server, or send data to a service only
   after the user agrees to that specific entry. Review the files at the listed
   revision first, and scan them with NVIDIA SkillSpector when it is available.
   Compatibility and behaviour notes are summaries; check the README.

If the user declines, continue with the tools already available.
