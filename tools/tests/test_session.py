"""Sessions: three kinds, their field rules, and the approach rules.

No LLM ever writes one of these. Every field is a personal fact, approach
included, so these are written by the author or by deterministic code
(NFR-1, FR-54).
"""

import datetime as dt

import pytest

from notes.session import SessionError, load_session, load_sessions

CHANGED = "## What changed\n\nchecked the complement before inserting."
SOLUTION = "## Solution\n\n    for i, n in enumerate(nums):\n        ..."


def test_a_practice_session_round_trips(write_session, notes_root):
    """FR-53, FR-54: a session is sessions/<stem>/<date>.md carrying problem,
    reviewed_on, kind, and the kind-dependent fields."""
    path = write_session(
        "two-sum", "2026-08-27", felt=2, time_spent_min=12, solved_unaided=True
    )
    session = load_session(path)

    assert session.problem == "two-sum"
    assert session.reviewed_on == dt.date(2026, 8, 27)
    assert session.kind.value == "practice"
    assert session.felt == 2
    assert session.time_spent_min == 12
    assert session.solved_unaided is True


def test_a_defer_session_round_trips(write_session):
    """FR-54: a defer carries defer_days and no rating."""
    session = load_session(
        write_session("word-ladder", "2026-09-03", kind="defer", defer_days=7)
    )
    assert session.kind.value == "defer"
    assert session.defer_days == 7
    assert session.felt is None


def test_a_retire_session_round_trips(write_session):
    """FR-54: a retire carries neither."""
    session = load_session(write_session("two-sum", "2026-09-03", kind="retire"))
    assert session.kind.value == "retire"
    assert session.felt is None
    assert session.defer_days is None


@pytest.mark.parametrize("felt", [0, 6])
def test_felt_outside_one_to_five_is_rejected(write_session, felt):
    """FR-54: felt is an integer 1 to 5, same range as the note."""
    with pytest.raises(SessionError):
        load_session(write_session("two-sum", "2026-08-27", felt=felt))


def test_felt_on_a_defer_is_rejected(write_session):
    """FR-54: felt is absent on a defer. Deferring is not a rating."""
    with pytest.raises(SessionError) as caught:
        load_session(
            write_session("two-sum", "2026-08-27", kind="defer", defer_days=7, felt=3)
        )
    assert "felt" in str(caught.value)


def test_defer_days_on_a_practice_is_rejected(write_session):
    """FR-54: defer_days is absent on a practice session."""
    with pytest.raises(SessionError) as caught:
        load_session(write_session("two-sum", "2026-08-27", felt=3, defer_days=7))
    assert "defer_days" in str(caught.value)


def test_a_practice_session_without_felt_is_rejected(write_session):
    """FR-54: felt is required on a practice session."""
    path = write_session("two-sum", "2026-08-27")
    path.write_text(
        path.read_text().replace("felt: 3\n", ""), encoding="ascii"
    )
    with pytest.raises(SessionError):
        load_session(path)


def test_a_defer_without_defer_days_is_rejected(write_session):
    """FR-54: defer_days is required on a defer."""
    with pytest.raises(SessionError):
        load_session(write_session("two-sum", "2026-08-27", kind="defer"))


def test_problem_disagreeing_with_the_parent_directory_is_rejected(write_session):
    """FR-55: problem must match the parent directory."""
    path = write_session("two-sum", "2026-08-27", folder="lru-cache")
    with pytest.raises(SessionError) as caught:
        load_session(path)
    assert "lru-cache" in str(caught.value)


def test_reviewed_on_disagreeing_with_the_filename_is_rejected(write_session):
    """FR-55: reviewed_on must match the filename. Catches a renamed file with
    stale frontmatter."""
    path = write_session("two-sum", "2026-08-27", reviewed_on="2026-08-28")
    with pytest.raises(SessionError) as caught:
        load_session(path)
    assert "2026-08-27" in str(caught.value)


# --- what approach demands, FR-69 --------------------------------------------


def test_a_first_session_carrying_an_approach_is_rejected(write_session, notes_root):
    """FR-69: the first session has no predecessor, so there is nothing for an
    approach to describe. The note is the write-up of session 1."""
    write_session("two-sum", "2026-08-13", felt=3, approach="same", body=CHANGED)
    with pytest.raises(SessionError) as caught:
        load_sessions(notes_root)
    assert "approach" in str(caught.value)


