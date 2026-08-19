"""Reading the draft: the personal facts, and the verbatim What was hard."""

import datetime as dt
import textwrap

import pytest

from notes.draft import read_draft

WITH_HEADER = textwrap.dedent(
    """\
    ---
    felt: 3
    time: 40
    solved: 2026-08-09
    ---

    two sum, hash map one pass. tried sorting + two pointers first,
    that was O(n log n) and the indices got mangled.

    ## hard
    kept trying to sort before realising I needed the original indices.
    """
)

NO_HEADER = textwrap.dedent(
    """\
    two sum, hash map one pass. nothing clever.
    """
)


def test_a_draft_header_sets_the_three_personal_fields():
    """FR-40: felt, time, and solved map to felt, time_spent_min, solved_on."""
    draft = read_draft(WITH_HEADER)

    assert draft.felt == 3
    assert draft.time_spent_min == 40
    assert draft.solved_on == dt.date(2026, 8, 9)


def test_a_draft_with_no_header_leaves_all_three_null():
    """FR-40: absent keys stay null."""
    draft = read_draft(NO_HEADER)

    assert draft.felt is None
    assert draft.time_spent_min is None
    assert draft.solved_on is None


def test_a_partial_header_fills_only_what_it_carries():
    """FR-40: a header carrying only one of them still produces a draft."""
    draft = read_draft("---\nfelt: 2\n---\n\nsome prose\n")

    assert draft.felt == 2
    assert draft.time_spent_min is None
    assert draft.solved_on is None


def test_nothing_else_in_the_header_is_read():
    """FR-40: only felt, time, and solved are read from the header. Everything
    else in the draft is prose for the backend to sort out."""
    draft = read_draft(
        "---\nfelt: 2\ntitle: Two Sum\ndifficulty: hard\ntags: [array]\n---\n\nprose\n"
    )

    assert draft.felt == 2
    assert not hasattr(draft, "title")
    assert "difficulty" not in draft.body
    assert "Two Sum" not in draft.body


def test_the_body_excludes_the_personal_frontmatter(note_model=None):
    """FR-16: the backend receives the draft body only, never the personal
    frontmatter. The header must not survive into the text handed over."""
    draft = read_draft(WITH_HEADER)

    assert "felt:" not in draft.body
    assert "solved:" not in draft.body
    assert "time:" not in draft.body
    assert "hash map one pass" in draft.body


def test_a_hard_section_is_copied_byte_for_byte():
    """FR-41: What was hard is copied verbatim from the draft, up to the next
    heading. The author's words are a personal fact and are never rewritten."""
    draft = read_draft(WITH_HEADER)

    assert (
        draft.what_was_hard
        == "kept trying to sort before realising I needed the original indices."
    )


def test_a_draft_with_no_matching_heading_leaves_it_null():
    """FR-41: no such heading means null."""
    assert read_draft(NO_HEADER).what_was_hard is None


@pytest.mark.parametrize(
    "heading", ["## hard", "## Hard", "## HARD", "## what was hard", "## What Was Hard"]
)
def test_the_heading_match_is_case_insensitive(heading):
    """FR-41: a heading matching hard or what was hard, case-insensitive."""
    draft = read_draft(f"prose\n\n{heading}\nthe tricky bit.\n")
    assert draft.what_was_hard == "the tricky bit."


def test_the_section_stops_at_the_next_heading():
    """FR-41: up to the next heading, and no further."""
    draft = read_draft(
        "## hard\nthe tricky bit.\n\n## approach\nhash map.\n\n## notes\nmore.\n"
    )
    assert draft.what_was_hard == "the tricky bit."


def test_only_the_first_matching_section_is_taken():
    """FR-41: the first body section under a matching heading."""
    draft = read_draft("## hard\nfirst one.\n\n## hard\nsecond one.\n")
    assert draft.what_was_hard == "first one."


def test_a_heading_that_merely_contains_hard_does_not_match():
    """FR-41: the heading matches hard or what was hard, not anything with the
    word in it. A section about a hard-coded constant is not this section."""
    draft = read_draft("## hard-coded values\nnot this.\n")
    assert draft.what_was_hard is None
