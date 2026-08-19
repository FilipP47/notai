"""The generated index: the notes repo's own README.md."""

import time_machine

from notes.index import build_index, write_index

CHANGED = "## What changed\n\ntighter."


def test_index_writes_readme_under_the_notes_root(notes_root, write_note):
    """FR-26: notes index regenerates the notes root README.md."""
    write_note("two-sum")
    path = write_index(notes_root)

    assert path == notes_root / "README.md"
    assert path.read_text(encoding="ascii").strip()


def test_the_output_opens_with_a_generated_file_warning(notes_root, write_note):
    """FR-27: README.md opens with a generated-file warning."""
    write_note("two-sum")
    first = build_index(notes_root).splitlines()[:6]

    joined = "\n".join(first).lower()
    assert "generated" in joined
    assert "notes index" in joined


def test_a_note_with_three_tags_appears_under_all_three(notes_root, write_note):
    """FR-28: the By tag section groups a note under every tag it carries."""
    write_note("two-sum", tags=["array", "hashing", "graph"])
    text = build_index(notes_root)

    for tag in ("array", "hashing", "graph"):
        section = text.split(f"### {tag}\n")[1]
        assert "two-sum" in section.split("###")[0]


def test_tag_sections_are_alphabetical(notes_root, write_note):
    """NFR-3: ordering in generated output is stable, tags alphabetical."""
    write_note("two-sum", tags=["hashing", "array"])
    write_note("word-ladder", tags=["graph", "array"])
    text = build_index(notes_root)

    headings = [line[4:] for line in text.splitlines() if line.startswith("### ")]
    tag_headings = headings[: len({"array", "graph", "hashing"})]
    assert tag_headings == sorted(tag_headings)


def test_the_index_carries_no_due_dates(notes_root, write_note, write_session):
    """FR-28, NFR-2: Due for review is deliberately absent. Due dates move at
    midnight with no file touched, so a committed file holding them would make
    a daily diff out of nothing."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=3)
    text = build_index(notes_root).lower()

    assert "due" not in text
    assert "overdue" not in text


def test_generating_twice_is_byte_identical(notes_root, write_note, write_session):
    """NFR-2: an index that reorders itself turns every commit into noise."""
    write_note("two-sum", tags=["array", "hashing"])
    write_note("word-ladder", tags=["graph"])
    write_session("two-sum", "2026-01-01", felt=3)

    assert build_index(notes_root) == build_index(notes_root)


def test_the_index_does_not_move_when_the_clock_does(
    notes_root, write_note, write_session
):
    """NFR-1, NFR-2, FR-64: notes index never reads the clock. This is what
    makes the file safe to commit, and it is why the due list is a separate
    command."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=3)

    with time_machine.travel("2026-03-04", tick=False):
        early = build_index(notes_root)
    with time_machine.travel("2027-03-04", tick=False):
        late = build_index(notes_root)

    assert early == late


def test_the_index_is_ascii(notes_root, write_note, write_session):
    """NFR-11: all generated text is ASCII only."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=3)
    build_index(notes_root).encode("ascii")


# --- needs attention, FR-29 ---------------------------------------------------


def test_a_note_missing_complexity_mine_is_flagged_by_name(notes_root, write_note):
    """FR-29: Needs attention names which fields are missing."""
    write_note("two-sum", complexity=None)
    section = build_index(notes_root).split("## Needs attention")[1]

    assert "two-sum" in section
    assert "complexity.mine" in section


def test_a_note_missing_only_a_url_is_not_flagged(notes_root, write_note):
    """FR-29: every other field is allowed to stay null in silence."""
    write_note("two-sum", url=None)
    section = build_index(notes_root).split("## Needs attention")[1]

    assert "two-sum" not in section


def test_a_note_missing_a_solution_body_is_flagged(notes_root, write_note):
    """FR-29: a note with no solution is not study material."""
    write_note("two-sum", body={"what_was_hard": "x", "my_solution": None})
    section = build_index(notes_root).split("## Needs attention")[1]

    assert "my_solution" in section


def test_a_note_missing_felt_and_solved_on_names_both(notes_root, write_note):
    """FR-29: and names all of them, not just the first."""
    write_note("two-sum", felt=None, solved_on=None)
    section = build_index(notes_root).split("## Needs attention")[1]

    assert "felt" in section
    assert "solved_on" in section


# --- progress columns, FR-64 --------------------------------------------------


def test_done_counts_practice_sessions_only(notes_root, write_note, write_session):
    """FR-64: a defer is not practice, so it does not count."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=3)
    write_session("two-sum", "2026-01-05", kind="defer", defer_days=7)
    write_session("two-sum", "2026-01-20", felt=2, approach="same", body=CHANGED)

    row = _row(build_index(notes_root), "two-sum")
    assert "2x" in row
    assert "3 -> 2" in row


def test_a_retired_problem_is_marked(notes_root, write_note, write_session):
    """FR-64: the index shows what you have finished with, not only what is
    pending."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=3)
    write_session("two-sum", "2026-02-01", kind="retire")

    assert "retired" in _row(build_index(notes_root), "two-sum")


def test_a_note_with_no_session_shows_zero_and_an_empty_trend(notes_root, write_note):
    """FR-64: a note with no session is 0x and an empty trend."""
    write_note("two-sum")
    row = _row(build_index(notes_root), "two-sum")

    assert "0x" in row
    assert "->" not in row


def test_the_trend_excludes_defers_and_retires(notes_root, write_note, write_session):
    """FR-64: the trend lists practice felt values in order. Defers and
    retires do not appear in it."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)
    write_session("two-sum", "2026-01-05", kind="defer", defer_days=7)
    write_session("two-sum", "2026-01-20", felt=4, approach="same", body=CHANGED)
    write_session("two-sum", "2026-02-20", felt=1, approach="same", body=CHANGED)

    assert "5 -> 4 -> 1" in _row(build_index(notes_root), "two-sum")


def _row(text: str, stem: str) -> str:
    """The first table row naming this problem."""
    for line in text.splitlines():
        if line.startswith("|") and f"{stem}" in line:
            return line
    raise AssertionError(f"no row for {stem} in:\n{text}")
