# Non-functional requirements

How well the system must behave. Same ID scheme as the functional requirements,
same MVP column.

Data paths below (`inbox/`, `problems/`, `sessions/`, `README.md`) are relative
to the notes root, the separate git repo described in
[Where the notes live](02-functional-requirements.md#where-the-notes-live).

Three of these are hard constraints that hold from day one even in the POC:
[NFR-4](#data-safety) (never lose a draft), [NFR-8](#truthfulness) (never invent
a personal fact), and [NFR-11](#output-style) (ASCII only). Everything else may
be bad in the MVP and fixed during optimisation.

## Determinism

| ID | Requirement | MVP |
|---|---|---|
| NFR-1 | Every command except `notes add` is deterministic and offline. `notes review` is the one command that reads the clock, and the current date is an input to it | yes |
| NFR-2 | `notes index` run twice on unchanged input produces a byte-identical file | yes |
| NFR-3 | Ordering in generated output is stable: tags alphabetical, problems by due date then filename | yes |

Determinism is what makes the index safe to commit. A generator that reorders
its output on every run turns every commit into noise. This is also why Due for
review is not in `README.md` (FR-28): a date-driven section would rewrite the
file at midnight and defeat NFR-2 outright.

## Data safety

| ID | Requirement | MVP |
|---|---|---|
| NFR-4 | A draft in `inbox/` is deleted only after its note is written to `problems/` | yes |
| NFR-5 | Any failure (LLM error, validation failure, user reject) leaves the draft untouched | yes |
| NFR-6 | No file in `problems/` is overwritten without showing a diff first | yes |
| NFR-7 | Generated output is written to a temp file and moved into place, never truncated in place | yes |

In the MVP nothing reaches an overwrite: FR-43 refuses a colliding filename
before the LLM is called. NFR-6 becomes load-bearing when FR-21 lands the
re-solve update flow.

The commit each accepted note gets
([FR-49](02-functional-requirements.md#version-control)) is a second copy of the
same guarantee, but it never substitutes for one of these: git runs after the
note is on disk, so an ordering bug here loses data whether or not the commit
later succeeds.

NFR-4 covers editor text too. A session that fails validation is not written, but
what you typed is kept at a temp path the error names
([FR-60](02-functional-requirements.md#recording-a-session)). Sessions are
otherwise append-only, so nothing under `sessions/` is ever rewritten.

## Truthfulness

| ID | Requirement | MVP |
|---|---|---|
| NFR-8 | No personal field may ever hold an LLM-derived value. Enforced structurally by FR-16: the schema the backend fills has no personal field in it | yes |
| NFR-9 | Any inferred value is distinguishable from an authored one by reading the file alone: every path in `inferred` resolves to a rendered marker, and every marker resolves back to a path | yes |
| NFR-10 | The prompt instructs the model to leave fields null rather than guess | yes |

NFR-8 is the requirement the whole design bends around. A study note that
silently contains the model's reasoning instead of yours is worse than no note,
because months later you cannot tell them apart and you will trust the wrong one.

The guarantee has to be structural rather than instructional. A validator sees
only finished values, and a fabricated `felt: 3` is byte-identical to one you
wrote, so no check downstream of the model can separate them. Removing the four
personal fields from the extraction schema is what makes the claim true: the
model is never asked, so it can never answer. FR-40 and FR-41 fill them from the
draft by deterministic code instead.

## Output style

| ID | Requirement | MVP |
|---|---|---|
| NFR-11 | All generated text is ASCII only. No em dashes, en dashes, curly quotes, arrows, ellipsis characters, or degree signs | yes |
| NFR-12 | Generated prose avoids quotation marks for emphasis; backticks for code identifiers | yes |

NFR-11 is requested in the system prompt and enforced by `notes lint` (FR-32).
The prompt asks; the lint guarantees. A prompt instruction alone is not a
control.

NFR-12 has no such enforcement, because emphasis is a judgement. It is a prompt
instruction scored by the Phase 8 rubric, not by a test.

## Performance

| ID | Requirement | Target | MVP |
|---|---|---|---|
| NFR-13 | `notes index` over 500 notes and their sessions | under 2s | yes |
| NFR-14 | `notes lint` over 500 notes and their sessions | under 2s | yes |
| NFR-15 | `notes add` end to end, one problem | under 30s in at least 18 of 20 runs | yes |

Deliberately loose. These are "not annoying" thresholds, not engineering goals.

NFR-15 is a percentile, not an absolute. A single slow run is the model having a
bad day, not a defect; a pattern of them is a reason to change models. All three
are measured by the benchmark at the start of Phase 9, never inside the 10s test
suite.

## Cost and portability

| ID | Requirement | MVP |
|---|---|---|
| NFR-16 | Usable at zero cost: 20 notes per day stays inside the Google AI Studio and Groq free tiers | yes |
| NFR-17 | Provider is swappable by editing `taxonomy/model.yml`, with no code change | yes |
| NFR-18 | Runs on Linux with Python 3.11+, installed via `uv sync` | yes |

## Testability

| ID | Requirement | MVP |
|---|---|---|
| NFR-19 | The automated test suite makes zero network calls and needs no API key | yes |
| NFR-20 | Every FR and NFR marked `yes` is verified by exactly one route in the [verification routing table](05-verification.md#what-verifies-what). Behavioural requirements route to an automated test naming their ID | yes |
| NFR-21 | Full suite runs in under 10s | yes |

NFR-19 is what makes TDD possible here. All LLM behaviour goes through the
`Backend` protocol, so `FakeBackend` covers the entire pipeline offline. The real
model is exercised only by the manual tests in
[05-verification.md](05-verification.md).

NFR-20 used to demand a test for every requirement, which some requirements
cannot have: a live provider call is not offline, and a 30s target does not fit
in a 10s suite. The routing table is where each one is assigned a verification
method, so nothing is silently unverified.

## Maintainability

| ID | Requirement | MVP |
|---|---|---|
| NFR-22 | One module, one purpose. No module over 200 lines, checked in CI | yes |
| NFR-23 | The note schema is defined once, in `schema.py`, and is the only source of truth for the format | yes |
| NFR-24 | Prompts live in their own files under `tools/src/notes/prompts/`, not inline in Python | yes |

NFR-24 matters more than it looks: the optimisation phase is mostly prompt
iteration, and prompts buried in string literals are painful to diff and review.

## Security

| ID | Requirement | MVP |
|---|---|---|
| NFR-25 | API keys are read from environment variables only, never from a committed file. The variable per provider is listed in [FR-44](02-functional-requirements.md#provider-configuration) | yes |
| NFR-26 | The project repo gitignores `.env`, `__pycache__/`, `*.pyc`, `.venv/`, and `/notes/`. The notes repo gitignores `.proposals/`, written by FR-48 | yes |
| NFR-27 | Pinned dependency versions with a committed lockfile | yes |
| NFR-28 | No draft, note, session, proposal, or index is ever tracked by the project repo. A clean `git status` in the project repo is empty however many notes exist | yes |

The leading slash on `/notes/` is load-bearing. An unanchored `notes/` matches
a directory of that name at any depth, which includes the Python package at
`tools/src/notes/`: git hides the package, and a build backend that selects
files by asking git then ships an empty wheel.

A lockfile is cheap insurance against a compromised release of a dependency that
sits directly in the path of an API key. The
[library choice](02-functional-requirements.md#library-choice) has the worked
example that motivated it.

NFR-28 is the point of the two-repo split. The notes are private study material
and the CLI is not, so the boundary has to be a fact about what each repo tracks
rather than a habit of not running `git add`. Two `.gitignore` files, one in each
repo, and FR-47 stopping the CLI from writing outside the notes root.

That boundary is what makes automatic commits safe. The tool commits constantly,
but only ever inside the notes root and only ever paths it just wrote (FR-49), so
no amount of committing can move a note into the repo you publish.

## Deliberately not required

| Not required | Rationale |
|---|---|
| Windows or macOS support | Single Linux user. Avoid path-handling complexity |
| Concurrency or locking | One person running one command at a time |
| Streaming LLM output | A 30s wait with a spinner is fine |
| Caching LLM responses | Each draft is formatted once, ever |
| Structured logging or telemetry | `--verbose` printing to stderr is enough |
| Backwards compatibility of the note format | Pre-1.0, single user. A migration script beats a compatibility layer |
