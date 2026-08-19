"""Reading a draft out of inbox/.

Two things come out of a draft and nothing else: the personal facts in the
optional header (FR-40), and the What was hard section copied byte for byte
(FR-41). Both are personal facts, so deterministic code reads them and the
backend never sees them (FR-16, NFR-8). Everything below the header is prose
for the backend to sort out.
"""

import datetime as dt
import re
from dataclasses import dataclass

import frontmatter as fm

# FR-40: the only three keys read from a draft header, and what they become.
HEADER_KEYS = {"felt": "felt", "time": "time_spent_min", "solved": "solved_on"}

# FR-41: a heading that is hard or what was hard, and nothing that merely
# contains the word. "## hard-coded values" is a section about constants.
_HARD_HEADING = re.compile(
    r"^#{1,6}[ \t]*(?:what[ \t]+was[ \t]+hard|hard)[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_ANY_HEADING = re.compile(r"^#{1,6}[ \t]", re.MULTILINE)


@dataclass(frozen=True)
class Draft:
    """What the author wrote, split into what code reads and what the backend
    is handed."""

    body: str
    felt: int | None = None
    time_spent_min: int | None = None
    solved_on: dt.date | None = None
    what_was_hard: str | None = None


def _as_int(value: object) -> int | None:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _as_date(value: object) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _what_was_hard(body: str) -> str | None:
    """FR-41: the first matching section, verbatim, up to the next heading."""
    match = _HARD_HEADING.search(body)
    if match is None:
        return None

    rest = body[match.end() :]
    following = _ANY_HEADING.search(rest)
    section = rest[: following.start()] if following else rest
    return section.strip() or None


def read_draft(text: str) -> Draft:
    """Split a draft into its personal facts and the prose for the backend."""
    post = fm.loads(text)
    header = post.metadata if isinstance(post.metadata, dict) else {}

    return Draft(
        body=post.content,
        felt=_as_int(header.get("felt")),
        time_spent_min=_as_int(header.get("time")),
        solved_on=_as_date(header.get("solved")),
        what_was_hard=_what_was_hard(post.content),
    )
