# Working in this repo

`main` only ever receives merges from a release branch. All work happens on
`release/vX.Y.Z`, and every merge into `main` is tagged. The rule is enforced by
hand until the GitHub remote exists, then by
[branch protection](#protecting-main).

**This applies to the project repo only.** The notes repo at `notes/` has no
release process and no branches: commit to `main` and push whenever you have
written notes. It carries no code, so there is nothing to version and nothing to
break.

## The loop

```mermaid
gitGraph
    commit id: "v0.1.0"
    branch release/v0.2.0
    commit id: "add: schema"
    commit id: "test: due dates"
    branch fix/tag-drift
    commit id: "fix: tag drift"
    checkout release/v0.2.0
    merge fix/tag-drift
    commit id: "docs: changelog 0.2.0"
    checkout main
    merge release/v0.2.0 tag: "v0.2.0"
```

1. Branch `release/vX.Y.Z` from `main`.
2. Commit to it directly for small work, or branch off it for anything larger.
3. Update `CHANGELOG.md` under `Unreleased` as you go.
4. When the version is done, [release it](#releasing).

## Branches

| Branch | Purpose | Branches from | Merges into |
|---|---|---|---|
| `main` | Released code only | - | - |
| `release/vX.Y.Z` | All work for one version | `main` | `main`, tagged |
| `add/<slug>`, `fix/<slug>`, etc. | One larger change, optional | the release branch | the release branch |

Commit straight to the release branch when the change is small and you are
confident. Branch off it when the change is big enough that you might want to
abandon it, or when you want a PR to review it against.

## Choosing the version number

Decide the number when you open the release branch. Rename the branch if the
scope changes; that is cheap and nobody else is depending on it.

| Bump | When |
|---|---|
| Patch, `0.1.1` | Bug fixes only. Nothing new, nothing removed |
| Minor, `0.2.0` | New functionality, or a note-format change before 1.0 |
| Major, `1.0.0` | A breaking change after the format is declared stable |

Pre-1.0 the note format may change in a minor bump. Ship a migration script when
it does.

## Commits

One line, lowercase, `type: what changed`. Imperative mood, no trailing period.

```
add: felt rating field to the note schema
fix: due date off by one when felt is null
change: tag vocabulary loads from yaml instead of a constant
docs: describe the manual verification rubric
test: cover the personal-field guard
chore: pin instructor to 1.11.3
```

| Type | Use for | Changelog section |
|---|---|---|
| `add` | New functionality | Added |
| `fix` | A bug fix | Fixed |
| `change` | Different behaviour in something that already existed | Changed |
| `remove` | Deleted functionality | Removed |
| `docs` | Documentation only | Never |
| `test` | Tests only | Never |
| `chore` | Deps, config, tooling | Never |

That is the whole list. Do not add types.

Add a body only when the reason is not obvious from the subject. The subject says
what changed; the body says why.

```
fix: leave the draft in inbox when extraction fails

The draft was deleted before the note was written, so an API timeout
destroyed the only copy of the note. Violates NFR-5.
```

Reference a requirement ID (`FR-12`, `NFR-8`) whenever a commit implements or
fixes one. It makes `git log --grep=NFR-8` a useful history.

## Changelog

`CHANGELOG.md` records changes to the code the tool ships. Every commit that
changes behaviour updates it under `Unreleased`, in the same commit. Doing it at
release time means reconstructing weeks of work from `git log`, badly.

**Docs are not a change to the tool.** Editing a requirement is not implementing
it, so the entry is written when the code lands, not when the spec does.

| Change | Changelog entry |
|---|---|
| New command, flag, or note field | yes |
| Different behaviour in something that already existed | yes |
| A bug fix the author would notice | yes |
| Anything under `docs/`, or `README.md`, `CONTRIBUTING.md`, `CLAUDE.md` | no |
| Tests, deps, CI, tooling | no |

Write entries for the person using the tool, not the person who wrote the code.

| Instead of | Write |
|---|---|
| `add: TagEnum built via functional API` | Tags are validated against `taxonomy/tags.yml` |
| `fix: null guard in index.py:88` | Notes without a `felt` rating no longer appear in Due for review |

Omit sections that have no entries. An empty `### Fixed` is noise.

## Releasing

On the release branch, then merged to `main`:

```bash
# 1. Everything green
uv run pytest
uv run notes lint

# 2. Promote Unreleased in CHANGELOG.md, then commit
#    "## [Unreleased]"  ->  "## [0.2.0] - 2026-08-08"
#    and add a fresh empty "## [Unreleased]" above it
git commit -am "docs: release 0.2.0"

# 3. Merge to main with a merge commit, keeping the branch history
git checkout main
git merge --no-ff release/v0.2.0

# 4. Tag the merge
git tag -a v0.2.0 -m "v0.2.0"
git push origin main --follow-tags

# 5. Open the next release branch
git checkout -b release/v0.3.0
```

Tags carry the `v` prefix (`v0.2.0`); changelog headings and directory names do
not (`## [0.2.0]`). Use `--no-ff` so each release is one identifiable merge
commit in `main`.

## Protecting main

Once the GitHub remote exists, enable under Settings, Branches, add a rule for
`main`:

| Setting | Value |
|---|---|
| Require a pull request before merging | on |
| Require status checks to pass | on, select `lint` |
| Require branches to be up to date | on |
| Allow force pushes | off |
| Allow deletions | off |

Approvals can stay at 0 while this is a solo repo. The value here is the status
check and the block on force pushes, not review.

## Before you push

```bash
uv run pytest        # all green
uv run notes lint    # exits 0
```

Both must pass before a merge to `main`. From
[Phase 5](docs/04-build-plan.md#phase-5-lint) onward, when
`.github/workflows/lint.yml` exists, CI runs `notes lint` on every PR and the
check is enforced rather than remembered.
