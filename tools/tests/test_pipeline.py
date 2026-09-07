"""notes add: the capture loop, end to end against FakeBackend.

Every test here runs offline (NFR-19). The backend is replaced at the seam
notes add builds it from, so no test needs a key and none makes a request.
"""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from notes.backend import FakeBackend
from notes.cli import app
from notes.git import git
from notes.parse import load_note, note_model_for
from notes.session import load_session

runner = CliRunner()

# What the model is asked for, and nothing else. There is no felt, no
# solved_on, and no what_was_hard here because the extraction schema has no
# such field (FR-16, NFR-8).
PROPOSED = {
    "title": "Two Sum",
    "url": "https://leetcode.com/problems/two-sum/",
    "difficulty": "easy",
    "tags": ["array", "hashing"],
    "inferred": ["difficulty"],
    "body": {"my_solution": "a one pass hash map.", "optimal_approach": "the same."},
}

DRAFT = """\
---
felt: 3
time: 40
solved: 2026-08-09
---

two sum, hash map one pass. tried sorting and two pointers first.

## hard
kept trying to sort before realising I needed the original indices.
"""


@pytest.fixture
def backend(monkeypatch):
    """Replace the seam notes add builds its backend at (FR-37, NFR-19)."""

    def _install(*payloads: object) -> FakeBackend:
        fake = FakeBackend(*(payloads or (PROPOSED,)))
        monkeypatch.setattr("notes.pipeline.make_backend", lambda _root: fake)
        return fake

    return _install


@pytest.fixture
def write_draft(notes_root: Path):
    def _write(name: str, text: str = DRAFT) -> Path:
        path = notes_root / "inbox" / f"{name}.md"
        path.write_text(text, encoding="ascii")
        return path

    return _write


def run(*args, root=None, answer="y"):
    args = [*args, "--notes-dir", str(root)] if root else list(args)
    return runner.invoke(app, args, input=f"{answer}\n")


def read_note(root: Path, stem: str):
    return load_note(root / "problems" / f"{stem}.md", note_model_for(root))


# --- choosing the draft, FR-14 ------------------------------------------------


def test_no_argument_takes_the_alphabetically_first_draft(repo, write_draft, backend):
    """FR-14: with no argument, notes add reads one draft from inbox/, the
    alphabetically first."""
    write_draft("two-sum")
    write_draft("aardvark")
    backend()

    result = run("add", root=repo)

    assert result.exit_code == 0, result.output
    assert (repo / "problems" / "aardvark.md").exists()
    assert (repo / "inbox" / "two-sum.md").exists()


def test_a_named_draft_is_used_instead(repo, write_draft, backend):
    """FR-14: one draft per run, and the argument says which."""
    write_draft("aardvark")
    draft = write_draft("two-sum")
    backend()

    result = run("add", str(draft), root=repo)

    assert result.exit_code == 0, result.output
    assert (repo / "problems" / "two-sum.md").exists()


def test_an_empty_inbox_exits_zero_with_a_message(repo, backend):
    """FR-14: an empty inbox/ exits 0 with a message."""
    backend()

    result = run("add", root=repo)

    assert result.exit_code == 0
    assert "inbox" in result.output


# --- the collision guard, FR-43 -----------------------------------------------


def test_a_colliding_filename_is_refused_before_any_call(
    repo, write_note, write_draft, backend
):
    """FR-43, NFR-6: a draft whose derived filename already exists is refused,
    naming the existing path, before any LLM call and without touching it."""
    existing = write_note("two-sum")
    before = existing.read_bytes()
    draft = write_draft("two-sum")
    fake = backend()

    result = run("add", root=repo)

    assert result.exit_code != 0
    assert str(existing) in result.output
    assert fake.calls == []
    assert existing.read_bytes() == before
    assert draft.exists()


# --- the personal boundary, FR-40, FR-41 --------------------------------------


