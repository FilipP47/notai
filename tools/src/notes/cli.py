"""The command line.

Thin on purpose: parse arguments, resolve the notes root, call into the module
that does the work, and turn an exception into an exit code. Every command's
logic lives in its own module, which is what keeps this file inside the
200-line limit as commands accumulate (NFR-22).
"""

import datetime as dt
import sys
from pathlib import Path
from typing import Annotated, Optional

import typer

from notes.backend import ModelNotConfigured
from notes.extract import ExtractionFailed
from notes.git import GitError
from notes.index import write_index
from notes.lint import lint as run_lint
from notes.pipeline import AddError, add as run_add
from notes.record import RecordError, record_session
from notes.review import build_review
from notes.root import NotesRootError, require_notes_root

app = typer.Typer(
    add_completion=False,
    help="Format LeetCode drafts into notes, and schedule them for re-solving.",
)

NotesDir = Annotated[
    Optional[Path],
    typer.Option(
        "--notes-dir",
        help="The notes root. Defaults to $NOTES_DIR, then ./notes.",
    ),
]


def _root(notes_dir: Path | None) -> Path:
    """FR-45 then FR-46: resolve, then refuse a bad root before any work."""
    try:
        return require_notes_root(notes_dir)
    except NotesRootError as err:
        typer.echo(str(err), err=True)
        raise typer.Exit(code=2) from err


def _show_and_confirm(proposal: str) -> bool:
    """The proposal, then the one question. FR-43 has already refused a
    collision, so there is no existing note to diff against: the whole file
    is the change."""
    typer.echo(proposal)
    return typer.confirm("write this note?")


@app.command()
def add(
    file: Annotated[
        Optional[Path],
        typer.Argument(help="The draft to format. Defaults to the first in inbox/."),
    ] = None,
    notes_dir: NotesDir = None,
) -> None:
    """Format one draft from inbox/ into a note, and commit it."""
    root = _root(notes_dir)
    try:
        outcome = run_add(root, file, confirm=_show_and_confirm)
    except (AddError, RecordError, ExtractionFailed, ModelNotConfigured, GitError) as err:
        typer.echo(str(err), err=True)
        raise typer.Exit(code=1) from err

    typer.echo(outcome.message)


@app.command()
def index(notes_dir: NotesDir = None) -> None:
    """Regenerate the notes root README.md."""
    path = write_index(_root(notes_dir))
    typer.echo(f"wrote {path}")


@app.command()
def review(
    notes_dir: NotesDir = None,
    show_all: Annotated[
        bool, typer.Option("--all", help="Show every row instead of the first 10.")
    ] = False,
) -> None:
    """List the problems that are due and coming up."""
    root = _root(notes_dir)
    sys.stdout.write(build_review(root, dt.date.today(), show_all))


@app.command()
def session(
    stem: Annotated[str, typer.Argument(help="The problem's filename stem.")],
    notes_dir: NotesDir = None,
    days: Annotated[
        Optional[int],
        typer.Argument(
            help="Days to push the due date by, with --defer. Defaults to the"
            " defer_days in taxonomy/review.yml.",
        ),
    ] = None,
    defer: Annotated[
        bool,
        typer.Option("--defer", help="Push the due date instead of practising."),
    ] = False,
    retire: Annotated[
        bool, typer.Option("--retire", help="Stop scheduling this problem.")
    ] = False,
) -> None:
    """Record a session: a practice through $EDITOR, or a defer or retire."""
    root = _root(notes_dir)
    try:
        written = record_session(root, stem, dt.date.today(), defer, days, retire)
    except (RecordError, GitError) as err:
        typer.echo(str(err), err=True)
        raise typer.Exit(code=1) from err

    typer.echo(f"wrote {written}" if written else "nothing recorded")


@app.command()
def lint(notes_dir: NotesDir = None) -> None:
    """Validate every note and session, and exit non-zero on any failure."""
    root = _root(notes_dir)
    findings = run_lint(root)
    for finding in findings:
        typer.echo(finding.render(root))

    if findings:
        typer.echo(f"{len(findings)} problem(s) found", err=True)
        raise typer.Exit(code=1)
    typer.echo("clean")
