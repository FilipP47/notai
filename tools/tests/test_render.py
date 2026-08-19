"""Model to markdown and back."""

import pytest

from notes.parse import parse_note
from notes.render import INFERRED_SUFFIX, SECTIONS, render_note

HEADINGS = [heading for _, heading in SECTIONS]


def test_a_full_model_renders_with_every_section(note_model, full_note):
    """FR-1, FR-8: a note is a YAML frontmatter block and a markdown body
    carrying What was hard, My solution, and Optimal approach."""
    text = render_note(note_model(**full_note))

    assert text.startswith("---\n")
    assert text.count("\n---\n") == 1, "exactly one frontmatter block"
    for heading in HEADINGS:
        assert f"## {heading}" in text
    assert "kept trying to sort" in text
    assert "One pass hash map" in text


def test_null_fields_render_as_empty_not_the_string_none(note_model, minimal_note):
    """FR-20: a field the model cannot fill is left null, never guessed, and
    null must not reach the file as the word None or null."""
    text = render_note(note_model(**minimal_note))

    assert "None" not in text
    assert "null" not in text
    assert "url:\n" in text, "a null field keeps its key with an empty value"


def test_an_inferred_body_section_gets_the_suffix(note_model, full_note):
    """FR-18: rendered headings for inferred body sections are suffixed."""
    text = render_note(note_model(**full_note))
    assert f"## Optimal approach{INFERRED_SUFFIX}" in text


def test_a_non_inferred_section_gets_no_suffix(note_model, full_note):
    """FR-18: and only the inferred ones are suffixed."""
    text = render_note(note_model(**full_note))
    assert f"## My solution{INFERRED_SUFFIX}" not in text
    assert "## My solution\n" in text
    assert f"## What was hard{INFERRED_SUFFIX}" not in text


def test_every_inferred_body_path_has_a_marker_and_back(note_model, full_note):
    """NFR-9: every path in inferred resolves to a rendered marker, and every
    marker resolves back to a path. An inferred value has to be distinguishable
    from an authored one by reading the file alone."""
    note = note_model(**full_note)
    text = render_note(note)

    declared = {p.removeprefix("body.") for p in note.inferred if p.startswith("body.")}
    marked = {
        field
        for field, heading in SECTIONS
        if f"## {heading}{INFERRED_SUFFIX}" in text
    }
    assert declared == marked

    # The frontmatter list is the marker for the non-body paths, and it is
    # rendered, so those are readable from the file too.
    for path in note.inferred:
        if not path.startswith("body."):
            assert path in text


def test_rendered_output_is_ascii(note_model, full_note):
    """NFR-11: all generated text is ASCII only."""
    text = render_note(note_model(**full_note))
    text.encode("ascii")  # raises UnicodeEncodeError if not


def test_render_then_parse_yields_an_equal_model(note_model, full_note):
    """FR-39: a rendered note parses back into an equal model. This is what
    lint and the index both stand on, and it is what catches a template edit
    that quietly drops a field."""
    note = note_model(**full_note)
    assert parse_note(render_note(note), note_model) == note


def test_round_trip_holds_for_a_minimal_note(note_model, minimal_note):
    """FR-39: and it holds when almost everything is null."""
    note = note_model(**minimal_note)
    assert parse_note(render_note(note), note_model) == note


def test_parsing_strips_the_suffix_and_rebuilds_inferred(note_model, full_note):
    """FR-39, FR-18: parsing is the exact inverse of the suffixing."""
    note = note_model(**full_note)
    reparsed = parse_note(render_note(note), note_model)

    assert reparsed.inferred == note.inferred
    assert INFERRED_SUFFIX not in (reparsed.body.optimal_approach or "")
    assert reparsed.body.optimal_approach == note.body.optimal_approach


def test_render_is_byte_stable(note_model, full_note):
    """NFR-2: rendering the same model twice produces the same bytes. The index
    depends on this, and so does a readable git history."""
    note = note_model(**full_note)
    assert render_note(note) == render_note(note)


@pytest.mark.parametrize("section", ["what_was_hard", "my_solution", "optimal_approach"])
def test_an_empty_section_round_trips_as_null(note_model, full_note, section):
    """FR-20, FR-39: an absent section is null, and stays null through a
    round trip rather than becoming an empty string."""
    full_note["body"][section] = None
    full_note["inferred"] = [p for p in full_note["inferred"] if p != f"body.{section}"]
    note = note_model(**full_note)

    reparsed = parse_note(render_note(note), note_model)
    assert getattr(reparsed.body, section) is None
    assert reparsed == note


def test_a_section_containing_a_heading_line_survives_the_round_trip(
    note_model, minimal_note
):
    """FR-39, NFR-4: a write-up may legitimately contain a line starting with
    ##. It is not a section boundary, and it must not truncate the section it
    sits in. Only the three known headings divide the body."""
    body = "First line.\n\n## not a section\n\nLast line."
    note = note_model(**minimal_note, body={"my_solution": body})

    reparsed = parse_note(render_note(note), note_model)
    assert reparsed.body.my_solution == body
    assert reparsed == note