def test_personal_fields_come_from_the_draft(repo, write_draft, backend):
    """FR-40, FR-41, NFR-8: the personal fields in the accepted note come from
    the draft, on data the model never saw."""
    write_draft("two-sum")
    fake = backend()

    assert run("add", root=repo).exit_code == 0
    note = read_note(repo, "two-sum")

    assert note.felt == 3
    assert note.time_spent_min == 40
    assert note.solved_on.isoformat() == "2026-08-09"
    assert note.body.what_was_hard == (
        "kept trying to sort before realising I needed the original indices."
    )
    for personal in ("felt", "solved", "time: 40", "2026-08-09"):
        assert personal not in fake.calls[0].text


def test_a_draft_with_no_header_leaves_the_personal_fields_null(
    repo, write_draft, backend
):
    """FR-40: absent keys stay null rather than being guessed (NFR-10)."""
    write_draft("two-sum", "two sum, hash map one pass.\n")
    backend()

    assert run("add", root=repo).exit_code == 0
    note = read_note(repo, "two-sum")

    assert (note.felt, note.solved_on, note.time_spent_min) == (None, None, None)
    assert note.body.what_was_hard is None


# --- accepting, FR-14, FR-56, NFR-4 -------------------------------------------


def test_accept_writes_the_note_and_deletes_the_draft(repo, write_draft, backend):
    """FR-14, NFR-4: the draft is deleted only after its note is in place."""
    draft = write_draft("two-sum")
    backend()

    assert run("add", root=repo).exit_code == 0

    assert (repo / "problems" / "two-sum.md").exists()
    assert not draft.exists()
    assert not (repo / ".proposals" / "two-sum.md").exists()


def test_an_accepted_add_writes_session_one(repo, write_draft, backend):
    """FR-56: session 1 is dated from the draft header's solved."""
    write_draft("two-sum")
    backend()

    assert run("add", root=repo).exit_code == 0
    path = repo / "sessions" / "two-sum" / "2026-08-09.md"

    assert path.exists()
    session = load_session(path)
    assert session.kind.value == "practice"
    assert session.felt == 3


def test_session_one_has_no_approach_and_an_empty_body(repo, write_draft, backend):
    """FR-56, FR-69: the first session has no predecessor to compare against,
    so there is nothing to describe."""
    write_draft("two-sum")
    backend()

    assert run("add", root=repo).exit_code == 0
    session = load_session(repo / "sessions" / "two-sum" / "2026-08-09.md")

    assert session.approach is None
    assert session.body.strip() == ""


def test_a_header_missing_felt_produces_a_note_and_no_session(
    repo, write_draft, backend
):
    """FR-56: a header carrying only one of solved and felt still produces a
    note, just an unscheduled one."""
    write_draft("two-sum", "---\nsolved: 2026-08-09\n---\n\ntwo sum, hash map.\n")
    backend()

    assert run("add", root=repo).exit_code == 0

    assert (repo / "problems" / "two-sum.md").exists()
    assert not (repo / "sessions" / "two-sum").exists()


def test_accept_regenerates_the_index(repo, write_draft, backend):
    """FR-14: an accepted add leaves the index describing the new note."""
    write_draft("two-sum")
    backend()

    assert run("add", root=repo).exit_code == 0

    assert "two-sum" in (repo / "README.md").read_text(encoding="ascii")


# --- committing, FR-49, FR-50 -------------------------------------------------


def test_an_accepted_add_commits_the_paths_it_wrote(repo, write_draft, backend):
    """FR-49: the new note, the deleted draft, session 1, and README.md, in
    one commit and with nothing else in it."""
    draft = write_draft("two-sum")
    git(repo, "add", "--", str(draft))  # an author who tracks their inbox
    git(repo, "commit", "-m", "wip: a draft")
    backend()

    assert run("add", root=repo).exit_code == 0
    committed = git(repo, "show", "--name-only", "--pretty=", "HEAD").split()

    assert sorted(committed) == [
        "README.md",
        "inbox/two-sum.md",
        "problems/two-sum.md",
        "sessions/two-sum/2026-08-09.md",
    ]


