"""Where the notes are.

Resolution order is the flag, then the environment, then ./notes (FR-45).
Every command resolves the root first and refuses a bad one before doing any
other work (FR-46), because a typo'd --notes-dir must never quietly produce a
second, empty notes root.

The resolved path is always absolute. Every git call is made with
git -C <root>, so the process working directory never decides what gets
written and FR-47 holds by construction.
"""

import os
from collections.abc import Mapping
from pathlib import Path

DEFAULT = "notes"
ENV_VAR = "NOTES_DIR"


class NotesRootError(Exception):
    """The notes root is missing, or is not a directory."""


def resolve_notes_root(
    explicit: Path | None = None, env: Mapping[str, str] | None = None
) -> Path:
    """FR-45: the flag beats the environment beats ./notes."""
    environment = os.environ if env is None else env
    chosen = explicit or environment.get(ENV_VAR) or DEFAULT
    return Path(chosen).expanduser().resolve()


def require_notes_root(
    explicit: Path | None = None, env: Mapping[str, str] | None = None
) -> Path:
    """FR-46: resolve, then refuse a root that is missing or is not a
    directory, naming the path that was actually resolved."""
    root = resolve_notes_root(explicit, env)

    if not root.exists():
        raise NotesRootError(
            f"no notes root at {root}. Create it, or point at one with"
            f" --notes-dir or ${ENV_VAR}"
        )
    if not root.is_dir():
        raise NotesRootError(f"the notes root at {root} is not a directory")
    return root
