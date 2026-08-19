# Purpose and scope

This project exists so that LeetCode notes get written consistently without the
author having to format them by hand, and so that they get re-read instead of
rotting.

## The problem

Notes taken after a solving session are shapeless. Formatting them properly is
tedious enough that it gets skipped, and once a few files diverge the repo stops
being searchable. Worse, most notes repos are write-only: they are filled for
three weeks and never opened again, which makes them worthless as study material.

Three failures to prevent, then:

| Failure | Cause | Countermeasure in this design |
|---|---|---|
| Inconsistent files | Hand-formatting is tedious after a long session | LLM formatter; you write shapeless text |
| Write-only archive | No reason to reopen a note | Computed review schedule driven by a personal difficulty rating |
| Abandonment under guilt | The due list becomes an unpayable debt | Deferring costs one command and is recorded, not punished. The list is capped. No streaks |

## The schedule is a suggestion

Every spaced-repetition tool dies the same way: the backlog grows past what a
sitting can clear, the list becomes an accusation, and you stop opening it.
Solving the write-only archive by building a guilt machine is not a fix.

So skipping is a first-class action. `notes session --defer` moves a due date
without touching the rating, and `--retire` takes a problem off the list for
good. Both are recorded as [sessions](02-functional-requirements.md#sessions).

| What a skip means | Honest | What the system does |
|---|---|---|
| Not today, I am tired | Yes | Push it a week |
| I know this cold, stop asking | Yes | Stop scheduling it |
| I am avoiding this because it is hard | No | Nothing detects this. The record makes it visible to you |

No code can separate the third from the first, and none should try. What the
design does instead is make a skip recorded rather than silent. Three defers in a
row on `word-ladder` is not something the tool punishes; it is something you read
six weeks later and recognise.

The alternative failure is worse. Without a cheap defer, the way to push a
problem away is to inflate its `felt` rating, which corrupts the schedule
invisibly and forever.

## Who this is for

One person: the author, on their own machine, studying for interviews. Not a
team, not a product, not a public tool. Every design decision may assume a single
trusted user with shell access.

The notes themselves are private and the CLI is not, so they are two repos. The
notes repo lives at `notes/` inside the project working copy and is ignored by
it. The tool creates it and commits to it for you, with no remote and no hosting
account involved: see
[Where the notes live](02-functional-requirements.md#where-the-notes-live) and
[Version control](02-functional-requirements.md#version-control).

## What done looks like

The MVP is done when all of these hold:

1. A shapeless note dropped in `inbox/` becomes a correctly formatted file in
   `problems/` after one `notes add` and one keypress.
2. Re-solving a problem is one `notes session`, and the due date moves.
3. The notes repo's `README.md` regenerates from the notes and sessions alone and
   is never hand-edited.
4. `notes lint` passes on the whole repo and runs in CI.
5. Across 20 real problems, at least 16 were accepted without editing the
   generated file by hand to fix formatting.

Point 5 is the real test. The others are checkable by a machine; that one tells
you whether the tool is actually usable. The threshold is measured in
[05-verification.md](05-verification.md#exit-criteria), which is where it may be
changed; 16 of 20 allows the model an off day without letting a broken formatter
through.

## Non-goals

Listed because each one is a plausible feature that would cost weeks and is not
wanted.

| Not building | Why |
|---|---|
| A general-purpose agentic formatting framework | The generic case has no second user yet. Build the specific tool; generalise only if a second use appears |
| Any design work for note kinds other than LeetCode | Same rule. See [the seam](#where-the-seam-already-falls) for why that costs nothing later |
| A LeetCode API client or scraper | Pasting a URL is fine, and scraping breaks constantly |
| A web UI or hosted service | Local CLI plus GitHub rendering covers every use |
| Cards, streaks, daily minimums, or an SM-2 grading algorithm | A due-date list plus defer and retire is enough. Anki exists if more is needed |
| Multi-user support, auth, sync | One person, one machine, git is the sync |
| Push, pull, or any awareness of a remote | Recording a note is automatic; sending it off the machine stays a decision you make |
| Solution code execution or test running | LeetCode already does this |

### Where the seam already falls

The author wants maths notes eventually. Nothing here designs for that, per the
rule above. It is worth recording that the split already lands in the right
place, so nobody feels a need to generalise early.

| Layer | LeetCode-specific? |
|---|---|
| A session: I attempted X on date D, it felt F, here is what changed | No |
| The schedule, defer, retire, and the due list | No |
| `difficulty`, `complexity`, `url`, the tag vocabulary | Yes, and all of it lives in the note |

A second note kind would need a second note schema. It would not need a second
scheduler.

## Project lifecycle

```mermaid
flowchart LR
    S[Spec] --> M[MVP via TDD]
    M --> V[Manual verification<br/>20 real problems]
    V --> O[Optimise]
    O --> U[Steady use]
    V -.->|prompt is bad| O
```

Explicitly a POC first. The MVP is allowed to be slow, to have an ugly diff view,
and to call the LLM inefficiently.

Three constraints hold from day one anyway, and they are the same three named at
the top of [03-nonfunctional-requirements.md](03-nonfunctional-requirements.md):
NFR-4 (never lose a draft), NFR-8 (never invent a personal fact), and NFR-11
(ASCII only). Everything else is deferred to the optimisation phase.

## Vocabulary

Terms used with a specific meaning throughout these docs.

| Term | Meaning |
|---|---|
| Project repo | This repo: the CLI, its tests, and these docs |
| Notes repo | The separate git repo holding drafts, notes, and the vocabulary. Local, private, no remote required |
| Notes root | Where the notes repo sits, `notes/` by default. Every data path in these docs is relative to it |
| Note | One markdown file in `problems/`, one LeetCode problem |
| Session | One markdown file in `sessions/<stem>/`, one attempt at a problem on one day. Append-only, never written by the LLM |
| Session kind | `practice`, `defer`, or `retire`. Decides how the next due date is computed |
| Draft | An unformatted file in `inbox/` written by the author |
| Draft header | The optional frontmatter block opening a draft, carrying `felt`, `time`, and `solved` |
| Proposal | A rendered note awaiting accept or reject, in `.proposals/` |
| Inferred field | A value the LLM derived rather than read from the draft |
| Personal field | A fact only the author can know: date, time spent, `felt`, what was hard |
| Objective field | A fact derivable from the problem itself: difficulty, optimal complexity |
| Extraction schema | The subset of the note schema the LLM is asked to fill. Holds no personal field |
| Vocabulary | The closed tag list in `taxonomy/tags.yml` |
| Backend | An LLM provider adapter satisfying the `Backend` protocol |
