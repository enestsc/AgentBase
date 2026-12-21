# Optional project packs

## Sources and selection

Reviewed snapshots are design references only. The prompts and synthetic
preview are original. No upstream code, templates, branding, executables,
hooks, plugins, MCP configuration or catalog downloads ship with these packs.

| Reference and pinned tree | License at review | Decision |
|---|---|---|
| [doorlessai/explainer-video](https://github.com/doorlessai/explainer-video/tree/54a75ec737d3f184998b5efeff1e823d6253c048) | [MIT, Crazy Mei](https://github.com/doorlessai/explainer-video/blob/54a75ec737d3f184998b5efeff1e823d6253c048/LICENSE) | Use a timed, code-driven walkthrough. Canvas keeps preview offline without a rendering toolchain. |
| [mukul975/anthropic-cybersecurity-skills](https://github.com/mukul975/anthropic-cybersecurity-skills/tree/87435c9b130524649ac81fbc06a886d074600ba5) | [Apache-2.0](https://github.com/mukul975/anthropic-cybersecurity-skills/blob/87435c9b130524649ac81fbc06a886d074600ba5/LICENSE), no NOTICE found in this tree | Select defensive questions answerable from local evidence. Exclude live targets, attack automation and upstream scripts. |

Use repeated `--pack` flags on **standalone** init or update. Only selected
native skills are installed. The named video specialist uses host defaults.
Load each prompt by name when needed. Use the existing security reviewer,
test engineer and independent verifier for separate stages.

| Pack | Decision and evidence |
|---|---|
| explainer-video | Can the viewer follow a verified result? Run the [offline Office walkthrough](../examples/explainer.py) with synthetic projects and skill events. |
| code-review | Does access depend on the correct owner? Trace the decision in a local change. |
| secret-audit | Could private data reach output? Check masking with dummy markers. |
| sbom | Can a component be traced to the supplied lock? Compare versions and digests. |
| secure-config | Does an override expose a service? Compare effective bindings. |
| threat-model | Who can read each field? Map trust boundaries before implementation. |
| fix-verification | Did the intended control change? Compare matched before/after and allowed behavior. |

An update without flags preserves the selection. Supplying packs replaces
the selection. Preview removal with `agentbase update --no-packs --dry-run`.
Review removals before switching to shared adapters.

## Preview the product locally

Run `python examples/explainer.py > tour.html` with AgentBase installed.
Open the generated file locally. Select Mağaza, Ödeme akışı and Kalite ve
test. Compare the skill events in Beceriler, open Uzmanlar and inspect
the quota panel. The example embeds the installed Office assets with
invented sample data. It starts no workers and reads no provider history.
Keep generated HTML and film exports outside the public diff.

## Local subscription feed

In a trusted shell with the selected account active, create a new random
pairing value. Keep it local. Use one Office tab. In the example the server
runs in the background in the same shell as the one-shot reader.

```sh
export AGENTBASE_QUOTA_CHANNEL="$(python -c 'import secrets; print(secrets.token_hex(16))')"
agentbase office --all-projects --quota codex &
office_pid=$!
# Wait for Office to print its loopback URL.
agentbase office quota-read
# When finished or before switching accounts
kill "$office_pid"
unset AGENTBASE_QUOTA_CHANNEL
```

For a combined view use `agentbase office --all-projects --quota both`.
Add `--refresh-codex` to request a fresh Codex reading at startup and
every four minutes until the server exits. This is optional. The browser
cannot initiate a provider refresh. Pair Claude from the same shell with
the same channel. Each feed has its own timestamp and expiry.

For Claude Code alone, generate a fresh channel, use `--quota claude` and start
the selected Claude session from that shell. The optional statusLine command
is `agentbase office statusline`. It consumes stdin and prints a short status.
Configure it explicitly only if desired. Preserve any existing command.
Use the same `office --port PORT` on both sides when overriding the port.

[Codex app-server](https://learn.chatgpt.com/docs/app-server) reads
`account/rateLimits/read` on demand from the active Codex CLI account.
The provider may contact its account service. Office starts no model turn.
Only 300 and 10080 minute windows count. [Claude statusline](https://code.claude.com/docs/en/statusline)
may omit both windows until an ordinary subscription response. Never send
a prompt to obtain a measurement. Identical cached Claude values keep their
original receipt time. Reset times come from the provider. Last measurement
is local receipt time, not a provider sampling guarantee. Expired windows
are hidden. After five minutes the entire reading is stale. Missing or
malformed fields do not become zero. An unavailable reader or lost Office
connection clears the displayed values.

A Claude Pro reading transcribed from the official Usage panel is a
separate observation. The paired sender can submit `state=screen` with
the observed epoch second in `at` and `values` containing the two
[used percentage, reset epoch] pairs. No image is sent. The card labels
this source in amber, marks it historical after five minutes and drops
each value at reset. A statusline update supersedes the observation.
Office cannot automatically read the desktop app just because it is open.

Office holds only filtered readings in memory. No quota telemetry, cloud
sync or remote listener. A fresh pairing separates
accounts without retaining identity. **Stop Office and rotate the channel
when switching accounts.** The status line does not identify the account.
An out-of-band switch cannot be detected before a new reading. Do not share
a channel between sessions. The local server trusts local processes. Host,
Origin, Fetch Metadata and a custom request header guard browser reads.
Do not proxy or forward the port.

## Development checks and remaining work

- Run the two isolated previews in the README, then the wheel and unit tests.
- Inspect the tour with keyboard and reduced motion. Check each scene of the exported cut.
  Check both Office widths, partial, missing, expired and disconnected states.
- Compare with the signed-in provider UI when available. Verify account
  changes with a fresh channel. Independent evidence acceptance remains open.
- Pilot only. At fcc1bb3, run the five OfficeServerTests six times per arm
  in alternating order with the same deep context limit. Compare office.py,
  office_hub.py and test_office.py plus verbose output against office.py
  plus the final three lines, retrieving more only on failure. Retain verbose
  logs privately. Both passed 6/6 without retries. Median local times were
  188.5 and 189 ms. Character-count estimates per pass were 12,005 and 4,833
  (characters divided by four, rounded up). No inference was run. Office
  counters lack matching task, commit, model, effort and acceptance labels.
  Collect matched runs before changing defaults or claiming token savings.

## Pairing without environment variables

Run `agentbase office quota-pair` once. It creates `~/.agentbase-quota-channel`
(owner-only, 32 hex characters). Office, the Windows launcher and the Claude
status line all read it, so the Claude desktop app, terminals and Startup
shortcuts share one channel without exporting anything. `AGENTBASE_QUOTA_CHANNEL`
still wins when set. A file with a link or shared permissions is ignored. Rotate it
with `agentbase office quota-pair --rotate` when switching accounts, then restart
Office and Claude Code. Without the CLI on PATH use
`python3 -m agentbase office quota-pair` with `PYTHONPATH=<repo>/src`.

## Where the Codex CLI is found

Codex limits are read through `codex app-server`. Office looks for `codex` on PATH, then for
the CLI bundled in the desktop app: the ChatGPT app on macOS, and on Windows the
`OpenAI.Codex` Store package. The Windows folder is versioned and cannot be listed, so Office asks
Windows for the package location with `Get-AppxPackage` instead of using a fixed path.
If neither is found the card shows an offline state.

## Windows startup with quota

The Windows launcher enables both quota feeds only when a valid
`AGENTBASE_QUOTA_CHANNEL` is set for the user; without it nothing changes.
Run `python -m agentbase office quota-pair` once (preferred), or set a fixed
pairing value in PowerShell, then restart the launcher:

```powershell
[Environment]::SetEnvironmentVariable("AGENTBASE_QUOTA_CHANNEL", -join ((1..32) | ForEach-Object { "{0:x}" -f (Get-Random -Max 16) }), "User")
```

Claude Code started from any new terminal then shares that channel. Set the Claude
`statusLine` command to `python -m agentbase office statusline` using the same
interpreter. A fixed value is only suitable for a single local account.
Rotate it with the same command when switching accounts. Codex limits refresh
every minute while Office runs and `codex` is on PATH.

## Third-party catalog

`src/agentbase/assets/skill-catalog.json` lists external skills and tools with
the reviewed commit, license (`null` when GitHub cannot identify one), cost,
risk note and verdict (`core`, `suggest`, `hold`). It holds references only:
no upstream code ships, and nothing is installed or fetched at runtime.
Summaries of purpose and compatibility come from repository descriptions and
READMEs that were not all read in full; they are not test evidence. Star counts
and dates are a snapshot from the `checked` date. `core` means "propose first",
not "installed". `agentbase recommend` returns matching entries in `external`;
`agentbase library --catalog` returns all of them. Rebuild the visual page with
`python scripts/build_atlas.py`.
