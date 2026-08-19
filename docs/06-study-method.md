# How to study with this

**Status: outline only.** This doc gets written at the end of
[Phase 8](04-build-plan.md#phase-8-manual-verification), from twenty real
problems rather than from the design. Everything below is the agreed shape, kept
here so it is not rediscovered later.

The other five docs specify the tool. This one is the only doc addressed to you
using it.

## Planned sections

| Section | Content |
|---|---|
| The two loops | Capture and review, one command each, with a diagram |
| Re-solve before you read | The note is an answer key, not study material |
| Rating `felt` honestly | The 1 to 5 table, and why inflating it breaks the system from the inside |
| What to write in a session | The delta, not a rewrite. What each `approach` value asks of you |
| When you do not feel like it | `--defer` freely. `--retire` when you mean it. Neither is cheating, and both beat not opening the terminal |
| Reading the index | The felt trend, the practice count, and Needs attention |
| When the list gets long | Take the top three. Defer the rest in a single pass. Do not reset the schedule |
| A worked week | Monday to Sunday, real commands, realistic volume |
| What this is not | Not Anki, no cards, no streaks, no daily minimum |

## The two sections that carry the weight

**Rating `felt` honestly.** [NFR-8](03-nonfunctional-requirements.md#truthfulness)
forbids the model from writing `felt`, because a fabricated rating corrupts the
schedule invisibly: months later, a real 2 and an invented one are the same
bytes. A dishonest 2 does identical damage and no code can catch it. The doc has
to say so plainly. The design structurally stops the model from lying about how
it went, and you are the only remaining party who can.

**When you do not feel like it.** The natural failure is inflating `felt` to push
something 60 days away, which silently corrupts the schedule.
[`--defer`](02-functional-requirements.md#recording-a-session) is the pressure
valve that prevents it: it moves the date without touching the rating, and it
leaves a record. The doc should say outright that deferring ten problems in one
sitting is a good day, not a failed one.

## Why it waits for Phase 8

A worked week written before the tool has been used for a week is fiction. Every
other doc here is a specification, checkable against code; this one is a claim
about how the workflow feels, and the only evidence for it is the Phase 8 log.
