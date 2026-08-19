"""The tag vocabulary.

Legal tags live in taxonomy/tags.yml and nowhere else (FR-9). This module
loads that file at runtime and builds a Python Enum from it (FR-10), which the
schema then uses as its field type. Adding a tag is an edit to the YAML; it is
never a code change.
"""

import enum
from pathlib import Path

import yaml


class VocabularyError(Exception):
    """The vocabulary file is missing, empty, or malformed."""


def load_tags(path: Path) -> type[enum.Enum]:
    """Build the tag Enum from a tags.yml."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as err:
        raise VocabularyError(f"cannot read the tag vocabulary at {path}: {err}") from err

    data = yaml.safe_load(raw) or {}
    if not isinstance(data, dict) or "tags" not in data:
        raise VocabularyError(f"{path}: expected a top-level 'tags:' key")

    names = data["tags"]
    if not isinstance(names, list) or not names:
        raise VocabularyError(f"{path}: 'tags:' must be a non-empty list")

    for name in names:
        if not isinstance(name, str) or not name:
            raise VocabularyError(f"{path}: every tag must be a non-empty string")

    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        raise VocabularyError(f"{path}: duplicate tags: {', '.join(duplicates)}")

    # Sorted, because the enum order reaches the JSON schema and so the prompt.
    # A reordered file must not change the request the backend receives (NFR-3).
    return enum.Enum("Tag", {name: name for name in sorted(names)}, type=str)
