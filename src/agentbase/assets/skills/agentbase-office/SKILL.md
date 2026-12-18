---
name: agentbase-office
description: Open the single local AgentBase live office, see project activity and inspect session teams across Codex and Claude Code. Canlı ofisi aç veya hangi ajan hangi projede çalışıyor kontrol et.
---

On Windows with the user launcher installed, run `& "$env:LOCALAPPDATA\AgentBase\bin\agentbase-office.cmd" --no-open` in PowerShell. Reuse the open office tab for the returned loopback address, or open one if requested. Do not open a second tab for another project or start additional sessions to populate the view.

On other installations run `agentbase office --all-projects` once when needed. Use `--session-names` only when sharing display names on this machine is intended. If another application owns the port, leave it alone. No repository initialization or hooks are required.

Check provider availability, last observation, applied filters and stale signals before reporting status. Selecting a provider shows all its sessions in the project. Selecting a chat isolates its team. Count a fresh working primary once as the main agent, even when it has no children. Count working children independently. A conversation title alone never occupies a desk. Finished, stale and offline records stay out of live totals. Manual and hook signals represent their own workers. The role catalog and visible desk count do not measure runtime capacity. An open turn can be waiting for input. Report only observed status and explicitly shared task labels. Keep private paths, transcripts and raw session identifiers out of reports.
