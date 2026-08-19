"""Sessions: one attempt at one problem on one day.

A note records how a problem was solved. A session records that you came back
to it. Sessions are append-only, because a session is a fact about a day and
days do not change.

No LLM ever writes one. Every field is a personal fact under NFR-8, approach
included, so everything here is written by the author or by deterministic code
(NFR-1, FR-54).
"""

import datetime as dt
import enum
import re
from pathlib import Path

import frontmatter as fm
from pydantic import BaseModel, Field, ValidationError, model_validator


class SessionError(Exception):
    """A session file is not valid. The message names the file."""


class Kind(str, enum.Enum):
    practice = "practice"
    defer = "defer"
    retire = "retire"


class Approach(str, enum.Enum):
    same = "same"
    better = "better"
    different = "different"
    worse = "worse"


# FR-54, the Fields table. What each kind may carry beyond problem,
# reviewed_on, and kind, and which of those it must carry.
_OPTIONAL = {
    Kind.practice: {"felt", "approach", "time_spent_min", "solved_unaided"},
    Kind.defer: {"defer_days"},
    Kind.retire: set(),
}
_REQUIRED = {Kind.practice: {"felt"}, Kind.defer: {"defer_days"}, Kind.retire: set()}

_KIND_FIELDS = ("felt", "approach", "time_spent_min", "solved_unaided", "defer_days")

_WHAT_CHANGED = re.compile(r"^##[ \t]+What changed[ \t]*$", re.IGNORECASE | re.MULTILINE)
_SOLUTION = re.compile(r"^##[ \t]+Solution[ \t]*$", re.IGNORECASE | re.MULTILINE)


class Session(BaseModel):
    """One session file. FR-54, and the body rules of FR-69."""

    problem: str
    reviewed_on: dt.date
    kind: Kind
    felt: int | None = Field(default=None, ge=1, le=5)
    approach: Approach | None = None
    time_spent_min: int | None = Field(default=None, ge=0)
    solved_unaided: bool | None = None
    defer_days: int | None = Field(default=None, ge=1)
    body: str = ""

    @model_validator(mode="after")
    def _fields_match_the_kind(self) -> "Session":
        allowed, required = _OPTIONAL[self.kind], _REQUIRED[self.kind]

        present = {name for name in _KIND_FIELDS if getattr(self, name) is not None}
        for name in sorted(present - allowed):
            raise ValueError(f"{name} is not a field of a {self.kind.value} session")
        for name in sorted(required - present):
            raise ValueError(f"{name} is required on a {self.kind.value} session")
        return self

    @model_validator(mode="after")
    def _body_matches_the_approach(self) -> "Session":
        """FR-69: approach decides how much you write."""
        if self.approach is None:
            return self
        if not _WHAT_CHANGED.search(self.body):
            raise ValueError("a session with an approach needs a '## What changed' section")
        if self.approach is not Approach.same and not _SOLUTION.search(self.body):
            raise ValueError(
                f"approach {self.approach.value} means the code changed, so the"
                " session needs a '## Solution' section"
            )
        return self


def parse_session(text: str) -> Session:
    """Validate session text that may not be on disk yet.

    Split out from load_session so notes session can check what the author
    typed before writing anything (FR-60).
    """
    post = fm.loads(text)
    data = dict(post.metadata)
    data["body"] = post.content

    try:
        return Session(**data)
    except ValidationError as err:
        raise SessionError(_first_message(err)) from err


def load_session(path: Path) -> Session:
    """Read one session file, checking it agrees with where it sits (FR-55)."""
    try:
        session = parse_session(path.read_text(encoding="utf-8"))
    except SessionError as err:
        raise SessionError(f"{path}: {err}") from err

    if session.problem != path.parent.name:
        raise SessionError(
            f"{path}: problem is {session.problem} but the parent directory is"
            f" {path.parent.name}"
        )
    if session.reviewed_on.isoformat() != path.stem:
        raise SessionError(
            f"{path}: reviewed_on is {session.reviewed_on.isoformat()} but the"
            f" filename says {path.stem}"
        )
    return session


def load_sessions(notes_root: Path) -> dict[str, list[Session]]:
    """Every session under the notes root, grouped by problem and in date order.

    Also applies the one rule that needs more than a single file: approach is
    required exactly when a prior practice session exists (FR-69).
    """
    by_problem: dict[str, list[Session]] = {}
    for path in sorted((notes_root / "sessions").glob("*/*.md")):
        session = load_session(path)
        by_problem.setdefault(session.problem, []).append(session)

    for problem, sessions in by_problem.items():
        sessions.sort(key=lambda s: s.reviewed_on)
        check_approach_rule(notes_root, problem, sessions)

    return by_problem


def check_approach_rule(notes_root: Path, problem: str, sessions: list[Session]) -> None:
    """FR-69: the first practice session has no predecessor to compare against,
    so it carries no approach. Every later one must."""
    seen_practice = False
    for session in sessions:
        if session.kind is not Kind.practice:
            continue
        path = notes_root / "sessions" / problem / f"{session.reviewed_on.isoformat()}.md"
        if seen_practice and session.approach is None:
            raise SessionError(
                f"{path}: a practice session with an earlier one needs an approach"
            )
        if not seen_practice and session.approach is not None:
            raise SessionError(
                f"{path}: this is the first practice session for {problem}, so it"
                " has no approach to describe"
            )
        seen_practice = True


def _first_message(err: ValidationError) -> str:
    first = err.errors()[0]
    location = ".".join(str(part) for part in first["loc"])
    message = first["msg"].removeprefix("Value error, ")
    return f"{location}: {message}" if location else message
