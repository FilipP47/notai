"""The due list.

The only command that reads the clock, which is what keeps the generated index
date-free and byte-stable (NFR-1, NFR-2).

Three choices here all follow from the schedule being a suggestion: the list is
capped, the days figure is neutral, and a run of defers is marked rather than
scolded. A due list that becomes an unpayable debt is one you stop opening,
and an abandoned tool records nothing at all.
"""

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import yaml

from notes.session import Kind, Session, load_sessions

# FR-23. Used when taxonomy/review.yml is absent or omits a key.
DEFAULT_INTERVALS = {1: 60, 2: 30, 3: 14, 4: 7, 5: 3}
DEFAULT_DEFER_DAYS = 7

COMING_UP_DAYS = 7  # FR-62
ROW_CAP = 10  # FR-67
DEFER_STREAK = 3  # FR-68


@dataclass(frozen=True)
class ReviewConfig:
    intervals: dict[int, int]
    defer_days: int


@dataclass(frozen=True)
class Item:
    problem: str
    due_on: dt.date
    days: int  # positive when overdue, negative when still to come
    detail: str


def load_review_config(notes_root: Path) -> ReviewConfig:
    """FR-23: intervals live in taxonomy/review.yml."""
    path = notes_root / "taxonomy" / "review.yml"
    data = {}
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    intervals = dict(DEFAULT_INTERVALS)
    intervals.update({int(k): int(v) for k, v in (data.get("intervals") or {}).items()})
    return ReviewConfig(intervals, int(data.get("defer_days", DEFAULT_DEFER_DAYS)))


def due_date(sessions: list[Session], config: ReviewConfig) -> dt.date | None:
    """FR-61: the due date comes from the latest session, whatever kind it is.

    The note itself never carries a date the schedule reads.
    """
    if not sessions:
        return None

    last = sessions[-1]
    if last.kind is Kind.retire:
        return None
    if last.kind is Kind.defer:
        return last.reviewed_on + dt.timedelta(days=last.defer_days)
    return last.reviewed_on + dt.timedelta(days=config.intervals[last.felt])


def defer_streak(sessions: list[Session]) -> int:
    """How many defers sit at the end of the history. A practice session or a
    retire breaks the run."""
    streak = 0
    for session in reversed(sessions):
        if session.kind is not Kind.defer:
            break
        streak += 1
    return streak


def _detail(sessions: list[Session], streak: int) -> str:
    last = sessions[-1]
    if streak >= DEFER_STREAK:
        return f"deferred {streak}x in a row - retire it, or sit down with it"
    if last.kind is Kind.defer:
        return f"deferred {streak}x, last touched {last.reviewed_on.isoformat()}"
    return f"felt {last.felt}, last done {last.reviewed_on.isoformat()}"


def collect(notes_root: Path, today: dt.date) -> list[Item]:
    """Every scheduled problem, most overdue first (NFR-3)."""
    config = load_review_config(notes_root)
    items = []
    for problem, sessions in load_sessions(notes_root).items():
        due = due_date(sessions, config)
        if due is None:
            continue
        items.append(
            Item(problem, due, (today - due).days, _detail(sessions, defer_streak(sessions)))
        )
    return sorted(items, key=lambda item: (item.due_on, item.problem))


def _rows(items: list[Item], show_all: bool, upcoming: bool) -> list[str]:
    shown = items if show_all else items[:ROW_CAP]
    if not shown:
        return []

    width = max(len(item.problem) for item in shown)
    lines = []
    for item in shown:
        figure = f"+{-item.days}d" if upcoming else f"{item.days}d"
        detail = f"due {item.due_on.isoformat()}" if upcoming else item.detail
        lines.append(f"{figure:>6}  {item.problem:<{width}}  {detail}")

    hidden = len(items) - len(shown)
    if hidden:
        what = "coming up" if upcoming else "due"
        lines += ["", f"{hidden} more {what} (--all)"]
    return lines


def build_review(notes_root: Path, today: dt.date, show_all: bool = False) -> str:
    """Render the due list. FR-62, FR-67, FR-68."""
    items = collect(notes_root, today)
    due = [item for item in items if item.days >= 0]
    coming = [item for item in items if 0 > item.days >= -COMING_UP_DAYS]

    if not due and not coming:
        return "Nothing scheduled. Run `notes review --all` after your next session.\n"

    lines: list[str] = []
    if due:
        lines += ["DUE", *_rows(due, show_all, upcoming=False)]
    if coming:
        lines += ["", "COMING UP", *_rows(coming, show_all, upcoming=True)]

    return "\n".join(lines).strip("\n") + "\n"
