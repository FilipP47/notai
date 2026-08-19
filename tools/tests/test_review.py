"""The due list: the only thing in the tool that reads the clock.

Every scheduling test freezes it. A due-date test that depends on today passes
in the morning and fails at midnight.
"""

import datetime as dt

import pytest

from notes.review import build_review, due_date, load_review_config

CHANGED = "## What changed\n\ntighter."
TODAY = dt.date(2026, 3, 1)


def _due(notes_root, stem):
    from notes.session import load_sessions

    config = load_review_config(notes_root)
    return due_date(load_sessions(notes_root).get(stem, []), config)


def test_the_due_date_comes_from_the_latest_session_not_the_note(
    notes_root, write_note, write_session
):
    """FR-61: the note itself never carries a date the schedule reads."""
    write_note("two-sum", felt=1, solved_on="2020-01-01")
    write_session("two-sum", "2026-01-01", felt=5)

    assert _due(notes_root, "two-sum") == dt.date(2026, 1, 4)


def test_a_practice_session_adds_the_interval_for_its_felt(
    notes_root, write_note, write_session
):
    """FR-61, FR-23: felt 5 is 3 days, so 2026-01-01 is due 2026-01-04."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)

    assert _due(notes_root, "two-sum") == dt.date(2026, 1, 4)


@pytest.mark.parametrize(
    "felt,days", [(1, 60), (2, 30), (3, 14), (4, 7), (5, 3)]
)
def test_every_felt_rating_has_its_interval(
    notes_root, write_note, write_session, felt, days
):
    """FR-23: 1 is 60d, 2 is 30d, 3 is 14d, 4 is 7d, 5 is 3d."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=felt)

    assert _due(notes_root, "two-sum") == dt.date(2026, 1, 1) + dt.timedelta(days=days)


def test_a_defer_pushes_the_due_date_by_defer_days(
    notes_root, write_note, write_session
):
    """FR-61: a defer adds defer_days, whatever the rating was before."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)
    write_session("two-sum", "2026-01-02", kind="defer", defer_days=30)

    assert _due(notes_root, "two-sum") == dt.date(2026, 2, 1)


def test_a_retire_is_never_scheduled(notes_root, write_note, write_session):
    """FR-61: retire and no-session are never scheduled."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)
    write_session("two-sum", "2026-01-02", kind="retire")

    assert _due(notes_root, "two-sum") is None


def test_a_practice_session_after_a_retire_puts_it_back(
    notes_root, write_note, write_session
):
    """FR-61: un-retiring is recording a normal practice session. Nothing is
    ever deleted."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)
    write_session("two-sum", "2026-01-02", kind="retire")
    write_session("two-sum", "2026-01-10", felt=3, approach="same", body=CHANGED)

    assert _due(notes_root, "two-sum") == dt.date(2026, 1, 24)


def test_a_problem_with_no_session_is_never_scheduled(notes_root, write_note):
    """FR-61: a note whose draft carried no solved or felt has no session 1."""
    write_note("two-sum")

    assert _due(notes_root, "two-sum") is None
    assert "two-sum" not in build_review(notes_root, TODAY)


# --- the printed list ---------------------------------------------------------


def test_a_problem_due_in_three_days_is_coming_up_not_due(
    notes_root, write_note, write_session
):
    """FR-62: COMING UP covers the next 7 days."""
    write_note("two-sum")
    write_session("two-sum", "2026-02-26", felt=5)  # due 2026-03-01 + 0

    write_note("word-ladder")
    write_session("word-ladder", "2026-03-01", felt=5)  # due 2026-03-04

    text = build_review(notes_root, TODAY)
    due, coming = text.split("COMING UP")

    assert "two-sum" in due
    assert "word-ladder" not in due
    assert "word-ladder" in coming


def test_a_problem_due_in_ten_days_appears_in_neither(
    notes_root, write_note, write_session
):
    """FR-62: COMING UP is the next 7 days, not everything in the future."""
    write_note("two-sum")
    write_session("two-sum", "2026-02-15", felt=3)  # due 2026-03-01 + 14 - 14

    write_note("word-ladder")
    write_session("word-ladder", "2026-03-01", felt=3)  # due 2026-03-15

    assert "word-ladder" not in build_review(notes_root, TODAY)


def test_the_due_list_sorts_most_overdue_first(notes_root, write_note, write_session):
    """FR-62, NFR-3: most overdue first."""
    for stem, date in [("a-one", "2026-01-01"), ("b-two", "2026-02-01"), ("c-three", "2026-02-20")]:
        write_note(stem)
        write_session(stem, date, felt=5)

    listed = [
        line.split()[1]
        for line in build_review(notes_root, TODAY).splitlines()
        if line.startswith("  ") and line.strip()
    ]
    assert listed[:3] == ["a-one", "b-two", "c-three"]


def test_the_days_figure_is_neutral(notes_root, write_note, write_session):
    """FR-62: days as a neutral figure. The number is information; shouting is
    a nag, and a nag is what makes you close the terminal."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)

    text = build_review(notes_root, TODAY)
    assert "56d" in text
    assert "!" not in text
    assert "OVERDUE" not in text


