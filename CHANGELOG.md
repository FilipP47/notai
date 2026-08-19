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
