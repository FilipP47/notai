"""Markdown back into a model.

The exact inverse of render.py (FR-39). Both modules import SECTIONS and
INFERRED_SUFFIX from render, so there is one definition of the note format and
the two cannot drift apart.
"""

import re
from pathlib import Path

import frontmatter as fm
from pydantic import ValidationError

from notes.render import INFERRED_SUFFIX, SECTIONS
from notes.schema import build_note, first_error
from notes.vocab import load_tags

_FIELD_BY_HEADING = {heading: field for field, heading in SECTIONS}
_HEADING = re.compile(r"^##[ \t]+(.*?)[ \t]*$", re.MULTILINE)


class ParseError(Exception):
    """The file is not a note this tool wrote."""


def _parse_body(text: str) -> dict[str, str | None]:
    """Split the body into its sections, stripping the inferred marker.

    Only the three known headings divide the body. A write-up may itself
    contain a line starting with ##, and treating that as a boundary would
    silently truncate the section it sits in.
    """
    sections: dict[str, str | None] = {field: None for field, _ in SECTIONS}

    boundaries = []
    for match in _HEADING.finditer(text):
        field = _FIELD_BY_HEADING.get(match.group(1).removesuffix(INFERRED_SUFFIX))
        if field is not None:
            boundaries.append((field, match))

    for index, (field, match) in enumerate(boundaries):
        following = boundaries[index + 1][1].start() if index + 1 < len(boundaries) else len(text)
        content = text[match.end() : following].strip()
        sections[field] = content or None

    return sections


def parse_note(text: str, note_model: type):
    """Parse a rendered note back into the model it was rendered from."""
    try:
        post = fm.loads(text)
    except Exception as err:  # the YAML block is malformed
        raise ParseError(f"cannot read the frontmatter block: {err}") from err

    data = dict(post.metadata)
    data["body"] = _parse_body(post.content)
    try:
        return note_model(**data)
    except ValidationError as err:
        raise ParseError(first_error(err)) from err


def load_note(path: Path, note_model: type):
    """Read one note off disk."""
    try:
        return parse_note(path.read_text(encoding="utf-8"), note_model)
    except ParseError:
        raise
    except Exception as err:
        raise ParseError(f"{path}: {err}") from err


def note_model_for(notes_root: Path) -> type:
    """The note model bound to this notes root's vocabulary."""
    return build_note(load_tags(notes_root / "taxonomy" / "tags.yml"))


def load_notes(notes_root: Path) -> dict[str, object]:
    """Every note in problems/, keyed by filename stem, in filename order."""
    model = note_model_for(notes_root)
    return {
        path.stem: load_note(path, model)
        for path in sorted((notes_root / "problems").glob("*.md"))
    }