def test_a_later_practice_session_with_no_approach_is_rejected(
    write_session, notes_root
):
    """FR-69: a practice session with a predecessor requires approach."""
    write_session("two-sum", "2026-08-13", felt=3)
    write_session("two-sum", "2026-08-27", felt=2)
    with pytest.raises(SessionError) as caught:
        load_sessions(notes_root)
    assert "approach" in str(caught.value)


def test_a_later_practice_session_with_an_approach_is_accepted(
    write_session, notes_root
):
    """FR-69: and it is accepted when it carries one, with What changed."""
    write_session("two-sum", "2026-08-13", felt=3)
    write_session("two-sum", "2026-08-27", felt=2, approach="same", body=CHANGED)

    sessions = load_sessions(notes_root)["two-sum"]
    assert [s.reviewed_on.isoformat() for s in sessions] == ["2026-08-13", "2026-08-27"]
    assert sessions[1].approach.value == "same"


def test_approach_same_needs_no_solution_section(write_session, notes_root):
    """FR-69: approach same means What changed alone, often one line."""
    write_session("two-sum", "2026-08-13", felt=3)
    write_session("two-sum", "2026-08-27", felt=2, approach="same", body=CHANGED)
    assert load_sessions(notes_root)["two-sum"][1].approach.value == "same"


@pytest.mark.parametrize("approach", ["better", "different", "worse"])
def test_an_approach_other_than_same_needs_a_solution_section(
    write_session, notes_root, approach
):
    """FR-69: better, different, and worse each mean the code changed, so the
    code has to be in the file."""
    write_session("two-sum", "2026-08-13", felt=3)
    write_session("two-sum", "2026-08-27", felt=2, approach=approach, body=CHANGED)
    with pytest.raises(SessionError) as caught:
        load_sessions(notes_root)
    assert "Solution" in str(caught.value)


@pytest.mark.parametrize("approach", ["better", "different", "worse"])
def test_an_approach_with_a_solution_section_is_accepted(
    write_session, notes_root, approach
):
    """FR-69: and it passes once the code is there."""
    write_session("two-sum", "2026-08-13", felt=3)
    write_session(
        "two-sum",
        "2026-08-27",
        felt=2,
        approach=approach,
        body=f"{CHANGED}\n\n{SOLUTION}",
    )
    assert load_sessions(notes_root)["two-sum"][1].approach.value == approach


def test_a_later_practice_session_needs_what_changed(write_session, notes_root):
    """FR-69: a practice session with a predecessor requires a What changed
    section as well as the approach field."""
    write_session("two-sum", "2026-08-13", felt=3)
    write_session("two-sum", "2026-08-27", felt=2, approach="same", body="just prose")
    with pytest.raises(SessionError) as caught:
        load_sessions(notes_root)
    assert "What changed" in str(caught.value)


def test_a_defer_does_not_count_as_a_predecessor(write_session, notes_root):
    """FR-69: approach is required if a prior practice session exists. A defer
    is not practice, so a practice session after one is still the first."""
    write_session("two-sum", "2026-08-13", kind="defer", defer_days=7)
    write_session("two-sum", "2026-08-27", felt=2)

    assert load_sessions(notes_root)["two-sum"][1].approach is None


def test_a_defer_may_carry_plain_prose(write_session, notes_root):
    """FR-54: body is optional prose on a defer, no headings required."""
    write_session(
        "two-sum", "2026-08-13", kind="defer", defer_days=7, body="On holiday."
    )
    assert load_sessions(notes_root)["two-sum"][0].body.strip() == "On holiday."


def test_sessions_are_returned_in_date_order(write_session, notes_root):
    """The due date comes from the latest session, so order is load-bearing."""
    write_session("two-sum", "2026-11-04", felt=1, approach="same", body=CHANGED)
    write_session("two-sum", "2026-08-13", felt=3)
    write_session("two-sum", "2026-08-27", felt=2, approach="same", body=CHANGED)

    dates = [s.reviewed_on.isoformat() for s in load_sessions(notes_root)["two-sum"]]
    assert dates == ["2026-08-13", "2026-08-27", "2026-11-04"]


def test_an_empty_sessions_directory_loads_as_nothing(notes_root):
    """A fresh notes root has no sessions and that is not an error."""
    assert load_sessions(notes_root) == {}
