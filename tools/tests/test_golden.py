"""The two worked examples that ship with the tool.

These are the target format: Phase 6 puts them in the prompt as the examples
the backend copies. If the template or the schema changes shape, these files
stop round-tripping and these tests are what says so.

The vocabulary is rebuilt from the examples themselves rather than read from
taxonomy/tags.yml, because the notes root is private and is not present in CI.
That the examples use tags the author actually has is checked in Phase 6, at
the point the prompt is built from the real vocabulary.
"""

from pathlib import Path

import frontmatter as fm
import pytest

from notes.parse import parse_note
from notes.render import render_note
from notes.schema import build_note
from notes.vocab import load_tags

EXAMPLES = Path(__file__).resolve().parents[1] / "src" / "notes" / "prompts" / "examples"


def example_files() -> list[Path]:
    return sorted(EXAMPLES.glob("*.md"))


def test_the_examples_exist():
    """Phase 2 ships two worked examples for the Phase 6 prompt."""
    assert [p.name for p in example_files()] == ["course-schedule.md", "two-sum.md"]


@pytest.fixture
def example_note_model(tmp_path, write_tags):
    """A vocabulary spanning every tag the examples use."""
    used = sorted(
        {tag for path in example_files() for tag in fm.loads(path.read_text())["tags"]}
    )
    return build_note(load_tags(write_tags(tmp_path / "tags.yml", used)))


@pytest.mark.parametrize("path", example_files(), ids=lambda p: p.stem)
def test_an_example_is_ascii(path):
    """NFR-11: all generated text is ASCII only."""
    path.read_bytes().decode("ascii")


@pytest.mark.parametrize("path", example_files(), ids=lambda p: p.stem)
def test_an_example_parses_and_re_renders_identically(path, example_note_model):
    """FR-39: the round trip, against a real note rather than a constructed
    one. A template edit that drops a field shows up here as a diff."""
    original = path.read_text(encoding="ascii")
    note = parse_note(original, example_note_model)
    assert render_note(note) == original


@pytest.mark.parametrize("path", example_files(), ids=lambda p: p.stem)
def test_an_example_is_a_complete_note(path, example_note_model):
    """FR-29: the examples model what a good note looks like, so none of them
    may be missing the fields Needs attention would flag."""
    note = parse_note(path.read_text(encoding="ascii"), example_note_model)

    assert note.solved_on is not None
    assert note.felt is not None
    assert note.complexity is not None and note.complexity.mine is not None
    assert note.body.my_solution
    assert note.body.what_was_hard


@pytest.mark.parametrize("path", example_files(), ids=lambda p: p.stem)
def test_an_example_marks_what_it_inferred(path, example_note_model):
    """NFR-9: every inferred body section carries its marker, so the examples
    show the backend what a declared inference looks like."""
    note = parse_note(path.read_text(encoding="ascii"), example_note_model)
    assert note.inferred, "each example should demonstrate at least one inference"