def test_an_untracked_draft_is_not_staged(repo, write_draft, backend):
    """FR-49: nothing in the tool commits a draft, so the usual case is an
    untracked one. There is no deletion to stage, and the run still commits."""
    write_draft("two-sum")
    backend()

    assert run("add", root=repo).exit_code == 0
    committed = git(repo, "show", "--name-only", "--pretty=", "HEAD").split()

    assert sorted(committed) == [
        "README.md",
        "problems/two-sum.md",
        "sessions/two-sum/2026-08-09.md",
    ]


def test_an_unrelated_dirty_note_is_left_dirty(repo, write_note, write_draft, backend):
    """FR-49: no path the run did not write is ever staged."""
    hand_edited = write_note("lru-cache")
    git(repo, "add", "--", str(hand_edited))
    git(repo, "commit", "-m", "add: lru-cache")
    hand_edited.write_text(hand_edited.read_text() + "\nhalf a thought\n", encoding="ascii")
    write_draft("two-sum")
    backend()

    assert run("add", root=repo).exit_code == 0

    assert "problems/lru-cache.md" in git(repo, "status", "--porcelain")


def test_the_commit_message_names_the_stem(repo, write_draft, backend):
    """FR-50: the notes add commit message is add: <filename stem>."""
    write_draft("two-sum")
    backend()

    assert run("add", root=repo).exit_code == 0

    assert git(repo, "log", "-1", "--pretty=%s").strip() == "add: two-sum"


# --- every way a run can fail, NFR-5 ------------------------------------------


def test_reject_deletes_the_proposal_and_keeps_the_draft(repo, write_draft, backend):
    """NFR-5: a user reject leaves the draft untouched."""
    draft = write_draft("two-sum")
    before = draft.read_bytes()
    backend()

    result = run("add", root=repo, answer="n")

    assert result.exit_code == 0
    assert draft.read_bytes() == before
    assert not (repo / "problems" / "two-sum.md").exists()
    assert list((repo / ".proposals").glob("*.md")) == []


def test_a_backend_exception_leaves_the_draft_in_place(repo, write_draft, backend):
    """NFR-5: an LLM error leaves the draft untouched."""
    draft = write_draft("two-sum")
    backend(RuntimeError("the provider is down"))

    result = run("add", root=repo)

    assert result.exit_code != 0
    assert "the provider is down" in result.output
    assert draft.exists()
    assert not (repo / "problems" / "two-sum.md").exists()


def test_a_validation_failure_after_retries_leaves_the_draft_in_place(
    repo, write_draft, backend
):
    """NFR-5, FR-42: after the third attempt, notes add exits non-zero, writes
    no proposal, and leaves the draft in place."""
    draft = write_draft("two-sum")
    bad = {**PROPOSED, "tags": ["quantum-annealing"]}
    fake = backend(bad, bad, bad)

    result = run("add", root=repo)

    assert result.exit_code != 0
    assert len(fake.calls) == 3
    assert draft.exists()
    assert not (repo / "problems" / "two-sum.md").exists()
    assert list((repo / ".proposals").glob("*.md")) == []


# --- the write boundary, NFR-7, FR-47 -----------------------------------------


def test_the_note_is_moved_into_place_never_written_in_place(
    repo, write_draft, backend, monkeypatch
):
    """NFR-7: generated output is written to a temp file and moved into place,
    never truncated in place."""
    write_draft("two-sum")
    backend()

    moves = []
    original = Path.replace

    def spy(self, target):
        moves.append((self, Path(target)))
        return original(self, target)

    monkeypatch.setattr(Path, "replace", spy)
    assert run("add", root=repo).exit_code == 0

    note = repo / "problems" / "two-sum.md"
    sources = [source for source, target in moves if target == note]
    assert sources, f"the note was not moved into place: {moves}"
    assert sources[0].parent == repo / ".proposals"


def test_an_accepted_run_writes_nothing_outside_the_notes_root(
    repo, write_draft, backend, tmp_path
):
    """FR-47: no command reads or writes outside the notes root."""
    write_draft("two-sum")
    backend()

    def outside() -> dict:
        return {
            path: path.stat().st_mtime_ns
            for path in tmp_path.rglob("*")
            if path.is_file() and repo not in path.parents
        }

    before = outside()
    assert run("add", root=repo).exit_code == 0

    assert outside() == before
