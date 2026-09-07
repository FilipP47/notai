# Functional requirements

What the system must do. Each requirement has a stable ID that tests reference,
and an MVP column: `yes` means it ships in the first version, `later` means it is
deferred to the optimisation phase.

## Where the notes live

The notes are not in this repo. They are a second git repo, sitting inside the
working copy and ignored by this one.

```
notai/                    <- this repo: the CLI and its docs
  tools/src/notes/        <- the code
  docs/
  .gitignore              <- contains: notes/
  notes/                  <- the notes root: its own git history
    inbox/
    problems/
    sessions/
    taxonomy/tags.yml
    README.md             <- the generated index
```

`notes/` is the **notes root**. Every data path in these docs - `inbox/`,
`problems/`, `sessions/`, `taxonomy/tags.yml`, `README.md` - is relative to it.
Tool paths are written in full from the project repo root
(`tools/src/notes/schema.py`), so the two are never confused.

| ID | Requirement | MVP |
|---|---|---|
| FR-45 | The notes root resolves as `--notes-dir`, else the `notes/` directory beside the code, found from the package location rather than the working directory | yes |
| FR-46 | A notes root that is missing or is not a directory exits non-zero naming the resolved path, before any other work | yes |
| FR-47 | No command reads or writes outside the notes root, except the tool's own templates and prompts | yes |

FR-47 is what keeps the split real. The CLI has no reason to touch the project
repo at runtime, and a bug that wrote a note into `docs/` would leak private study
material into the repo you publish.

The notes root needs no remote and no hosting account. It is a plain local git
repo that the tool creates and commits to on its own, described next.

## Version control

Every accepted note is committed to the notes root as it lands, by the tool, from
Python. You never type a git command to record a note, and you never set up a
remote to start using one.

