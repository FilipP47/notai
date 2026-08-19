"""The tag vocabulary: loaded from YAML, used as the schema type."""

import pytest
from pydantic import ValidationError

from notes.schema import build_note
from notes.vocab import load_tags


def test_a_tag_outside_the_vocabulary_is_rejected(note_model, minimal_note):
    """FR-11: a note carrying a tag outside the vocabulary fails validation."""
    with pytest.raises(ValidationError) as caught:
        note_model(**{**minimal_note, "tags": ["array", "quantum-annealing"]})
    assert "quantum-annealing" in str(caught.value)


def test_adding_a_tag_to_the_yaml_makes_it_valid(tmp_path, minimal_note, write_tags):
    """FR-9, FR-10: the vocabulary lives in tags.yml and nowhere else, loaded
    at runtime, so a new tag is a YAML edit and never a code change."""
    path = tmp_path / "tags.yml"

    write_tags(path, ["array"])
    before = build_note(load_tags(path))
    with pytest.raises(ValidationError):
        before(**{**minimal_note, "tags": ["skip-list"]})

    write_tags(path, ["array", "skip-list"])
    after = build_note(load_tags(path))
    assert [t.value for t in after(**{**minimal_note, "tags": ["skip-list"]}).tags] == [
        "skip-list"
    ]


def test_the_vocabulary_is_the_schema_type(tags):
    """FR-10: tags.yml is loaded into a Python Enum used as the schema type."""
    import enum

    assert issubclass(tags, enum.Enum)
    assert sorted(t.value for t in tags) == sorted(
        ["array", "hashing", "two-pointers", "graph", "dynamic-programming"]
    )


def test_the_vocabulary_reaches_the_json_schema(note_model):
    """FR-12: the backend is handed the full vocabulary, which is how it can
    only choose from it. The enum values must survive into the JSON schema."""
    schema = note_model.model_json_schema()
    enum_values = {
        tuple(sorted(d["enum"])) for d in schema.get("$defs", {}).values() if "enum" in d
    }
    assert (
        tuple(sorted(["array", "hashing", "two-pointers", "graph", "dynamic-programming"]))
        in enum_values
    )
