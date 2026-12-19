# AgentBase Office

[Türkçe](office.tr.md)

Office is an optional pixel workspace for Codex and Claude Code activity.
It cannot launch, stop or assign agents.

## One office across local projects

```sh
agentbase office --all-projects --session-names
```

Open [Office](http://127.0.0.1:8765/) once. The sidebar groups sessions by
project and provider. Select a provider to see all its conversations in the project.
Select a conversation to see its own team. The side chevrons only fold the list.
The header arrow steps back through provider, project and all projects.

In **Tüm projeler**, crowned desks show the project and provider. Numbers
distinguish concurrent main agents within the same project and provider,
such as **Atlas · Codex 1** and **Atlas · Codex 2**. Select a desk to see
the conversation name below it.

The **↳** line on a child's desk identifies the conversation's main agent.
Select a desk to highlight teammates in view and see the project, provider
and conversation in the bottom bar. **Ana ajana git** finds the main desk
even on a different page. If the main agent has finished, the button shows
its last status and opens its history entry. Office leaves missing links
unresolved. For nested work the link leads to the conversation root.

The session title stays in the header. A working main agent occupies a crowned
desk and counts once, even without children. Each active child counts separately.
The main agent can finish before a child. Manual signals and hooks still count
their own active workers. Finished agents appear under the selected conversation
and in **Hareketler → Ajanlar**. On small screens use the top-left panel
button. Use the desk arrows to reach larger teams or select a worker to show
its desk. Open **Tamamlananlar** to see finished workers. The disclosure reads
**Masada olmayanlar** if it also contains stale, waiting or unknown signals.

**Son işlem** shows the last observed tool category and time for the selected
agent. On small screens this appears under the desks. A tool call cannot prove
intent, success or continued execution. Unrecognized tools get a generic
label. Neither raw tool names nor their arguments, results or conversation text
are sent as activity. A new turn clears the previous category. Claude activity
uses only the latest valid message when it contains tool metadata.

### Skills and usage

**Beceriler → Canlı** distinguishes reported skill invocations, completed reads,
requests to read a known SKILL.md and explicit Codex thread reports. Desktop
CommandExecution events require a matching thread and open turn, a recognized
direct read and a successful exit. A completed read cannot prove that the
instructions were followed. No manual reporting is needed. Only exact catalog
names from recognized event fields and simple single-file reads are eligible.
The office shows signals for up to five minutes within an active turn. Absence
of a signal does not prove a skill was unused. The optional command
`agentbase office skill NAME` stores up to 256 local records under
`~/.agentbase-updates/skill-signals.json` with a hashed thread key, provider,
name and time. Old records are removed on the next report.

Totals cover the current filtered records. Codex reports a cumulative thread
counter. Claude usage is deduplicated by message ID in the bounded log tail.
Truncated observations can yield partial totals. Prices are shown only where
reported by the provider. No model is called to calculate usage.
See [the operating guide](insights.tr.md) for controls and limitations.

The top-right controls switch between day and night, pause animation or
expand the room. The browser remembers the theme. If native fullscreen is
unavailable the office fills the window. Press Esc or the same control to exit.

Office checks up to 200 recent candidates per provider in the last 24 hours.
An open Codex turn or recent Claude Code event with no observed end counts as
activity until five minutes of silence. A worker may be waiting for approval.
Provider formats can change. A missing source does not disable the other.

Office uses the local Codex state index and the latest turn markers from each
session file, plus up to 512 KiB from each Claude Code log under its projects
directory. Parent sessions determine project ownership. Known `.workspace`
and `.claude/worktrees` subdirectories collapse into their containing project.
`--session-names` exposes saved display names on the local port. Unknown or
suspicious names fall back to time labels. Screening cannot identify every secret.
Messages never supply titles. Raw identifiers and full paths are excluded.

Use `--current-codex` alone to monitor one conversation. Combining it with
`--all-projects` adds the launch conversation's status, explicitly linked
task labels and file names. The independent user launcher omits that flag.

## Open the room

With AgentBase installed, start the server at the project root.

```sh
agentbase office
```

Visit the printed URL, normally [http://127.0.0.1:8765/](http://127.0.0.1:8765/).
From another directory use `agentbase --project "PROJECT_PATH" office --port 8766`.
Use `--port 0` to have the operating system choose an available port.
Keep the terminal open.

Select a desk or worker for details. **Uzmanlar** previews roles and skills.
**Animasyonu durdur** pauses animation only. Updates arrive about every two seconds.

A new start returns a worker to a desk.

## Observe the current Codex session

Optionally run this **from the main Codex session** with `CODEX_THREAD_ID`
available and the project root matching the session's working directory.

```sh
agentbase office --current-codex
```

**Bu oturum · Codex** is the only view in this mode. The server limits
activity to turn metadata and explicitly linked signals and file labels for
the launching thread and its same-project descendants, up to 200 entries.
For project notifications, hook groups or the task plan, restart with plain
`agentbase office` or run it separately on another port.

A turn start marks work in progress, including
possible tool or approval waits. At turn completion the primary session waits
for the next message and a subagent leaves its desk. Aborted turns and
archived threads appear stopped. A recalled subagent returns when a new
turn start is observed. To follow a different root, restart Office from it.

For a short assignment label, run this **inside the worker's own Codex turn**.

```sh
agentbase office signal --provider codex --this-thread --id ui-1 --role Frontend --state working --task "Check keyboard access" --file src/menu.tsx
```

`--this-thread` binds the signal to the caller. A `working` label sent during
the open turn can describe it without changing its observed state. Resend the
label on recall. File names in this view come from manual reports.

This mode depends on private Codex formats. It opens `state_5.sqlite` under
`CODEX_HOME` (default `~/.codex`) read-only. The first read searches backwards
in 256 KiB blocks for the latest turn marker, even beyond 8 MiB. Without a
marker this can reach the beginning of the file. Single record validation
is limited to 8 MiB. The in-memory cache tracks file identity, size and
modification time. On growth it checks the edges and last marker before
resuming at the last complete line. Partial records wait for a newline.
Session text never enters the dashboard or Office log. A heartbeat alone
cannot start a turn. Missing markers, incompatible formats or unavailable
data can yield unknown state. The all-projects view reads local Claude Code
logs without hooks. Hooks can optionally report to the project office.

## Send your first signal

Use a second terminal at the same project root. Manual signals work without
`agentbase init`. The first signal creates `.agentbase/office.json`.

```sh
agentbase office signal --provider codex --id ui-1 --role "Frontend" --state working --task "Check mobile menu keyboard access"
agentbase office signal --provider codex --id ui-1 --role "Frontend" --state done --task "Keyboard check complete"
```

Send each command when the corresponding state applies. For Claude Code use
`--provider claude`. Each manual signal represents a worker.
The latest signal wins per provider, source, optional thread and ID. Give each worker a
distinct ID of up to 64 letters, digits, dots, underscores or hyphens.
Roles allow 64 characters and task labels allow 160. Optionally add
`--file src/menu.tsx` to report the current file under **Dosyalar** (files).

| State | Meaning |
|---|---|
| `working` | Work was reported. After five minutes without an update the signal is marked stale. |
| `review` | The result is under review. |
| `blocked` | An obstacle prevents progress. |
| `idle` | The worker is waiting. |
| `done` | The sender reported completion. |
| `stopped` | A stop event was reported. |

## Opt into automatic subagent notifications

Initialize the project with `agentbase init` or send a manual signal first.
These two commands only print proposed settings.

```sh
agentbase office hooks --provider codex
agentbase office hooks --provider claude
```

Add `--with-edits` to print an optional `PostToolUse` handler for project-relative
source paths in Codex `apply_patch` or Claude Code `Edit` and `Write` events.
Only recognized paths are retained. Hidden directories, common secret paths and
unsupported extensions are excluded. Leave it off if file names are sensitive.
Events without both agent and session IDs display **Kimlik yok** (unknown).
A tool event does not establish that an edit succeeded. Shell and external
editor activity are outside this integration.

1. Review the snippet for your provider. Verify the hook environment can
   resolve a trusted `agentbase` executable. If the working directory can vary,
   insert `--project "PROJECT_PATH"` between `agentbase` and `office` in all
   event commands. Escape quotes and backslashes inside JSON strings.
2. For [Codex hooks](https://learn.chatgpt.com/docs/hooks), merge the Codex
   snippet into a trusted project's `.codex/hooks.json`. Review and approve
   the exact hook definitions you trust in Codex after adding or editing them.
3. For [Claude Code hooks](https://code.claude.com/docs/en/hooks), use
   `.claude/settings.local.json` for personal project settings. Administrator
   policy may restrict custom hooks. Preserve existing settings and handlers
   for either provider. Avoid duplicate registrations.
4. In a new session, check the activity feed during authorized subagent work.
   If no events arrive, verify the project path, executable and host permissions.
   Manual signals remain available.

When the provider delivers `SubagentStart` and `SubagentStop`,
`agentbase office hook` records `working` and `stopped` respectively. The hook
stores the event name and leaves the assignment private. A recalled worker
needs another start event to reappear. Hooks provide no continuous heartbeat.

Project filters affect the displayed records only. They do not restrict access.

**Bağlı** (connected) indicates that the dashboard can reach its server.
In project mode **Görev planı** (task plan) shows records from `.agentbase/tasks.json`.
A claim cannot establish that a session is running. Signals and hooks leave
the task plan unchanged. A stop event cannot establish success or acceptance.

## Privacy and shutdown

The server binds only to `127.0.0.1` and has no login. Other accounts and
processes on the same machine may be able to view it. Do not expose or forward
the port. Office displays the project name and labels. Project mode also shows
the first 160 characters of each task description. Keep prompts, personal data,
secrets and command output out of these fields.

The AgentBase hook stores a 12-character digest prefix derived from the
session and agent IDs. It discards the raw IDs, prompts, transcript paths,
tool inputs and model replies. It stores no transcripts. Provider logging
policies are separate. The local file `.agentbase/office.json` retains the
latest 200 events and current records for up to 200 sessions. The feed shows
the latest 20 events and up to 20 file reports. Keep the file out of
version control.

Press **Ctrl+C** in the server terminal to stop Office. Closing the browser
tab leaves the server running. Hooks can still record events while the
server is off. To disable automatic recording, remove the AgentBase hooks
you added from provider settings. Existing local history remains on disk.