| ID | Requirement | MVP |
|---|---|---|
| FR-48 | If the notes root is not a git repo, the tool runs `git init -b main` in it and commits a `.gitignore` holding `.proposals/`, before its first write | yes |
| FR-49 | A command that writes stages exactly the paths that run wrote and commits them. No other path is ever staged | yes |
| FR-50 | The `notes add` commit message is `add: <filename stem>`, matching the commit style in [CONTRIBUTING.md](../CONTRIBUTING.md#commits) | yes |
| FR-65 | The `notes session` commit message is `session: <stem> <date>` | yes |
| FR-51 | A notes root with a merge, rebase, or cherry-pick in progress exits non-zero before any write | yes |
| FR-52 | A failing git command exits non-zero and reports git's stderr. Files already written stay on disk, and nothing is rolled back | yes |

FR-49 has two callers. An accepted `notes add` stages the new note, the deleted
draft, session 1 if one was written, and the regenerated `README.md`. A
`notes session` run stages the session file and `README.md`.

FR-49 is the load-bearing one. Editing a note goes through `$EDITOR` rather than
the CLI, so the tool never observes an edit and must not guess at one: a
hand-edited `problems/lru-cache.md` left dirty stays dirty instead of being swept
into an unrelated `add: two-sum` commit. `git add -A` would break that in one
line.

FR-52 keeps git subordinate to NFR-4. The note is written before it is committed,
so a git failure costs you a commit, never a note.

### What runs before anything is written

Every write command runs the same preflight, in this order. Each step exits
non-zero on failure, and no step after a failure runs.

1. Resolve the notes root (FR-45).
2. Refuse a missing root, or one that is not a directory (FR-46).
3. Refuse a root mid-merge, mid-rebase, or mid-cherry-pick (FR-51).
4. `git init -b main` if the root is not yet a repo (FR-48).
5. The command's own guard: FR-43 for `add`, FR-58 and FR-59 for `session`.
6. The configured model and its key variable, for `add` only (FR-44).

Step 2 refuses a missing directory while step 4 happily creates a repo, which
looks inconsistent until you consider the failure it prevents: a typo'd
`--notes-dir` should never silently produce a second, empty notes root. A
directory that exists is you saying where the notes are; a repo inside it is
bookkeeping the tool can own.

Everything lands on `main`, always. There is no build to break, no reviewer, and
nothing to abandon, so a branch would buy nothing and would force the tool to own
a merge policy. FR-48 pins the initial branch rather than inheriting whatever
`init.defaultBranch` happens to be, so the branch name is a fact you can rely on
- when adding a remote by hand, for instance. `git init -b` needs git 2.28 or
newer.

### How the git calls are made

`subprocess`, not a git library:

```python
def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(notes_root), *args],
        check=True, capture_output=True, text=True,
    ).stdout
```

| Decision | Rationale |
|---|---|
| `subprocess` over `GitPython` | Five commands need no object model, and no new dependency sits near the API keys (NFR-27) |
| `git -C <root>` on every call | The process working directory never changes, so FR-47 holds by construction |
| Scoped pathspecs, never `git add -A` | FR-49 |
| Commit after the write, never before | FR-52, NFR-4 |

### If you want a remote

The tool commits locally and stops there. Remotes are entirely yours: the CLI
never pulls, never pushes, and never reads a remote's state.

```bash
cd notes
git remote add origin git@github.com:you/leetcode-notes.git
git push -u origin main
```

After the `-u`, later pushes are `git push` from the notes root.

| Who | Does |
|---|---|
| The tool | `git init`, stage the paths it wrote, commit. Local only |
| You | Adding a remote, pulling, pushing, and resolving anything that goes wrong |

That split is deliberate. Pushing sends private study material off the machine
and pulling can rewrite your working tree, so both stay actions you take on
purpose. It also keeps the exit code of `notes add` meaning one thing: your note
is saved. A flaky network can never make a successful capture look like a
failure.

### Working across two machines

Pull at the start of a session, push at the end:

```bash
cd notes && git pull
notes add                 # as many as you like, each committed locally
cd notes && git push
```

Branches do not help here and the notes repo does not use them. Two machines on
two branches still have to merge, with the same conflicts, plus the ceremony.

Little actually collides. Two machines adding different notes touch different
files and merge cleanly. The one realistic conflict is `README.md`, which both
machines regenerate.

A conflict in a generated file is never worth resolving by hand. Take either
side, then rebuild it:

```bash
git checkout --ours README.md    # --theirs works equally well
git merge --continue
notes index                      # correct index for the merged set of notes
```

That works because the index is a pure function of the notes on disk (FR-26) and
byte-stable (NFR-2), so regenerating after a merge always yields the right answer
whatever the merge produced.

If a pull does leave the repo mid-merge, FR-51 stops the next `notes add` rather
than committing a note on top of a half-finished merge. The tool will not try to
repair the situation; it names it and exits, and you fix it with git.

## Note format

| ID | Requirement | MVP |
|---|---|---|
| FR-1 | A note is one markdown file in `problems/` with a YAML frontmatter block and a markdown body | yes |
| FR-2 | The filename stem is the note identifier. No `slug` field is stored | yes |
| FR-3 | Frontmatter fields: `title`, `url`, `difficulty`, `felt`, `tags`, `related`, `solved_on`, `time_spent_min`, `complexity`, `inferred` | yes |
| FR-4 | Every field except `title` and `tags` may be null | yes |
| FR-5 | `difficulty` is one of `easy`, `medium`, `hard` | yes |
| FR-6 | `felt` is an integer 1 to 5 (1 trivial, 2 smooth, 3 struggled, 4 needed a hint, 5 read the solution) | yes |
| FR-7 | `complexity` has `mine` and `optimal`, each with `time` and `space` strings | yes |
| FR-8 | Body sections: `What was hard`, `My solution`, `Optimal approach` | yes |
| FR-39 | A rendered note parses back into an equal model. Parsing strips the ` (inferred)` heading suffix and is the exact inverse of FR-18 | yes |

FR-39 is what lint (FR-31) and the index (FR-26) both stand on. Without it there
are three separate readers of the note format and only one writer.

## Tag vocabulary

| ID | Requirement | MVP |
|---|---|---|
| FR-9 | Legal tags are listed in `taxonomy/tags.yml` and nowhere else | yes |
| FR-10 | `tags.yml` is loaded at runtime into a Python `Enum` used as the schema type | yes |
| FR-11 | A note carrying a tag outside the vocabulary fails validation | yes |
| FR-12 | The LLM receives the full vocabulary in its prompt and may only choose from it | yes |
| FR-13 | `tags.yml` supports an alias map (`two-pointer -> two-pointers`) applied before validation | later |

## The draft

A draft is whatever the author types. It may open with a YAML frontmatter block
carrying the personal facts, followed by prose in any shape or order.

```markdown
---
felt: 3
time: 40
solved: 2026-08-09
---

two sum, hash map one pass. tried sorting + two pointers first,
that was O(n log n) and the indices got mangled.

## hard
kept trying to sort before realising I needed the original indices.
```

| ID | Requirement | MVP |
|---|---|---|
| FR-40 | A draft may open with a frontmatter block. Only `felt`, `time`, and `solved` are read from it, mapping to `felt`, `time_spent_min`, and `solved_on`. Absent keys stay null | yes |
| FR-41 | `What was hard` is copied verbatim from the draft: the first body section under a heading matching `hard` or `what was hard`, case-insensitive, up to the next heading. No such heading means null | yes |

Nothing else in the draft is parsed. Everything below the frontmatter is prose
for the LLM to sort out.

`solved` and `felt` do double duty: they fill the note's `solved_on` and `felt`,
and together they date [session 1](#sessions). A header carrying only one of them
still produces a note, just an unscheduled one (FR-56).

## The formatter

| ID | Requirement | MVP |
|---|---|---|
| FR-14 | `notes add` reads one draft from `inbox/`, extracts fields, and renders a note | yes |
| FR-15 | The LLM may infer only the paths marked inferable in [Inferable paths](#inferable-paths) | yes |
| FR-16 | The schema handed to the backend contains no personal field, and the backend receives the draft body only, never the personal frontmatter | yes |
| FR-17 | Every inferred field path is listed in the `inferred` frontmatter list | yes |
| FR-18 | Rendered headings for inferred body sections are suffixed ` (inferred)` | yes |
| FR-19 | The LLM chooses `related` entries only from filenames that exist in `problems/`. An entry is a filename stem, without the `.md` extension | yes |
| FR-20 | A field the LLM cannot fill is left null, never guessed | yes |
| FR-42 | On a validation failure the error text is fed back to the backend and extraction is retried, to a maximum of 3 attempts per run. After the third, `notes add` exits non-zero, writes no proposal, and leaves the draft in place | yes |
| FR-43 | A draft whose derived filename already exists in `problems/` is refused before any LLM call, naming the existing path | yes |
| FR-21 | A draft naming an existing problem updates that note's `solved_on` and `felt` rather than being refused by FR-43 | later |

FR-16 is the structural half of [NFR-8](03-nonfunctional-requirements.md#truthfulness).
The model cannot fabricate a `felt` rating because there is no `felt` in the
schema it fills. FR-40 and FR-41 fill those four fields instead, or leave them
null.

### Inferable paths

Paths are dotted. Frontmatter paths are field names; body sections are
`body.` plus the heading in snake_case.

| Path | Kind | May appear in `inferred` |
|---|---|---|
| `difficulty` | objective | yes |
| `url` | derived | yes |
| `tags` | derived | yes |
| `related` | derived | yes |
| `complexity.optimal` | objective | yes |
| `body.optimal_approach` | objective | yes |
| `title` | authored | no |
| `complexity.mine` | authored | no |
| `body.my_solution` | authored | no |
| `felt`, `solved_on`, `time_spent_min`, `body.what_was_hard` | personal | not in the schema at all |

Any other string in `inferred` fails validation. The authored rows exist in the
schema because the model reads them out of the draft, but claiming to have
inferred one is a bug, not a disclosure.

## Sessions

A note records how a problem was solved. A **session** records one attempt at it,
on one day. Re-solving `two-sum` appends a session; it never rewrites the note.

```
sessions/
  two-sum/
    2026-08-13.md       <- first solve, felt 3
    2026-08-27.md       <- redone, felt 2
    2026-11-04.md       <- redone, felt 1
  lru-cache/
    2026-08-01.md
```

Sessions are append-only, the same posture as NFR-4. A session is a fact about a
day, and days do not change. That is what keeps the felt history - `3 -> 2 -> 1`
- readable a year later.

| ID | Requirement | MVP |
|---|---|---|
| FR-53 | A session is `sessions/<stem>/<YYYY-MM-DD>.md`. One session per problem per day | yes |
| FR-54 | Session frontmatter is `problem`, `reviewed_on`, `kind`, and the kind-dependent fields in [Fields](#fields) | yes |
| FR-55 | `problem` must match the parent directory and an existing note. `reviewed_on` must match the filename | yes |
| FR-69 | A practice session with a predecessor requires `approach` and a `## What changed` section, and requires `## Solution` when `approach` is not `same` | yes |

### Three kinds

One `kind` field, one schema, one append-only history. There is no separate file
type for a skip.

| `kind` | Means | Next due |
|---|---|---|
| `practice` | You actually did it | `reviewed_on + interval(felt)` |
| `defer` | Not now | `reviewed_on + defer_days` |
| `retire` | I know this, stop scheduling | Never |

Un-retiring is recording a normal practice session. Nothing is ever deleted.

### Fields

| Field | `practice` | `defer` | `retire` |
|---|---|---|---|
| `problem` | required | required | required |
| `reviewed_on` | required | required | required |
| `kind` | required | required | required |
| `felt` | required, 1 to 5 | absent | absent |
| `approach` | required if a prior practice session exists, else absent | absent | absent |
| `time_spent_min` | nullable | absent | absent |
| `solved_unaided` | nullable | absent | absent |
| `defer_days` | absent | required | absent |

`defer_days` is stored rather than looked up, because `--defer 30` is you naming
a duration, not selecting a policy. `felt` stays a rating whose interval lives in
`taxonomy/review.yml` (FR-23), so that file keeps its meaning.

### A practice session

```markdown
---
problem: two-sum
reviewed_on: 2026-08-27
kind: practice
felt: 2
time_spent_min: 12
solved_unaided: true
approach: same
---

## What changed
Same hash map, but I check for the complement before inserting rather
than after. That is the [3,3] case I got wrong in August.
```

`approach` is one word from a closed set, and it decides how much you write:

| `approach` | Body | Meaning |
|---|---|---|
| `same` | `## What changed` alone, often one line | Same solution, maybe cleaner |
| `better` | Plus `## Solution` with the code | The note is now stale |
| `different` | Plus `## Solution` with the code | A second valid approach worth keeping |
| `worse` | Plus `## Solution` with the code | You regressed. The most useful session you will write |

### A defer or retire session

```markdown
---
problem: word-ladder
reviewed_on: 2026-09-03
kind: defer
defer_days: 7
---

On holiday, back Monday.
```

Body is optional prose, no headings. A one-line reason is useful and never
required.

### The first session has no predecessor

`notes add` writes session 1 itself, and there is nothing to compare it against.
So `approach` is absent, `## What changed` is absent, and the body is empty - the
note **is** the write-up of session 1.

| ID | Requirement | MVP |
|---|---|---|
| FR-56 | An accepted `notes add` also writes session 1, dated from the draft header's `solved`, when that header carried both `solved` and `felt`. Session 1 has no `approach` and an empty body | yes |

### No LLM touches a session

Every field is a personal fact under the [NFR-8](03-nonfunctional-requirements.md#truthfulness)
definition - the date, the rating, the time, what went wrong, whether you skipped
- so there is nothing left to infer. Even `approach` is a judgement only you can
make.

This needs no new ID. NFR-1 already reads "every command except `notes add` is
deterministic and offline", which covers `notes session` the moment the command
exists.

## Recording a session

```
notes session two-sum              # practice, opens $EDITOR
notes session two-sum --defer      # no editor, +7d from review.yml
notes session two-sum --defer 30   # no editor, +30d
notes session two-sum --retire     # no editor, off the list
```

| ID | Requirement | MVP |
|---|---|---|
| FR-57 | `notes session <stem>` opens `$EDITOR` on a pre-filled template, validates, writes, regenerates the index, and commits | yes |
| FR-58 | A session already existing for that stem and date is refused, naming the path | yes |
| FR-59 | A stem with no note in `problems/` is refused before the editor opens | yes |
| FR-60 | A session failing validation is not written, and the error names a temp path holding what the author typed | yes |
| FR-66 | `notes session --defer [days]` and `--retire` write their session with no editor. The two flags are mutually exclusive | yes |

The practice path opens `$EDITOR` on a template with `problem`, `reviewed_on`,
`kind`, and the required headings pre-filled. An editor buffer left empty or
unchanged aborts the run, writes nothing, and exits 0.

FR-66 exists because skipping has to cost one line of typing or it will not get
used, and an unused skip means an abandoned tool.

FR-60 is NFR-4 applied to a new input. The rule is never lose what the author
wrote, and editor text is exactly that.

## Review scheduling

The due date comes from the most recent session, whatever kind it is. The note
itself never carries a date the schedule reads.

| ID | Requirement | MVP |
|---|---|---|
| FR-61 | The due date comes from the latest session by kind: `practice` adds `interval(felt)`, `defer` adds `defer_days`, `retire` and no-session are never scheduled | yes |
| FR-23 | Intervals live in `taxonomy/review.yml`. Defaults: felt 1 = 60d, 2 = 30d, 3 = 14d, 4 = 7d, 5 = 3d, plus a `defer_days` default of 7 | yes |
| FR-62 | `notes review` prints DUE and COMING UP, the latter covering the next 7 days, most overdue first, with days as a neutral figure | yes |
| FR-67 | `notes review` shows at most 10 rows per section and a count of the rest. `--all` removes the cap | yes |
| FR-68 | A problem whose last 3 or more sessions are all `defer` is marked in `notes review` | yes |

```
$ notes review

DUE
   47d  two-sum           felt 3, last done 2026-06-27
   12d  word-ladder       deferred 3x in a row - retire it, or sit down with it
    5d  lru-cache         felt 4, last done 2026-08-01
    0d  merge-intervals   felt 5, last done 2026-08-10

COMING UP
   +2d  course-schedule   due 2026-08-15
   +6d  valid-parens      due 2026-08-19

23 more due (--all)
```

Three deliberate choices, all following from
[the schedule is a suggestion](01-purpose.md#the-schedule-is-a-suggestion):

| Choice | Why |
|---|---|
| At most 10 rows per section, then a count | A 40-line wall is what makes you close the terminal. This is the single biggest anti-abandonment fix |
| No OVERDUE, no exclamation, just a neutral `47d` | The number is information. The shouting is a nag |
| 3+ consecutive defers is marked | Not a scold. It says the honest answer is `--retire`, or that this one is genuinely hard |

A note whose draft header carried no `solved` or `felt` has no session 1 and is
never scheduled (FR-56, FR-61). Running `notes session <stem>` fills the gap by
hand.

`notes review` is the only command that reads the clock. That is what keeps the
generated index date-free and byte-stable (NFR-2).

### Replaced requirements

Three IDs were retired when sessions landed. They are listed here rather than in
a requirement table, because a retired ID is not a requirement: it must not be
reused, and the NFR-20 meta-test must not look for a test naming it.

- **FR-22**, due date is `solved_on + interval(felt)`. Replaced by FR-61.
  Scheduling reads sessions, not the note.
- **FR-24**, a note with a null `felt` or `solved_on` is never scheduled.
  Replaced by FR-61 with FR-56. A note with no session is never scheduled, which
  reproduces the old behaviour without a special case in the due-date rule.
- **FR-25**, `notes review` lists due problems, most overdue first. Replaced by
  FR-62.

## Generated index

The index is the notes repo's own `README.md`, so the notes root opens on a
browsable table of what you have solved - on disk, and on a remote if you ever
add one. The project repo's `README.md` is hand-written and no command ever
touches it (FR-47).

| ID | Requirement | MVP |
|---|---|---|
| FR-26 | `notes index` regenerates the notes root `README.md` from frontmatter alone, with no dependence on the current date | yes |
| FR-27 | `README.md` opens with a generated-file warning | yes |
| FR-28 | Sections: By tag, By difficulty, Needs attention, Stats | yes |
| FR-29 | Needs attention lists notes missing `solved_on`, `felt`, `complexity.mine`, or a `My solution` body, and names which are missing | yes |
| FR-64 | `README.md` shows a per-problem practice count and felt trend, and marks retired problems. All date-free | yes |
| FR-30 | By felt rating, and a solved-per-week chart | later |
| FR-70 | Needs attention flags a worsening felt trend | later |

FR-64 is what you open the repo to look at. Session counts, felt trends, and
retirement are facts about files on disk rather than about today, so NFR-2
survives:

```
| Problem         | Difficulty | Tags            | Done | Felt             |
|-----------------|------------|-----------------|------|------------------|
| two-sum         | medium     | array, hashing  | 3x   | 3 -> 2 -> 1      |
| lru-cache       | medium     | design, hashing | 1x   | 4                |
| merge-intervals | easy       | array, sorting  | 4x   | 2 -> 1 (retired) |
```

| Rule | Detail |
|---|---|
| `Done` counts practice sessions only | A defer is not practice |
| The trend lists practice `felt` values in order | Defers and retires do not appear in it |
| A retired problem is marked | The index shows what you have finished with, not only what is pending |
| A note with no session | `0x` and an empty trend |

FR-70 is `later` because tuning what counts as worsening needs real data. Its
Phase 9 trigger is the felt column showing regressions you keep missing.

Due for review is deliberately absent from `README.md`. Due dates move at
midnight with no note touched, so putting them in a committed file makes a daily
diff out of nothing. `notes review` answers that question on demand.

FR-29 flags only the four absences that hurt: the first three break scheduling
or comparison, and a note with no solution is not study material. Every other
field is allowed to stay null in silence.

## Lint

| ID | Requirement | MVP |
|---|---|---|
| FR-31 | `notes lint` validates every note against the Pydantic schema | yes |
| FR-32 | `notes lint` fails on any non-ASCII byte in `problems/` or `README.md`, reporting file, line, column, and the offending codepoint in escaped form | yes |
| FR-33 | `notes lint` fails on a `related` entry with no matching file | yes |
| FR-34 | `notes lint` exits non-zero on any failure and prints every problem found, not just the first | yes |
| FR-63 | `notes lint` validates every session file, and that a note with at least one session agrees with its earliest | yes |

FR-32 reports the escape, never the character, because lint output is generated
text and NFR-11 applies to it too:

```
problems/two-sum.md:14:32: non-ASCII U+2014 (em dash)
```

FR-63 runs the FR-31 to FR-34 rules over `sessions/` as well:

| Check | Failure it catches |
|---|---|
| Schema | Field types and the 1 to 5 `felt` range |
| Field presence matches `kind` | `felt` on a defer, `defer_days` on a practice |
| `approach` presence | Present on a first session, absent on a later one |
| `## Solution` presence | Missing when `approach` is `better`, `worse`, or `different` |
| `problem` matches the parent directory | `sessions/two-sum/2026-08-27.md` with `problem: lru-cache` |
| `reviewed_on` matches the filename | A renamed file with stale frontmatter |
| `problem` resolves to a real note | A session for a deleted problem |
| The note agrees with its earliest session | `solved_on` or `felt` drifted after a hand edit |

The last check is the cost of keeping `solved_on` and `felt` in the note. The
duplication buys a note that reads standalone, and lint is what stops it rotting.
It is skipped when a note has no session, since there is nothing to disagree
with.

## CLI surface

| Command | Behaviour | Calls an LLM | MVP |
|---|---|---|---|
| `notes add [file]` | Extract, render, show diff, prompt accept/reject. On accept: write to `problems/`, write session 1, delete the draft, regenerate index, commit | yes | yes |
| `notes session <stem>` | Record a practice session through `$EDITOR`, regenerate index, commit | no | yes |
| `notes session <stem> --defer [days]` | Push the due date without an editor | no | yes |
| `notes session <stem> --retire` | Stop scheduling the problem | no | yes |
| `notes index` | Regenerate `README.md`. Idempotent | no | yes |
| `notes review [--all]` | List problems that are due and coming up | no | yes |
| `notes lint` | Validate notes and sessions, exit non-zero on failure | no | yes |
| `notes add --edit` | Open the proposal in `$EDITOR` before accepting | yes | later |

Two loops, one command each. `notes add` captures a problem you just solved;
`notes session` records that you came back to it.

Every command takes `--notes-dir`, and no command needs it (FR-45). The notes
root is worked out from where the code itself lives, so `notes review` resolves
to the same directory whether it is typed in the project root, in `/tmp`, or in
your home directory. Nothing is read from the environment: a location that an
exported variable can change is a location a stale shell can redirect a commit
to.

With no `[file]` argument, `notes add` takes the alphabetically first draft in
`inbox/`. An empty `inbox/` exits 0 with a message. One draft per run: a second
draft needs a second invocation.

## The `notes add` pipeline

```mermaid
flowchart TD
    A[Read draft from inbox/] --> A2[Split personal frontmatter from body]
    A2 --> A3{Filename exists<br/>in problems/?}
    A3 -->|yes| A4[Refuse, name the file, keep the draft]
    A3 -->|no| B[Glob problems/ for existing filenames]
    B --> C[Load tags.yml vocabulary]
    C --> D[Build prompt: body + vocab + filenames]
    D --> E[Backend.extract -> Pydantic model]
    E --> F{Valid?}
    F -->|no| G[Feed error back, retry, max 3 attempts]
    G --> E
    F -->|yes| H[Merge personal fields from FR-40 and FR-41]
    H --> I[Render via Jinja2 template]
    I --> J[Write to .proposals/]
    J --> K[Show diff, prompt user]
    K -->|reject| L[Delete proposal, keep draft]
    K -->|accept| M[Move to problems/, write session 1, delete draft, run index]
    M --> N[Stage those paths, commit]
```

Step F is where the guardrails live. Vocabulary violations, nonexistent
`related` entries, and unknown paths in `inferred` are all Pydantic validation
errors, so the retry loop handles them the same way.

Step H is the other half of the personal-field guarantee. It runs after
extraction, on data the model never saw.

## Backends

| ID | Requirement | MVP |
|---|---|---|
| FR-35 | A `Backend` protocol with one method: `extract(text, schema, context) -> model` | yes |
| FR-36 | `InstructorBackend` using `instructor.from_provider(...)`, model from `taxonomy/model.yml` | yes |
| FR-37 | `FakeBackend` returning canned models, used by the test suite | yes |
| FR-44 | A `model` that is not a `provider/model` string exits non-zero naming `taxonomy/model.yml`, and a provider whose key variable is unset exits non-zero naming that variable. Both refuse before the draft is read | yes |
| FR-38 | `CliAgentBackend` shelling out to `claude -p` or `codex exec` | later |

### Provider configuration

The model is the `model` key in `taxonomy/model.yml`, an `instructor.from_provider`
string: `provider/model`. An absent file, or an absent key, falls back to
`google/gemini-2.5-flash`.

```yaml
# notes/taxonomy/model.yml
model: google/gemini-2.5-flash
```

The model is a setting, so it lives with the settings. The key is a secret, so
it lives only in the environment (NFR-25). That split is the whole rule.

| Provider | `model` | Key variable |
|---|---|---|
| Google AI Studio | `google/gemini-2.5-flash` | `GEMINI_API_KEY` |
| Groq | `groq/llama-3.3-70b-versatile` | `GROQ_API_KEY` |
| OpenAI | `openai/gpt-4o-mini` | `OPENAI_API_KEY` |

The first two have free tiers, which is what NFR-16 is about. Adding a provider
is a row here, a line in `model.yml`, and one exported key, never a code change
(NFR-17).

Note that `instructor` does not ship the provider SDKs. `google/...` needs
`google-genai` and `groq/...` needs `groq`, so a provider outside the installed
set is a dependency add as well.

### Library choice

| Decision | Rationale |
|---|---|
| Use `instructor` | Structured output lands directly in the Pydantic schema, and provider selection is one string, which is what makes NFR-17 cheap |
| Not `litellm` | A PyPI supply-chain compromise in March 2026 (1.82.7, 1.82.8) injected credential-stealing code. This repo holds API keys |
| Fall back to `any-llm` | Only if `instructor.from_provider` turns out not to support a provider that is needed |

## Out of scope

Explicitly not requirements, so nobody adds them by reflex:

- Fetching problem metadata from leetcode.com
- Running or testing solution code
- Editing notes through the CLI (use an editor; `notes lint` catches mistakes).
  Sessions are the exception: `notes session` writes a new file, never an
  existing one
- An interactive `notes review` offering practice, defer, and retire per row. It
  couples a read-only command to writing and is the hardest thing here to test.
  Revisit in Phase 9 if the two-command flow annoys
- `git push`, `git pull`, and any awareness of a remote at all. Recording a note
  is automatic; publishing one, fetching one, and fixing a failed merge are
  yours ([If you want a remote](#if-you-want-a-remote))
- Branching, tagging, amending, or any history rewriting in the notes root
- Committing a hand edit to an existing note, and deleting a note. Both are
  wanted later; neither is specified yet, and FR-49 leaves room for both
- Concurrent or parallel `notes add` runs
- Processing more than one draft per `notes add` run
