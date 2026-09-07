"""Where the notes are.

The notes root is worked out rather than configured (FR-45). It sits beside
the code in the same checkout, so the resolved path is the same whatever
directory the command was typed in, and `--notes-dir` overrides it for a
one-off.

Nothing reads the environment here. A location that can be set by an exported
variable is a location that a stale shell can redirect a write to, and every
write this tool makes is a commit to the author's notes.

The resolved path is always absolute. Every git call is made with
git -C <root>, so the process working directory never decides what gets
written and FR-47 holds by construction.
"""

from pathlib import Path

# FR-45. Anchored to this file, not to the working directory: root.py lives at
# <repo>/tools/src/notes/root.py, so the repo root is three levels up. This
# holds because the package is installed editable, which keeps __file__ inside
# the checkout rather than in a copy under .venv.
DEFAULT = Path(__file__).resolve().parents[3] / "notes"


class NotesRootError(Exception):
    """The notes root is missing, or is not a directory."""


def resolve_notes_root(explicit: Path | None = None) -> Path:
    """FR-45: --notes-dir, else the notes root beside the code."""
    if explicit is None:
        return DEFAULT
    return Path(explicit).expanduser().resolve()


def require_notes_root(explicit: Path | None = None) -> Path:
    """FR-46: resolve, then refuse a root that is missing or is not a
    directory, naming the path that was actually resolved."""
    root = resolve_notes_root(explicit)

    if not root.exists():
        raise NotesRootError(
            f"no notes root at {root}. Create it, or point at one with --notes-dir"
        )
    if not root.is_dir():
        raise NotesRootError(f"the notes root at {root} is not a directory")
    return root
