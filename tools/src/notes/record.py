"""Recording a session.

The write path for notes session. Reading and validating a session lives in
session.py; this is the part that opens the editor, writes the file, and
commits.

Nothing here is written by a model. Every session field is a personal fact
under NFR-8, approach included, so this whole module is deterministic code
(NFR-1, FR-54).

Editor text is treated the same way as a draft: never lost. The buffer the
author types is a file under .proposals/ from the moment the editor opens, so
a session that fails validation leaves what was typed on disk at a path the
error names (FR-60, NFR-4). .proposals/ is gitignored by FR-48, so none of
this is ever committed by accident, and it sits inside the notes root, so
FR-47 holds.
"""

import datetime as dt
import os
import shlex
import subprocess
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from notes.git import commit, ensure_repo, in_progress, is_repo, stage
from notes.index import write_index
from notes.review import load_review_config
from notes.session import (
    Kind,
    Session,
    SessionError,
    check_approach_rule,
    load_sessions,
    parse_session,
)

PROPOSALS = ".proposals"
_TEMPLATES = Path(__file__).parent / "templates"


class RecordError(Exception):
    """The run is refused. The message says why, and names a path when there
    is one to name."""


def preflight(root: Path) -> None:
    """What runs before anything is written, in the order FR-51 then FR-48.

    A root mid-merge is refused rather than repaired; a root that is simply
    not a repo yet gets one. A directory that exists is you saying where the
    notes are, and a repo inside it is bookkeeping the tool can own.
    """
    if is_repo(root):
        state = in_progress(root)
        if state is not None:
            raise RecordError(
                f"the notes root at {root} has a {state} in progress."
                " Finish or abort it with git, then try again"
            )
    ensure_repo(root)


def _template(problem: str, on: dt.date, later: bool) -> str:
    env = Environment(
        loader=FileSystemLoader(_TEMPLATES),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    return env.get_template("session.md.j2").render(
        problem=problem, reviewed_on=on.isoformat(), later=later
    )


def _flat(kind: Kind, problem: str, on: dt.date, defer_days: int | None) -> str:
    """A defer or a retire, which need no editor at all (FR-66)."""
    lines = [
        "---",
        f"problem: {problem}",
        f"reviewed_on: {on.isoformat()}",
        f"kind: {kind.value}",
    ]
    if defer_days is not None:
        lines.append(f"defer_days: {defer_days}")
    return "\n".join([*lines, "---", ""])


def _edit(path: Path) -> None:
    """Open $EDITOR on the buffer. The suite stubs this with a script."""
    editor = os.environ.get("EDITOR") or os.environ.get("VISUAL") or "vi"
    subprocess.run([*shlex.split(editor), str(path)], check=True)


def _validate(root: Path, stem: str, on: dt.date, text: str) -> Session:
    """Everything load_session checks, against text not yet in its place."""
    session = parse_session(text)
    if session.problem != stem:
        raise SessionError(f"problem is {session.problem} but this session is for {stem}")
    if session.reviewed_on != on:
        raise SessionError(
            f"reviewed_on is {session.reviewed_on.isoformat()} but this session"
            f" is dated {on.isoformat()}"
        )

    existing = load_sessions(root).get(stem, [])
    check_approach_rule(root, stem, sorted([*existing, session], key=lambda s: s.reviewed_on))
    return session


def record_session(
    root: Path,
    stem: str,
    on: dt.date,
    defer: bool = False,
    days: int | None = None,
    retire: bool = False,
) -> Path | None:
    """Write one session, regenerate the index, and commit. None means the
    author left the buffer alone, which is not a failure."""
    if defer and retire:  # FR-66
        raise RecordError("--defer and --retire cannot be used together")
    if days is not None and not defer:
        raise RecordError(f"a day count only means something with --defer, not on its own")

    preflight(root)

    if not (root / "problems" / f"{stem}.md").exists():  # FR-59
        raise RecordError(
            f"no note at {root / 'problems' / f'{stem}.md'}."
            " Add the problem before recording a session for it"
        )

    final = root / "sessions" / stem / f"{on.isoformat()}.md"
    if final.exists():  # FR-58
        raise RecordError(f"a session for {stem} on {on.isoformat()} is already at {final}")

    buffer = root / PROPOSALS / f"session-{stem}-{on.isoformat()}.md"
    buffer.parent.mkdir(parents=True, exist_ok=True)

    if retire:
        buffer.write_text(_flat(Kind.retire, stem, on, None), encoding="ascii")
    elif defer:
        pushed = days if days is not None else load_review_config(root).defer_days
        buffer.write_text(_flat(Kind.defer, stem, on, pushed), encoding="ascii")
    else:
        prior = [s for s in load_sessions(root).get(stem, []) if s.kind is Kind.practice]
        seeded = _template(stem, on, later=bool(prior))
        buffer.write_text(seeded, encoding="ascii")
        _edit(buffer)
        if buffer.read_text(encoding="utf-8").strip() in ("", seeded.strip()):
            buffer.unlink()  # FR-57: unchanged or empty aborts, writing nothing
            return None

    try:
        _validate(root, stem, on, buffer.read_text(encoding="utf-8"))
    except SessionError as err:
        raise RecordError(f"{err}\nwhat you typed is kept at {buffer}") from err

    final.parent.mkdir(parents=True, exist_ok=True)
    buffer.replace(final)  # NFR-7: written elsewhere, moved into place

    index = write_index(root)
    stage(root, final, index)  # FR-49: these two paths and no others
    commit(root, f"session: {stem} {on.isoformat()}")  # FR-65
    return final
