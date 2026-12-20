---
name: agentbase-explainer-video
description: Produce a narrated product film, repository tour or technical walkthrough from verified behavior, with editable scenes and offline review.
---

## Decide what the viewer will try

Read the brief, one relevant workflow and the real interface. Identify the
viewer, problem, observable change and first safe action. Use the requested
language, runtime and aspect ratio. For an open-ended product tour, plan a
two to three minute landscape cut and let the story determine the length.
A renderer smoke test does not qualify as the film.

## Direct the story

- Open on a problem the audience recognizes. Show the product in use in
  the first beat. Follow one named example from a decision to its result.
- Trace a real interaction through multiple views. For AgentBase, follow
  project → provider → session → desk → skill evidence. Separate reported
  usage and remaining subscription limits. Show a failure, the scoped
  change, the same check passing and a next step the viewer can reproduce.
- Write natural narration. Mark emphasis, pauses and pronunciation. Time
  scenes to the actual audio. For every beat record in/out, spoken line,
  source, focal area, movement, caption and the end state to verify.
- Keep approved product assets local. Use a fresh fixture and the real
  renderer for UI. Label sample data throughout. Never capture a personal
  desktop, transcripts, account details, private project names or live
  balances for a public cut. Keep personal live viewing separate.

## Produce a review cut

1. Choose a visual system from the product. Block the opening, a dense
   detail and the ending before rendering. Use wide shots for orientation,
   tracked close-ups for decisions and a visible response to each action.
   Preserve UI proportions. Animate the product, pointer and focus cues.
2. Use deterministic local HTML/Canvas scenes and a time-based renderer.
   Prefer the product's own animation functions. Use Three.js only when
   the spatial story needs it and it is already approved. Keep tooling
   outside the runtime package. No upstream hooks or hosted rendering.
3. With available local tools, record or synthesize original narration,
   create or license a score, mix below speech and check peaks. Provide
   synchronized captions. Make the preview keyboard accessible with seek,
   pause and replay. Do not autoplay on reduced-motion systems.
4. Export a playable MP4 when available, typically 1080p H.264 with AAC.
   Keep editable sources, scene timings and subtitles alongside the cut.
   If export or audio is blocked, explain the gap and deliver the working
   preview. Never silently substitute a storyboard for a requested video.

## Review before delivery

Decode the exported file. Check duration, audio, sync, transitions, first
and last frames and one frame per scene. Inspect dense labels on small
and large screens, Unicode, pointer alignment, contrast and caption safe
areas. Check for accidental network calls and private content. Verify
claims with real tests. List any simulations and missing evidence. Return
the playable cut, poster, source and review notes. Preserve earlier cuts
and use time-coded feedback for revisions until the viewer approves.
