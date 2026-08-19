"""Shared fixtures. Every test builds its own vocabulary under tmp_path, so no
test depends on the vocabulary the author happens to be curating."""

from pathlib import Path

import pytest
import yaml

# A small stand-in vocabulary. Real tags.yml has ~40; these five are enough to
# prove the loading rules, and a short list keeps failure output readable.
SAMPLE_TAGS = ["array", "hashing", "two-pointers", "graph", "dynamic-programming"]


def _write_tags(path: Path, tags: list[str]) -> Path:
    path.write_text(yaml.safe_dump({"tags": list(tags)}), encoding="ascii")
    return path


@pytest.fixture
def write_tags():
    """Write a tags.yml. A fixture rather than an import, so no test needs
    conftest on sys.path."""
    return _write_tags


@pytest.fixture
def tags_file(tmp_path: Path) -> Path:
    return _write_tags(tmp_path / "tags.yml", SAMPLE_TAGS)


@pytest.fixture
def tags(tags_file: Path):
    from notes.vocab import load_tags

    return load_tags(tags_file)


@pytest.fixture
def note_model(tags):
    from notes.schema import build_note

    return build_note(tags)


@pytest.fixture
def extraction_model(tags):
    from notes.schema import build_extraction

    return build_extraction(tags)


@pytest.fixture
def minimal_note() -> dict:
    """The least a note may carry: FR-4 makes everything else nullable."""
    return {"title": "Two Sum", "tags": ["array", "hashing"]}


@pytest.fixture
def full_note() -> dict:
    """Every field populated, including one inferred body section, so a render
    has something to put in every slot."""
    return {
        "title": "Two Sum",
        "url": "https://leetcode.com/problems/two-sum/",
        "difficulty": "easy",
        "felt": 3,
        "tags": ["array", "hashing"],
        "related": ["three-sum"],
        "solved_on": "2026-08-09",
        "time_spent_min": 40,
        "complexity": {
            "mine": {"time": "O(n log n)", "space": "O(n)"},
            "optimal": {"time": "O(n)", "space": "O(1)"},
        },
        "inferred": ["difficulty", "complexity.optimal", "body.optimal_approach"],
        "body": {
            "what_was_hard": "kept trying to sort before realising I needed\nthe original indices.",
            "my_solution": "One pass hash map. Check for the complement before\ninserting, which handles the [3, 3] case.",
            "optimal_approach": "One pass with a hash map is already optimal.",
        },
    }
