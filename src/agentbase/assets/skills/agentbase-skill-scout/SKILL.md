---
name: agentbase-skill-scout
description: Use at the start of content, marketing, social media, SEO, design, image, video, slides, 3D, research, browser-testing, documentation or planning work to tell the user which skills or tools exist and ask whether to use them.
---

AgentBase keeps a local catalog of reviewed third-party skills and tools. It is
a list of references. Nothing in it is installed, executed or fetched.

1. Run `agentbase recommend --goal "short non-sensitive goal" --provider claude`
   (or codex) and read `external`. `agentbase library --catalog` lists everything.
2. Ask before doing the work, in the user's language. Propose at most two entries. An
   entry with `ready` names is already installed: offer to call those. Say what each would change for this task, its
   license, cost and risk note, and the date the data was checked. Entries with
   verdict `hold` may be shown with their warning; do not recommend them first.
3. Prefer a skill that is already installed. Do not add a second one for the
   same job.
4. Install, clone, enable a hook or MCP server, or send data to a service only
   after the user agrees to that specific entry. Review the files at the listed
   revision first, and scan them with NVIDIA SkillSpector when it is available.
   Compatibility and behaviour notes are summaries; check the README.

After approval, install for this project only: copy the chosen skill folder, at
the listed revision, to `.claude/skills/<name>` (Codex: `.agents/skills/<name>`).
Do not copy the whole repository, overwrite a file, or commit it unasked. Say
what was added and how to remove it.

If the user declines, continue with the tools already available.
