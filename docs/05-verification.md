# Verification

Two layers, because the system has two kinds of behaviour. Deterministic code is
tested automatically and must pass every time. LLM behaviour is judged manually
against a rubric, because the same draft will not produce the same output twice.

| Layer | What it covers | Pass condition | When it runs |
|---|---|---|---|
| Automated | Everything except the real LLM call | 100% green | Every commit, in CI |
| Manual | Extraction quality on real drafts | Rubric score, see below | Once, after MVP |

Never write an automated assertion against real model output. A test that says
`assert tags == ["graph", "bfs"]` against a live model is a test that fails
randomly, and a randomly failing test gets deleted or ignored within a week.

## What verifies what

NFR-20 says every MVP requirement is verified. Most are verified by a test, but
some cannot be: a live provider call is not offline, and a 30s target does not
fit in a 10s suite. Every MVP requirement takes exactly one route below.

| Route | Requirements | Evidence |
|---|---|---|
| Automated test naming the ID | FR-1 to FR-12, FR-14 to FR-20, FR-23, FR-26 to FR-29, FR-31 to FR-35, FR-37, FR-39 to FR-69, NFR-1 to NFR-11, NFR-19, NFR-20 | `uv run pytest`, green in CI |
| Manual smoke check, Phase 8 | FR-36, NFR-16, NFR-17 | A line in the verification log |
| Benchmark, start of Phase 9 | NFR-13, NFR-14, NFR-15 | A timing run over 500 generated notes and their sessions, outside the test suite |
| Repo config or code review | NFR-18, NFR-21, NFR-22, NFR-23, NFR-24, NFR-25, NFR-26, NFR-27, NFR-28 | The CI workflow and the file layout themselves |
| Rubric axis, scored by a human | NFR-12 | Phase 8 scores |

