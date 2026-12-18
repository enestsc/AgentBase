---
name: agentbase-frontend-design
description: Use for a new screen, a redesign or a generic-looking interface that needs product-specific visual direction and responsive implementation.
---

Work as the assigned frontend-engineer within the allowed files. For critique
alone, use agentbase-visual-review and leave the implementation untouched.

## Establish the brief

Identify the person, their immediate decision and the evidence they need on
the first screen. Inspect a neighboring screen, current tokens, typefaces,
assets and the actual data shape. On a redesign, inventory links, inputs,
handlers, permission states and deep links that must survive. Preserve those
contracts. Never invent customer claims, photos, metrics or activity.

## Choose a composition

Consider two different ways to organize the **same content**. Pick the one
that helps the decision fastest within the user's visual direction. State the
tradeoff in one sentence. Keep the existing design language where it works.

- A dispatcher comparing delays needs aligned times, route names and the
  next exception in reading order. A full-width timetable can carry the page.
- An exhibition page can lead with an uncropped work, a precise caption
  and the date. Let the artwork determine the surrounding space.
- A live team room can pair a spatial scene with a selectable roster.
  Keep names and task details legible when the scene no longer fits.

Apply a swap test. If another product could use the page by changing only
the logo and heading, give real content more weight. Replace ornamental
badges, repeated icon tiles or a promotional hero with the comparison,
preview or control that makes this product useful. Keep cards for objects
people handle independently. Avoid nesting a surface around every label.

## Implement and inspect

Build one representative region at actual density first. Check that type
size, alignment and space still express reading order in grayscale. Let
long localized labels wrap, align comparable numbers and use accent color
for emphasis with a text or shape cue. On narrow screens preserve the
primary action and move secondary detail behind an accessible disclosure.

Inspect real, empty, loading, denied and failed states where applicable.
Compare the working flow with the original inventory. Use
agentbase-interaction-design for complex transitions. Report the chosen
direction, preserved behavior, observed viewport checks and remaining gaps
in the task handoff. Label unrendered layouts as unverified.
