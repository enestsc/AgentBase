---
name: agentbase-interaction-design
description: Use for interaction feedback, live updates, gestures or motion polish when timing, interruption or accessibility affects the task.
---

Within the frontend-engineer assignment, trace one important action from
input through acknowledgment, pending state, result and recovery. Distinguish
what the client knows immediately from what must wait for the service.
Preserve entered data on failure. Offer retry only when repeating the action
is safe. Guard against stale responses replacing a newer selection.

## Give motion a job

Decide what the user needs to notice. For direct manipulation, keep the
object attached to the pointer and settle it on release. For a disclosure,
anchor movement to its trigger, ease into the destination and let a second
press reverse the current transition. For a repeated keyboard action, try
instant feedback first. Use the project's motion tokens. If absent, start
with a brief 120–180 ms fade for local feedback and tune in the real flow.
Avoid animating every property or remounting focused content for an effect.

For a live view, preserve identity and selection across refreshes. Animate
meaningful state changes once. A polling tick, a task claim and confirmed
worker activity are different signals. Show the last observation time.
On a lost feed, label the snapshot stale, pause activity cues and retain
the last known state. Resume only from a fresh observation.

## Provide another way through

Use native controls and a visible keyboard focus indicator. Pair gestures
with buttons. Support Escape and restore focus when closing an overlay.
Give canvas or animated controls an equivalent labeled keyboard path. Under
prefers-reduced-motion, remove travel, idle loops and parallax while keeping
state changes clear. Give sustained decorative motion a pause control.
Announce meaningful updates without reading the whole feed on each refresh.

Exercise rapid repeat, cancellation, slow response, failure and recovery
where relevant. Compare pointer, keyboard, touch and reduced-motion results.
Report the observed sequence and anything untested in the handoff.