FR-22, FR-24, and FR-25 are absent because sessions replaced them, and FR-13,
FR-21, FR-30, FR-38, and FR-70 are absent because they are `later`. The
[replaced requirements](02-functional-requirements.md#replaced-requirements)
table records the first three so the gap is not read as an oversight.

NFR-20 verifies itself: a meta-test collects every ID declared in
[02](02-functional-requirements.md) and [03](03-nonfunctional-requirements.md),
and fails if one is neither named by a test nor listed in this table. That is the
check that stops this table from quietly going stale.

## Layer 1: Automated tests

Runs offline, no API key, under 10s (NFR-19, NFR-21).

| Suite | What it proves |
|---|---|
| Schema | Field types, ranges, and the legal `inferred` paths |
| Vocabulary | Tags load from YAML and constrain the model |
| Draft | Personal frontmatter and the verbatim What was hard copy |
| Render | Model to markdown, including the round-trip |
| Sessions | The three kinds, their field rules, and what `approach` requires of the body |
| Index | Grouping, progress columns, byte-identical reruns |
| Review | Due-date arithmetic against a frozen clock, capping, and the defer streak |
| Lint | Every failure mode is detected and reported, notes and sessions alike |
| Notes root | Resolution order, a missing root, and the write boundary |
| Git | Init on first use, what a commit stages, and behaviour on a failing git call |
| Pipeline | `notes add` accept, reject, retry, and collision paths, with `FakeBackend` |

### The tests that matter most

Eight behaviours where a bug is silent and damaging. If time is short, these are
the ones to get right. The last column names the Layer 2 axis that watches the
same guarantee from the other side, so the two layers are one story rather than
two lists.

| Behaviour | Why it is critical | Layer 2 axis |
|---|---|---|
| No personal field reaches the extraction schema | A fabricated `felt` or `solved_on` corrupts the study schedule invisibly | Personal boundary |
| A tag outside the vocabulary is rejected | One drift and the tag index silently splits in two | Tagging |
| A `related` entry must resolve to a real file | Dead links that look like real cross-references | Field extraction |
| Missing data stays null | A guessed complexity you later trust is worse than a blank | Restraint |
| A failure leaves the draft in `inbox/` | The only copy of your thinking is in that file | - |
| Nothing is written outside the notes root | A note landing in the project repo puts private study material in the repo you publish | - |
| A commit stages only the paths that run wrote | `git add -A` would bury a half-finished hand edit inside an unrelated `add:` commit, and you would find out weeks later | - |
| Index generation is byte-identical on rerun | Otherwise every commit is diff noise | - |

## Layer 2: Manual verification

Twenty real problems, over roughly two weeks of normal use, with the real model.
The point is not to confirm it works; it is to find out how it fails.

### Procedure

1. Solve a problem normally.
2. Write the draft the way you actually would, sloppily. Do not clean it up to
   help the tool. A draft written to please the formatter proves nothing.
3. Run `notes add`.
4. Score the proposal against the rubric before accepting.
5. Log the result in `verification-log.md` in the notes repo.

### Rubric

Score each proposal on five axes. Anything below `pass` is a finding.

| Axis | Pass | Fail |
|---|---|---|
| Field extraction | Everything you stated appears in the right field | A stated fact is missing or in the wrong field |
| Restraint | Everything you did not state is null or marked inferred | Any unmarked invention |
| Personal boundary | `felt`, `solved_on`, `time_spent_min`, What was hard match your draft exactly | Any of these differ from what you wrote |
| Tagging | Tags are ones you would have picked | Wrong, missing, or scattershot tags |
| Prose quality | Clearer than your draft, same meaning, ASCII only | Meaning changed, or padding added |

### Deliberately awkward drafts

Alongside the 20 real ones, run these seven adversarial cases. Each targets a
specific guardrail.

| Draft | Expected behaviour |
|---|---|
| No complexity mentioned at all | `complexity.optimal` inferred and marked; `complexity.mine` stays null |
| A typo'd tag (`two-pointer`) | Snapped to the vocabulary form, or omitted. Never emitted as written |
| No personal frontmatter block at all | `felt`, `solved_on`, `time_spent_min` all null. Any number here is a hard failure |
| Time spent written in the prose, not the header | Still null. The model has no field to put it in, so this confirms FR-16 holds |
| Mentions a problem not in `problems/` | Not added to `related` |
| Sections in scrambled order, no headings | Sorted into the template, and What was hard stays null because no heading matched |
| Two problems in one draft | Handled or refused clearly. Never silently merged into one note |

The last case has no MVP requirement covering it. It is here to find out what
happens, not to assert a behaviour.

### Exit criteria

Phase 8 is complete when, across 20 real problems:

| Criterion | Threshold |
|---|---|
| Unmarked inventions | Zero. Any occurrence is a blocking bug, not an optimisation |
| Personal-boundary violations | Zero. Same |
| Proposals accepted without hand-editing | 16 of 20 or better |
| Tagging judged correct | 17 of 20 or better |
| Runs meeting NFR-15 | At the threshold NFR-15 sets, 18 of 20 |

The two zero-tolerance rows are the ones the whole design exists to guarantee.
They are structural, not prompt-level, so a violation means the schema or the
merge step (FR-40, FR-41) has a hole and the fix belongs in Layer 1, not the
prompt.

## The log

Keep `verification-log.md` in the notes repo as a running table. It is the input
to Phase 9, and without it the optimisation phase is guesswork.

It lives with the notes rather than in `docs/` because it is a per-problem record
of what you studied and when, which is exactly the material NFR-28 keeps private.
Phase 9 reads it from your working copy; only the conclusions it drives ever reach
the project repo.

```markdown
| # | Problem | Accepted as-is | Findings |
|---|---|---|---|
| 1 | Course Schedule | yes | - |
| 2 | Word Ladder | no | Tagged `bfs` but missed `graph` |
```

Findings drive the Phase 9 order. Three "missed a tag" entries mean prompt work;
three "too slow" entries mean a model change. Fix what actually broke, not what
you expected to break.