def test_fourteen_due_problems_print_ten_rows_and_a_count(
    notes_root, write_note, write_session
):
    """FR-67: at most 10 rows per section and a count of the rest. A 40-line
    wall is what makes you close the terminal."""
    for n in range(14):
        stem = f"problem-{n:02d}"
        write_note(stem)
        write_session(stem, "2026-01-01", felt=5)

    text = build_review(notes_root, TODAY)
    assert sum(1 for line in text.splitlines() if line.startswith("  ") and line.strip()) == 10
    assert "4 more" in text
    assert "--all" in text


def test_all_removes_the_cap(notes_root, write_note, write_session):
    """FR-67: --all removes the cap."""
    for n in range(14):
        stem = f"problem-{n:02d}"
        write_note(stem)
        write_session(stem, "2026-01-01", felt=5)

    text = build_review(notes_root, TODAY, show_all=True)
    assert sum(1 for line in text.splitlines() if line.startswith("  ") and line.strip()) == 14
    assert "more" not in text


def test_three_consecutive_defers_are_marked(notes_root, write_note, write_session):
    """FR-68: not a scold. It says the honest answer is --retire, or that this
    one is genuinely hard."""
    write_note("word-ladder")
    write_session("word-ladder", "2026-01-01", felt=3)
    for day in ("02", "03", "04"):
        write_session("word-ladder", f"2026-01-{day}", kind="defer", defer_days=1)

    row = _row_for(build_review(notes_root, TODAY), "word-ladder")
    assert "3x" in row and "retire" in row


def test_two_consecutive_defers_are_not_marked(notes_root, write_note, write_session):
    """FR-68: three or more, not two."""
    write_note("word-ladder")
    write_session("word-ladder", "2026-01-01", felt=3)
    for day in ("02", "03"):
        write_session("word-ladder", f"2026-01-{day}", kind="defer", defer_days=1)

    assert "retire" not in _row_for(build_review(notes_root, TODAY), "word-ladder")


def test_a_practice_session_resets_the_defer_streak(
    notes_root, write_note, write_session
):
    """FR-68: the streak is the last N sessions, so practising breaks it."""
    write_note("word-ladder")
    write_session("word-ladder", "2026-01-01", felt=3)
    for day in ("02", "03", "04"):
        write_session("word-ladder", f"2026-01-{day}", kind="defer", defer_days=1)
    write_session("word-ladder", "2026-01-10", felt=4, approach="same", body=CHANGED)

    assert "retire" not in _row_for(build_review(notes_root, TODAY), "word-ladder")


def test_an_empty_due_list_says_so(notes_root, write_note):
    """Nothing due is a normal state, not an empty screen."""
    write_note("two-sum")
    text = build_review(notes_root, TODAY)
    assert text.strip()


def test_the_review_output_is_ascii(notes_root, write_note, write_session):
    """NFR-11: all generated text is ASCII only."""
    write_note("two-sum")
    write_session("two-sum", "2026-01-01", felt=5)
    build_review(notes_root, TODAY).encode("ascii")


def _row_for(text: str, stem: str) -> str:
    for line in text.splitlines():
        if stem in line:
            return line
    raise AssertionError(f"no row for {stem} in:\n{text}")
