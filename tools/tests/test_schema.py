"""The note schema and the extraction schema."""

import datetime as dt

import pytest
from pydantic import ValidationError

FRONTMATTER = {
    "title",
    "url",
    "difficulty",
    "felt",
    "tags",
    "related",
    "solved_on",
    "time_spent_min",
    "complexity",
    "inferred",
}

PERSONAL = {"felt", "solved_on", "time_spent_min"}


def test_a_minimal_note_needs_only_title_and_tags(note_model, minimal_note):
    """FR-4: every field except title and tags may be null."""
    note = note_model(**minimal_note)
    assert note.title == "Two Sum"
    assert note.url is None
    assert note.difficulty is None
    assert note.felt is None
    assert note.solved_on is None
    assert note.time_spent_min is None
    assert note.complexity is None


def test_the_frontmatter_is_exactly_ten_fields(note_model):
    """FR-3: frontmatter is title, url, difficulty, felt, tags, related,
    solved_on, time_spent_min, complexity, inferred. Body is not frontmatter."""
    declared = set(note_model.model_fields) - {"body"}
    assert declared == FRONTMATTER
    assert len(declared) == 10


def test_the_note_has_no_slug_field(note_model):
    """FR-2: the filename stem is the identifier. No slug is stored."""
    assert "slug" not in note_model.model_fields


def test_the_body_carries_the_three_sections(note_model, minimal_note):
    """FR-8: body sections are What was hard, My solution, Optimal approach."""
    note = note_model(**minimal_note)
    assert set(type(note.body).model_fields) == {
        "what_was_hard",
        "my_solution",
        "optimal_approach",
    }


@pytest.mark.parametrize("value", ["easy", "medium", "hard"])
def test_difficulty_accepts_the_three_levels(note_model, minimal_note, value):
    """FR-5: difficulty is one of easy, medium, hard."""
    assert note_model(**minimal_note, difficulty=value).difficulty.value == value


def test_difficulty_rejects_anything_else(note_model, minimal_note):
    """FR-5: difficulty is one of easy, medium, hard."""
    with pytest.raises(ValidationError):
        note_model(**minimal_note, difficulty="extreme")


@pytest.mark.parametrize("value", [1, 2, 3, 4, 5])
def test_felt_accepts_one_through_five(note_model, minimal_note, value):
    """FR-6: felt is an integer 1 to 5."""
    assert note_model(**minimal_note, felt=value).felt == value


@pytest.mark.parametrize("value", [0, 6, -1, 100])
def test_felt_rejects_out_of_range(note_model, minimal_note, value):
    """FR-6: felt is an integer 1 to 5."""
    with pytest.raises(ValidationError):
        note_model(**minimal_note, felt=value)


def test_complexity_carries_mine_and_optimal_each_with_time_and_space(
    note_model, minimal_note
):
    """FR-7: complexity has mine and optimal, each with time and space."""
    note = note_model(
        **minimal_note,
        complexity={
            "mine": {"time": "O(n log n)", "space": "O(n)"},
            "optimal": {"time": "O(n)", "space": "O(n)"},
        },
    )
    assert note.complexity.mine.time == "O(n log n)"
    assert note.complexity.mine.space == "O(n)"
    assert note.complexity.optimal.time == "O(n)"
    assert note.complexity.optimal.space == "O(n)"


def test_a_note_accepts_the_personal_fields(note_model, minimal_note):
    """FR-3: the note itself carries the personal fields. Only the extraction
    schema is stripped of them."""
    note = note_model(
        **minimal_note, felt=3, solved_on="2026-08-09", time_spent_min=40
    )
    assert note.felt == 3
    assert note.solved_on == dt.date(2026, 8, 9)
    assert note.time_spent_min == 40


# --- the personal-field guard -------------------------------------------------


def test_extraction_has_no_personal_field(extraction_model):
    """FR-16, NFR-8: the schema handed to the backend contains no personal
    field. The model cannot fabricate a felt rating because it is never asked.
    This is the whole of NFR-8, and it is a fact about this field list."""
    declared = set(extraction_model.model_fields)
    assert declared & PERSONAL == set()


def test_extraction_has_no_what_was_hard_section(extraction_model):
    """FR-16, NFR-8: What was hard is personal too, so the extraction body
    carries only the two sections the model may write."""
    body_field = extraction_model.model_fields["body"]
    assert set(body_field.annotation.model_fields) == {
        "my_solution",
        "optimal_approach",
    }


def test_extraction_keeps_every_non_personal_frontmatter_field(extraction_model):
    """FR-16: the extraction schema is the note schema minus the personal
    fields, not an unrelated shape."""
    assert set(extraction_model.model_fields) - {"body"} == FRONTMATTER - PERSONAL


# --- inferred paths -----------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    ["difficulty", "url", "tags", "related", "complexity.optimal", "body.optimal_approach"],
)
def test_inferable_paths_are_accepted(note_model, minimal_note, path):
    """FR-15, FR-17: every inferred field path is listed in inferred, and the
    six inferable paths are the objective and derived ones."""
    assert note_model(**minimal_note, inferred=[path]).inferred == [path]


@pytest.mark.parametrize("path", ["solved_on", "felt", "time_spent_min"])
def test_inferred_rejects_a_personal_path(note_model, minimal_note, path):
    """FR-15, NFR-8: a personal field is not inferable. Claiming to have
    inferred one is a bug, not a disclosure."""
    with pytest.raises(ValidationError) as caught:
        note_model(**minimal_note, inferred=[path])
    assert path in str(caught.value)


@pytest.mark.parametrize("path", ["title", "complexity.mine", "body.my_solution"])
def test_inferred_rejects_an_authored_path(note_model, minimal_note, path):
    """FR-15: the authored rows exist in the schema because the model reads
    them out of the draft, but they may never appear in inferred."""
    with pytest.raises(ValidationError):
        note_model(**minimal_note, inferred=[path])


@pytest.mark.parametrize("path", ["nonsense", "body.nonsense", "complexity", "tags.0"])
def test_inferred_rejects_an_unknown_path(note_model, minimal_note, path):
    """FR-15: any other string in inferred fails validation."""
    with pytest.raises(ValidationError):
        note_model(**minimal_note, inferred=[path])


def test_extraction_enforces_the_same_inferred_rule(extraction_model):
    """FR-15: the backend fills inferred, so the rule has to hold there too."""
    payload = {"title": "Two Sum", "tags": ["array"]}
    assert extraction_model(**payload, inferred=["tags"]).inferred == ["tags"]
    with pytest.raises(ValidationError):
        extraction_model(**payload, inferred=["solved_on"])


def test_no_personal_field_reaches_the_json_schema(extraction_model):
    """FR-16, NFR-8: model_fields is the internal view; the JSON schema is what
    the backend is actually handed. The personal field names must not appear
    anywhere in it, under any nesting."""
    import json

    rendered = json.dumps(extraction_model.model_json_schema())
    for name in PERSONAL | {"what_was_hard"}:
        assert name not in rendered
