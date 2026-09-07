# NotAI

A CLI that turns shapeless drafts in `inbox/` into consistently formatted notes
in `problems/`, then schedules them for re-solving. One author, one machine,
studying for interviews.

Two loops, one command each. `notes add` captures a problem you just solved.
`notes session` records that you came back to it, and moves the due date - or
defers it, or retires the problem. Sessions live in `sessions/<stem>/` and are
append-only.

The notes are not in this repo. They are a separate git repo at `notes/`,
gitignored here, so `inbox/` and `problems/` above are relative to that notes
root. The tool creates that repo and commits every accepted note to it from
Python - no remote, no hosting account. See
[Where the notes live](docs/02-functional-requirements.md#where-the-notes-live)
and [Version control](docs/02-functional-requirements.md#version-control).

Status: the MVP is built and green, phases 0 to 7. Read [docs/README.md](docs/README.md) first, then start at [Phase 8](docs/04-build-plan.md#phase-8-manual-verification), the manual verification against a real model.

## Rules that need the author's approval to change

Every requirement lives in `docs/` under a stable ID. The eight below came from
the author directly, so treat them as fixed rather than as design choices open
for revision.

| Rule | Detail | ID |
|---|---|---|
| Never invent a personal fact | The model may infer objective facts such as difficulty or optimal complexity. It may never infer the date, time spent, the `felt` rating, or what was hard | NFR-8, FR-16 |
| Declare everything inferred | Any value the model derived rather than read is listed in the `inferred` frontmatter list | FR-17 |
| The model chooses, it never authors identifiers | Tags come from the closed vocabulary in `taxonomy/tags.yml`. `related` links point at filenames that exist on disk | FR-9 |
| No LLM ever touches a session | Every session field is a personal fact, `approach` included. Sessions are written by the author or by deterministic code, never by the model | NFR-1, FR-54 |
| Never lose a draft | A file in `inbox/` is deleted only after its note is written to `problems/`. The same rule covers editor text: a rejected session is kept at a named temp path | NFR-4, FR-60 |
| The schedule is a suggestion | Deferring is a recorded first-class action, not a failure. No streaks, no daily minimum, and the due list is capped | FR-66, FR-67 |
| Notes stay private | Drafts, notes, sessions, and the index live in the separate notes repo. This repo never tracks them, and no command writes outside the notes root | NFR-28, FR-47 |
| ASCII only | Applies to generated notes, docs, and system prompts written for other agents | NFR-11 |

## Writing text in this repo

The author finds non-ASCII punctuation hard to read and hard to type, so stay
inside ASCII everywhere:

| Instead of | Write |
|---|---|
| em dash or en dash | `-` |
| arrow | `->` |
| ellipsis character | `...` |
| curly quotes | straight quotes |

Reserve quotation marks for actual quoted text rather than emphasis, and use
backticks for code identifiers. NFR-11 is requested in the system prompt and
enforced by `notes lint` (FR-32), since a prompt instruction alone does not hold.

## The changelog is for code

`CHANGELOG.md` records behaviour changes in the tool. Docs and spec edits never
get an entry - not `docs/`, not this file, not `CONTRIBUTING.md`. Editing a
requirement is not implementing it, so the entry waits until the code lands. The
full rule is in [CONTRIBUTING.md](CONTRIBUTING.md#changelog).

## What this project uses from outside the repo

| What | Where | Note |
|---|---|---|
| Approved design doc | `~/.claude/plans/i-want-to-create-wild-quasar.md` | Exists only on the machine it was written on |
| docs-review skill | `~/.claude/skills/docs-review` | Becoming its own repo later |
