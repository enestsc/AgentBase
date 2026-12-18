---
name: agentbase-office
description: Open the single local AgentBase live office, see project activity and inspect session teams across Codex and Claude Code. Canlı ofisi aç veya hangi ajan hangi projede çalışıyor kontrol et.
---

On Windows with the user launcher installed, run `& "$env:LOCALAPPDATA\AgentBase\bin\agentbase-office.cmd" --no-open` in PowerShell. Reuse the open office tab for the returned loopback address, or open one if requested. Do not open a second tab for another project or start additional sessions to populate the view.

On other installations run `agentbase office --all-projects` once when needed. Use `--session-names` only when sharing display names on this machine is intended. If another application owns the port, leave it alone. No repository initialization or hooks are required.

Check provider availability, last observation, applied filters and stale signals before reporting status. Distinguish project, provider, named session, primary and child workers. The catalog is a list of roles. An open turn can be waiting for input. Report only observed status and explicitly shared task labels. Keep private paths, transcripts and raw session identifiers out of reports.
