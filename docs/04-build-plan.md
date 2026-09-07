# Build plan

Ten phases, strictly ordered. Phases 0 to 5 need no API key, so most of the
system is provably working before the LLM is introduced at all.

Every phase follows the same TDD cycle. Write the failing test, watch it fail,
write the smallest code that passes, refactor. The test names the requirement ID
it covers, so coverage is greppable.

Requirements that no offline test can reach are routed elsewhere by the
[verification routing table](05-verification.md#what-verifies-what). If an ID is
not in a phase below, it is in that table.

## Phase order and the MVP line

```mermaid
flowchart TD
    P0[Phase 0: Scaffolding] --> P1[Phase 1: Schema + vocabulary]
    P1 --> P2[Phase 2: Render + parse]
    P2 --> P3[Phase 3: Sessions + index + review]
    P3 --> P4[Phase 4: Git + notes session]
    P4 --> P5[Phase 5: Lint]
    P5 --> P6[Phase 6: Backend protocol]
    P6 --> P7[Phase 7: notes add]
    P7 --> MVP{{MVP complete}}
    MVP --> P8[Phase 8: Manual verification]
    P8 --> P9[Phase 9: Optimise]
    P9 -.->|regressions| P8
```

Phases 0 to 7 are the MVP. Do not start Phase 9 before Phase 8 produces evidence
of what actually needs fixing.

Sessions and git both come before the backend because neither has anything to do
with the model. That ordering means the whole review loop is working and tested
while the LLM is still a `FakeBackend`.

## Phase 0: Scaffolding

Two repos, then enough Python for the first test to run.

### The project repo

| Task | Detail |
|---|---|
| Directory skeleton | `tools/src/notes/`, `tools/src/notes/templates/`, `tools/src/notes/prompts/`, `tools/tests/`, `docs/` |
| `tools/pyproject.toml` | Deps: `pydantic`, `pyyaml`, `jinja2`, `typer`, `python-frontmatter`, `instructor`. Dev: `pytest`, `time-machine` |
| `.gitignore` | `.env`, `__pycache__/`, `*.pyc`, `.venv/`, `notes/` (NFR-26, NFR-28) |
| `uv sync` | Confirm the lockfile is committed (NFR-27) |
| One smoke test | `test_imports.py` asserting `import notes` works |

### The notes repo

There is no account to create and no remote to configure. The tool runs `git
init` itself on first use (FR-48), so all Phase 0 needs is the directories, which
Phase 1 wants for `taxonomy/tags.yml`:

```bash
mkdir -p notes/inbox notes/problems notes/sessions notes/taxonomy
```

Leave it un-initialised if you want to watch FR-48 do the `git init`. Either way
`notes/` is gitignored by the project repo, so the two histories never touch.

| Task | Detail |
|---|---|
| Directory skeleton | `inbox/`, `problems/`, `sessions/`, `taxonomy/` under the notes root |
| Git setup | None by hand. `git init` and the `.gitignore` are FR-48's job, built and tested in Phase 4 |
| Remote | None. Add one later if you want off-machine backup; nothing in the tool needs it |

`time-machine` is a dev dependency because Phase 3 cannot test due dates without
freezing the clock.

**Done when:** `uv run pytest` runs and passes one trivial test, and `git status`
in the project repo is clean with `notes/` present on disk.

## Phase 1: Schema and vocabulary

The data model. No I/O beyond reading YAML.

Two models, not one. `Note` is the full note as rendered. `Extraction` is the
subset the backend is asked to fill, and it has no personal field in it at all
(FR-16). That omission is the whole of NFR-8.

Files: `schema.py`, `vocab.py`, and `taxonomy/tags.yml` plus `taxonomy/review.yml`
in the notes repo. The vocabulary is yours to curate, so it lives with the notes,
not with the code.

Write these tests first:

| Test | Covers |
|---|---|
| A minimal note with only `title` and `tags` validates | FR-4 |
| The schema declares exactly the ten frontmatter fields | FR-3 |
| The model has no `slug` field | FR-2 |
| `difficulty: "extreme"` is rejected | FR-5 |
| `felt: 0` and `felt: 6` are rejected, 1 to 5 accepted | FR-6 |
| `complexity.mine` and `complexity.optimal` each carry `time` and `space` | FR-7 |
| A tag absent from `tags.yml` is rejected | FR-11 |
| Adding a tag to `tags.yml` makes it valid without a code change | FR-9, FR-10 |
| `Extraction` has no `felt`, `solved_on`, `time_spent_min`, or What was hard | FR-16, NFR-8 |
| `inferred: [solved_on]` is rejected | FR-15, NFR-8 |
| `inferred: [complexity.optimal]` and `inferred: [tags]` are accepted | FR-15, FR-17 |
| `inferred: [title]` is rejected, being an authored path | FR-15 |
| `inferred` naming an unknown field path is rejected | FR-15 |

Seed `tags.yml` with roughly 40 tags across arrays, strings, hashing, two
pointers, sliding window, binary search, stacks, linked lists, trees, graphs,
heaps, backtracking, greedy, DP, bit manipulation, and math.

`review.yml` carries the five felt intervals and a `defer_days` default of 7
(FR-23).

**Done when:** the personal-field guard (NFR-8) is a fact about `Extraction`'s
field list, proven by a failing-then-passing test.

## Phase 2: Render and parse

Model to markdown and back, plus reading the draft. All pure functions, no
filesystem.

Files: `render.py`, `parse.py`, `draft.py`,
`tools/src/notes/templates/problem.md.j2`

The template is code, not content: it has to agree with `schema.py` for the FR-39
round-trip to hold, so it ships with the tool rather than sitting in the notes
repo where it could drift out of sync.

| Test | Covers |
|---|---|
| A full model renders with all sections present | FR-1, FR-8 |
| Null fields render as empty, not the string `None` | FR-20 |
| An inferred body section gets the ` (inferred)` heading suffix | FR-18 |
| A non-inferred section gets no suffix | FR-18 |
| Every path in `inferred` has a marker in the rendered file, and no marker lacks a path | NFR-9 |
| Rendered output contains no non-ASCII bytes | NFR-11 |
| Render then re-parse yields an equal model | FR-39 |
| Parsing strips ` (inferred)` and rebuilds the `inferred` list | FR-39, FR-18 |
| A draft header sets `felt`, `time_spent_min`, `solved_on` | FR-40 |
| A draft with no header leaves all three null | FR-40 |
| A `## hard` section is copied byte for byte into What was hard | FR-41 |
| A draft with no matching heading leaves What was hard null | FR-41 |

The round-trip test is the important one. It proves the template and the schema
agree, and it catches every future template edit that quietly drops a field.

Also hand-write two real notes as golden fixtures. They serve as example input
for Phase 3 and as the target format for the Phase 6 prompt.

## Phase 3: Sessions, index, and review

The session file, the generated index, and the due-date list. Still no editor and
no git: this phase reads sessions off disk and writes only `README.md`.

Three commands with two different relationships to time. `notes index` never
reads the clock, which is what makes NFR-2 achievable. `notes review` is the only
thing that does.

Files: `session.py`, `index.py`, `review.py`, `cli.py` (the `index` and `review`
commands)

`session.py` carries the `Session` model, its three kinds, and reading a session
tree off disk. Build it first - the index and the due-date list are both readers
of it.

| Test | Covers |
|---|---|
| `--notes-dir` beats the default, which is `notes/` beside the code | FR-45 |
| The default is the same from two different working directories | FR-45 |
| `$NOTES_DIR` in the environment is ignored | FR-45 |
| A missing notes root exits non-zero naming the resolved path | FR-46 |
| A notes root that is a file, not a directory, does the same | FR-46 |
| A practice session round-trips through the schema | FR-53, FR-54 |
| `felt: 0` and `felt: 6` are rejected | FR-54 |
| `felt` on a defer session is rejected | FR-54 |
| `defer_days` on a practice session is rejected | FR-54 |
| `problem` disagreeing with the parent directory is rejected | FR-55 |
| `reviewed_on` disagreeing with the filename is rejected | FR-55 |
| A later practice session with no `approach` is rejected | FR-69 |
| A first session carrying an `approach` is rejected | FR-69 |
| `approach: better` with no `## Solution` is rejected | FR-69 |
| `approach: same` with no `## Solution` is accepted | FR-69 |
| `notes index` writes `README.md` under the notes root | FR-26 |
| Output has the generated-file warning header | FR-27 |
| A note with three tags appears under all three | FR-28 |
| `README.md` contains no due dates and no Due for review section | FR-28, NFR-2 |
| A note missing `complexity.mine` appears in Needs attention naming that field | FR-29 |
| A note missing only `url` does not appear in Needs attention | FR-29 |
| The index counts practice sessions only, excluding defers | FR-64 |
| A retired problem is marked in the index | FR-64 |
| A note with no session shows `0x` and an empty trend | FR-64 |
| Tag sections are alphabetical | NFR-3 |
| Generating twice is byte-identical | NFR-2 |
| Index output is unchanged when the frozen clock moves a year forward | NFR-1, NFR-2, FR-64 |
| Due date comes from the latest session, not the note | FR-61 |
| A latest `practice` session with `felt: 5` on 2026-01-01 is due 2026-01-04 | FR-61, FR-23 |
| A latest `defer` session pushes the due date by `defer_days` | FR-61 |
| A latest `retire` session removes the problem from the due list | FR-61 |
| A practice session after a retire puts it back on the list | FR-61 |
| A problem with no session never appears | FR-61 |
| A problem due in 3 days appears under COMING UP, not DUE | FR-62 |
| Due list sorts most overdue first | FR-62, NFR-3 |
| 14 due problems print 10 rows and a count of 4 | FR-67 |
| `--all` prints all 14 | FR-67 |
| Three consecutive defers are marked; two are not | FR-68 |
| A practice session resets the defer streak | FR-68 |

Freeze the clock in every scheduling test in this phase. A due-date test that
depends on today's date passes in the morning and fails at midnight.

## Phase 4: Git and `notes session`

Writing to the notes root, and the command that does it most often. `git.py` is
the only new logic; the session command is wiring on top of Phase 3.

Files: `git.py`, `cli.py` (the `session` command and its flags)

`git.py` is one `subprocess.run` helper and four callers - `init`, `add`,
`commit`, and a state check for FR-51. Write it before the session command, since
the command is what calls it. Tests build a real repo under `tmp_path` and set
`user.email` and `user.name` in that repo's own config, so they never read the
machine's git config and still run offline.

| Test | Covers |
|---|---|
| A notes root that is not a repo gets a repo on branch `main` and a committed `.gitignore` holding `.proposals/` | FR-48 |
| The branch is `main` even when the machine's `init.defaultBranch` says otherwise | FR-48 |
| A rebase in progress exits non-zero before anything is written | FR-51 |
| A failing `git commit` exits non-zero and leaves the written file on disk | FR-52, NFR-4 |
| An unrelated dirty note in `problems/` is still dirty after a session run | FR-49 |
| A session commit stages the session file and `README.md` only | FR-49 |
| The commit message is `session: <stem> <date>` | FR-65 |
| A session run regenerates the index | FR-57 |
| An unknown stem is refused with no editor invocation | FR-59 |
| A second session on the same date is refused, naming the path | FR-58 |
| An empty or unchanged editor buffer writes nothing and exits 0 | FR-57 |
| Invalid frontmatter writes no session and names a temp path holding the text | FR-60, NFR-4 |
| `--defer` opens no editor and writes a defer session | FR-66 |
| `--defer 30` writes `defer_days: 30` | FR-66 |
| `--defer` and `--retire` together exit non-zero | FR-66 |

Stub `$EDITOR` with a script that writes a fixed buffer. The tests never launch a
real editor.

**Done when:** `notes session two-sum --defer` moves a due date and leaves one
commit behind, with no API key anywhere in sight.

## Phase 5: Lint

Validation across the whole repo. This is the CI gate.

Files: `cli.py` (the `lint` command), `.github/workflows/lint.yml`

| Test | Covers |
|---|---|
| A clean repo exits 0 | FR-34 |
| A schema-invalid note exits non-zero and names the file | FR-31, FR-34 |
| An em dash in a note is reported as `U+2014`, with file, line, column | FR-32 |
| Lint output is itself pure ASCII | FR-32, NFR-11 |
| A curly quote is reported | FR-32 |
| A `related:` entry with no matching file is reported | FR-33 |
| Three broken files produce three reports, not one | FR-34 |
| A session whose `problem` has no note is reported | FR-63 |
| A note disagreeing with its earliest session is reported | FR-63 |
| A note with no session is not reported for disagreement | FR-63 |

The workflow also carries the checks that are not pytest: the 200-line module
limit (NFR-22) and the suite's 10s budget (NFR-21).

**Done when:** `uv run notes lint` is green on the repo and wired into
`.github/workflows/lint.yml`.

Everything except the LLM call now works and is tested. The requirements that
remain untested at this point are the ones the routing table assigns to Phase 8,
Phase 9, or CI config, and no others.

## Phase 6: Backend protocol

The LLM seam. Build the fake before the real one.

Files: `backend.py`, `extract.py`, `prompts/extract.md`

| Test | Covers |
|---|---|
| `FakeBackend` satisfies the `Backend` protocol | FR-35 |
| `FakeBackend` returns a canned model and the pipeline accepts it | FR-37, NFR-19 |
| A model with a bad tag triggers a retry, and the error text reaches the backend | FR-11, FR-12 |
| Retries stop after 3 attempts, raise a clear error, and write no proposal | FR-42 |
| The prompt contains every tag from `tags.yml` | FR-12 |
| The prompt contains the filenames currently in `problems/` | FR-19 |
| The prompt contains no personal frontmatter from the draft | FR-16 |
| The prompt instructs the model to leave fields null | NFR-10 |
| A `related:` entry not in that list is rejected | FR-19 |
| An absent `taxonomy/model.yml` falls back to the default model | FR-44 |
| A `model` that is not a `provider/model` string exits non-zero naming the file | FR-44 |
| A model with no matching key variable exits non-zero naming the variable | FR-44 |
| `NOTES_MODEL` in the environment is ignored | FR-44 |

The prompt is a file (NFR-24). It must carry:

| In the prompt | Why |
|---|---|
| The full tag vocabulary | FR-12 |
| The filenames in `problems/` | FR-19 |
| The two Phase 2 golden notes, as worked examples | The target format |
| ASCII only, no quotation marks for emphasis | NFR-11, NFR-12 |
| Leave it null rather than guess | NFR-10 |

`InstructorBackend` is written last and is thin: build the client, call it,
return the model. Verify that `instructor.from_provider` accepts each
`model` string in the
[provider table](02-functional-requirements.md#provider-configuration).

## Phase 7: `notes add`

The user-facing loop. Wiring only - every piece it calls already exists and is
tested.

Files: `cli.py` (the `add` command)

| Test | Covers |
|---|---|
| With no argument, the alphabetically first draft in `inbox/` is used | FR-14 |
| An empty `inbox/` exits 0 with a message | FR-14 |
| A draft whose filename already exists in `problems/` is refused, naming it, with no backend call | FR-43, NFR-6 |
| Personal fields in the accepted note come from the draft, not the backend | FR-40, FR-41, NFR-8 |
| Accept moves the proposal into `problems/` and deletes the draft | FR-14, NFR-4 |
| An accepted add writes both the note and session 1 | FR-56 |
| A draft header missing `felt` produces a note and no session | FR-56 |
| Session 1 has no `approach` and an empty body | FR-56, FR-69 |
| An accepted add commits the note, session 1, the draft deletion, and `README.md` in one commit | FR-49 |
| The commit message is `add: <filename stem>` | FR-50 |
| Reject deletes the proposal and leaves the draft | NFR-5 |
| A backend exception leaves the draft in place | NFR-5 |
| A validation failure after retries leaves the draft in place | NFR-5, FR-42 |
| Accept triggers an index regeneration | FR-14 |
| Writes go through a temp file and an atomic move | NFR-7 |
| A full accept run creates or modifies no file outside the notes root | FR-47 |
| Every ID declared in 02 and 03 is either named by a test or listed in the routing table | NFR-20 |

Test through `typer`'s `CliRunner` against a `tmp_path` repo with `FakeBackend`.
No network, no prompting.

The last row is the meta-test. It goes here because this is the first point at
which every MVP requirement exists, and it is what stops the routing table from
going stale as Phase 9 adds requirements.

**MVP is complete here.** Stop. Do not optimise.

## Phase 8: Manual verification

See [05-verification.md](05-verification.md). Twenty real problems, real LLM,
findings recorded. This is also where FR-36, NFR-16 and NFR-17 get their only
evidence, so the log has to note the provider and the request count.

Write [06-study-method.md](06-study-method.md) at the end of this phase, from
what the twenty problems actually taught you rather than from the design.

Nothing is optimised until this produces data.

## Phase 9: Optimise

Start with the benchmark: generate 500 notes and their sessions, time
`notes index` and `notes lint` (NFR-13, NFR-14), and read the Phase 8 log for the
`notes add` distribution (NFR-15). That is the only measurement of the three, and
it belongs here rather than in the 10s suite.

Then work the Phase 8 findings. Candidates, each with the trigger that justifies
doing it:

| Candidate | Trigger to actually do it |
|---|---|
| Prompt iteration | The model repeatedly mis-tags or over-infers |
| Tag alias map (FR-13) | The model reaches for tags that are not in the vocabulary |
| Re-solve update flow (FR-21) | FR-43 refusals become a routine annoyance |
| `--edit` before accept | Rejections are usually near-misses needing one fix |
| Cheaper or faster model | NFR-15's 18-of-20 threshold is missed |
| Richer index (FR-30) | The index is being read often enough to want felt ratings and a solved-per-week chart |
| Worsening-trend flag (FR-70) | The felt column shows regressions you keep missing |
| Interactive `notes review` | The two-command flow between review and session annoys |
| `CliAgentBackend` (FR-38) | Free tier rate limits actually bite |

Each optimisation gets a test first, same as everything else. The MVP test suite
is the regression net that makes this phase safe.
