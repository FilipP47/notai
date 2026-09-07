# Changelog

All notable changes to this project are recorded here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Everything lands under `Unreleased` first. On release it is renamed to the
version number with a date, and a fresh empty `Unreleased` is added above it.
See [CONTRIBUTING.md](CONTRIBUTING.md#releasing) for the exact steps.

## [Unreleased]

### Added

- A note is ten frontmatter fields and three body sections, validated whenever
  it is read or written.
- Tags are validated against `taxonomy/tags.yml`. Adding a tag is an edit to
  that file, never a code change.
- Review intervals and the default defer length are configurable in
  `taxonomy/review.yml`.
- A draft may open with a `felt`, `time`, and `solved` header. Those three are
  read by the tool itself and are never shown to the model.
- A `## hard` section in a draft is copied into the note word for word.
- A section the model inferred rather than read is marked in the note with an
  `(inferred)` suffix on its heading.
- `notes index` regenerates the notes README from the notes and sessions on
  disk: problems by tag, by difficulty, what is missing a field, and totals.
  It never reads the clock, so re-running it changes nothing on its own.
- `notes review` lists what is due and what is coming up in the next 7 days,
  most overdue first, 10 rows at a time. `--all` shows the rest.
- A session records one attempt at one problem on one day: `practice` with a
  felt rating, `defer` to push the date, or `retire` to stop scheduling it.
  Re-solving a retired problem puts it back on the list.
- The notes root is worked out rather than configured: it is the `notes/`
  directory beside the code, so every command resolves to the same place from
  any working directory. `--notes-dir` overrides it for a one-off.
- `notes session <stem>` opens your editor on a pre-filled session, then saves
  it and commits. Leaving the buffer empty or unchanged records nothing.
- `notes session <stem> --defer [days]` and `--retire` record a session with no
  editor at all. Deferring costs one line of typing.
- The notes root becomes a git repository the first time the tool writes to it,
  on branch `main`, and every session is committed as it lands. Only the files
  a run actually wrote are staged, so a half-finished edit of your own is never
  swept into an unrelated commit.
- A session that fails validation is not saved, and the error names the file
  holding what you typed.
- `notes lint` checks every note and session: the schema, the tag vocabulary,
  `related` entries that point at nothing, sessions whose problem has no note,
  and notes that have drifted from their earliest practice session. It reports
  everything it finds, not just the first thing, and exits non-zero.
- The model is chosen in `taxonomy/model.yml`, a `provider/model` string,
  defaulting to `google/gemini-2.5-flash` when the file is absent. Its
  provider's API key is the one thing read from the environment, and a missing
  key is reported by name before the draft is read.
- A proposal that fails validation is sent back to the model with the error,
  up to three attempts, then the run stops without writing anything.
- `notes lint` also reports any non-ASCII character in a note or the index,
  with the file, line, column, and the codepoint, so the report itself stays
  readable in a plain terminal.
- `notes add` turns one draft into a note: it reads the draft, asks the model
  for the fields the model is allowed to fill, shows you the result, and on
  your yes writes the note, deletes the draft, regenerates the index, and
  commits the lot as `add: <stem>`. With no argument it takes the
  alphabetically first draft in `inbox/`; an empty `inbox/` says so and exits 0.
- The personal fields of an accepted note - `felt`, `solved_on`,
  `time_spent_min`, and What was hard - are copied from the draft after the
  model has answered, so nothing the model returns can reach them.
- An accepted `notes add` also writes session 1, dated from the draft's
  `solved`, when the draft header carried both `solved` and `felt`. A header
  missing either still produces a note, just an unscheduled one.
- A draft whose filename already has a note in `problems/` is refused before
  the model is called, naming the existing note.
- Nothing removes a draft except a note landing in `problems/`. A rejected
  proposal, a provider error, and three failed attempts all leave `inbox/`
  exactly as it was.
